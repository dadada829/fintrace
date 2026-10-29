"""99条开发标签中R01/R04/R05全分母；受阻视图不制造原生预测。"""

import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.diligence.evaluation import RuleGold
from app.diligence.inputs import DiligenceInputs
from app.rules.engine import evaluate_rules
from scripts.p5_evaluate_reviewed_rule_denominators import score
from scripts.p5_prepare_sap_additional_equations import sha
from scripts.p5_register_sap_signed_development_labels import BASE as LABELS
from scripts.p5_register_sap_subtotal_sources import save

BASE = ROOT / "docs/review/2026-10-29-p5-sap-signed-denominators-evidence"
OLD_INPUTS = ROOT / "docs/review/2026-10-18-p5-development-expansion"
CODES = ("R01", "R04", "R05")


def input_path(gold):
    if gold.case_id.startswith("candidate:sap-"):
        return (
            ROOT
            / "docs/review/2026-10-29-p5-sap-r01-admission-evidence"
            / gold.case_id.split(":")[1]
            / "inputs.json"
        )
    source = gold.case_id.split(":")[1]
    if gold.rule_code == "R05":
        folder = "r05-admission-v1"
    elif source in ("aapl-2025", "msft-2025"):
        folder = "period-policy-v1"
    else:
        folder = "offline"
        if source == "wmt-2025":
            source += "-net-sales"
    return OLD_INPUTS / folder / source / "inputs.json"


def build():
    raw_labels = (LABELS / "combined-development-gold.json").read_bytes()
    labels = [RuleGold.model_validate(row) for row in json.loads(raw_labels)]
    if len(labels) != 99:
        raise ValueError("必须读取已签收99条后继")
    scoped = [g for g in labels if g.rule_code in CODES]
    bindings = {
        b["case_id"]: b for b in json.loads((LABELS / "added-label-bindings.json").read_bytes())
    }
    rows, predictions = [], {}
    for gold in scoped:
        binding = bindings.get(gold.case_id)
        if binding and not binding["native_prediction_produced"]:
            if (
                binding["input_sha256"] is not None
                or binding["runtime_status"] != "blocked_native_fact_extraction"
                or binding["source_sha256"] != gold.source_sha256
                or binding["dataset_doc_id"] != str(gold.doc_id)
            ):
                raise ValueError("受阻标签被伪装成已准入预测")
            rows.append(
                {
                    "case_id": gold.case_id,
                    "rule": gold.rule_code,
                    "outcome": "unassessed",
                    "prediction_produced": False,
                    "source_sha256": gold.source_sha256,
                    "input_sha256": None,
                    "reason": "原生事实未取得运行资格；独立标签保留完整分母",
                }
            )
            continue
        path = input_path(gold)
        raw = path.read_bytes()
        value = DiligenceInputs.model_validate_json(raw)
        docs = [
            d
            for d in value.target.snapshot.analysis.documents
            if d.file_sha256 == gold.source_sha256
        ]
        if len(docs) != 1:
            raise ValueError("来源SHA未唯一绑定真实输入")
        if binding:
            if binding["input_sha256"] != value.sha256 or binding["dataset_doc_id"] != str(
                gold.doc_id
            ):
                raise ValueError("运行输入与独立标签绑定不同")
        elif str(docs[0].doc_id) != str(gold.doc_id):
            raise ValueError("旧开发标签实际运行Doc身份不同")
        end = gold.case_id.rsplit(":", 1)[1]
        results = [
            r
            for r in evaluate_rules(value, codes=(gold.rule_code,))
            if r.period.end.isoformat() == end
        ]
        if len(results) != 1:
            raise ValueError("同规则及期间原生结果不唯一")
        result = results[0]
        predictions[gold.case_id] = result.model_dump(mode="json")
        rows.append(
            {
                "case_id": gold.case_id,
                "rule": gold.rule_code,
                "outcome": result.outcome.value,
                "prediction_produced": True,
                "source_sha256": gold.source_sha256,
                "actual_doc_id": str(docs[0].doc_id),
                "input_path": path.relative_to(ROOT).as_posix(),
                "input_bytes_sha256": sha(raw),
                "input_sha256": value.sha256,
                "policy_sha256": value.policy.sha256,
                "result_sha256": result.sha256,
            }
        )
    scores = [
        score(
            [g for g in scoped if g.rule_code == code],
            [r for r in rows if r["rule"] == code],
            code,
        ).model_dump(mode="json")
        for code in CODES
    ]
    counts = []
    for index in range(1, 13):
        code = f"R{index:02}"
        positive = sum(g.triggered for g in labels if g.rule_code == code)
        negative = sum(not g.triggered for g in labels if g.rule_code == code)
        counts.append(
            {
                "rule": code,
                "positive": positive,
                "negative": negative,
                "positive_record_gap": max(0, 5 - positive),
                "negative_record_gap": max(0, 5 - negative),
                "minimum_record_count_ready": min(positive, negative) >= 5,
            }
        )
    implementation = {
        p.relative_to(ROOT).as_posix(): sha(p.read_bytes())
        for folder in ("diligence", "rules", "grounding")
        for p in sorted((ROOT / "backend/app" / folder).rglob("*.py"))
    }
    return {
        "label_sha256": sha(raw_labels),
        "all_development_labels": len(labels),
        "scoped_gold_records": len(scoped),
        "native_predictions": len(predictions),
        "blocked_without_native_prediction": sum(not r["prediction_produced"] for r in rows),
        "cases": rows,
        "native_results": predictions,
        "scores": scores,
        "implementation": implementation,
        "label_counts": counts,
        "positive_record_gap": sum(c["positive_record_gap"] for c in counts),
        "negative_record_gap": sum(c["negative_record_gap"] for c in counts),
        "same_business_policy_all_inputs": False,
        "formal_independent_sample_gate_passed": False,
        "threshold_calibration_executed": False,
        "new_gold": 0,
        "database_writes": 0,
        "model_calls": 0,
    }


def main():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线评测禁止联网")):
        result = build()
    BASE.mkdir(exist_ok=True)
    save(BASE / "result.json", result)
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "scoped_gold_records",
                    "native_predictions",
                    "blocked_without_native_prediction",
                    "scores",
                    "positive_record_gap",
                    "negative_record_gap",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
