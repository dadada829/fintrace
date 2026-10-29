"""83条开发标签中R02/R03/R11全分母的离线后继核对。"""

import hashlib
import importlib.util
import json
import socket
import sys
from decimal import Decimal, localcontext
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.diligence.contracts import DecimalPolicy
from app.diligence.evaluation import RuleGold, RuleScore, ratio
from app.diligence.inputs import DiligenceInputs
from app.rules.engine import evaluate_rules
from app.rules.equations import decimal_context

BASE = ROOT / "docs/review/2026-10-29-p5-reviewed-rule-denominators-evidence"
LABELS = ROOT / "docs/review/2026-10-29-p5-reviewed-label-registration-evidence"
CODES = ("R02", "R03", "R11")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def legacy():
    path = ROOT / "docs/review/2026-10-28-p5-r11-full-denominator-evidence/evaluate.py"
    spec = importlib.util.spec_from_file_location("legacy_r11_denominator", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def score(gold, rows, code):
    if len({r["case_id"] for r in rows}) != len(rows) or {r["case_id"] for r in rows} != {
        g.case_id for g in gold
    }:
        raise ValueError("分母重复、缺失或超范围")
    outcomes = {r["case_id"]: r["outcome"] for r in rows}
    tp = sum(g.triggered and outcomes[g.case_id] == "triggered" for g in gold)
    fn = sum(g.triggered and outcomes[g.case_id] != "triggered" for g in gold)
    fp = sum(not g.triggered and outcomes[g.case_id] == "triggered" for g in gold)
    tn = sum(not g.triggered and outcomes[g.case_id] == "clear" for g in gold)
    unassessed = sum(r["outcome"] == "unassessed" for r in rows)
    positives = sum(g.triggered for g in gold)
    negatives = len(gold) - positives
    policy = DecimalPolicy(
        precision=28, rounding="ROUND_HALF_EVEN", version="p5-decimal-v1-p2-default-context"
    )
    with localcontext(decimal_context(policy)):
        precision, recall = ratio(tp, tp + fp), ratio(tp, tp + fn)
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else Decimal(0)
    return RuleScore(
        rule_code=code,
        positive_gold=positives,
        negative_gold=negatives,
        tp=tp,
        fp=fp,
        fn=fn,
        tn=tn,
        unassessed=unassessed,
        missing=0,
        precision=precision,
        recall=recall,
        f1=f1,
        ready=not unassessed and min(positives, negatives) >= 5,
    )


def build():
    old = legacy()
    gold = [
        RuleGold.model_validate(x)
        for x in json.loads((LABELS / "combined-development-gold.json").read_bytes())
    ]
    scoped = [g for g in gold if g.rule_code in CODES]
    bindings = {
        x["case_id"]: x for x in json.loads((LABELS / "runtime-label-bindings.json").read_bytes())
    }
    records = json.loads((old.POSITIVE / "sources.json").read_bytes())
    rows = []
    predictions = {}
    for g in scoped:
        if g.case_id.startswith("candidate:sap-"):
            key = g.case_id.split(":")[1]
            path = (
                ROOT / "docs/review/2026-10-29-p5-subtotal-admission-evidence" / key / "inputs.json"
            )
        elif g.case_id.startswith("candidate:ltry-fy2023:"):
            path = ROOT / "docs/review/2026-10-29-p5-r11-lottery-admission-evidence/inputs.json"
        elif g.rule_code == "R11":
            path = old.input_path(g)
        else:
            path = old.NEGATIVE / g.case_id.split(":")[1] / "inputs.json"
        if path is None:
            rows.append(
                {
                    "case_id": g.case_id,
                    "rule": g.rule_code,
                    "outcome": "unassessed",
                    "prediction_produced": False,
                    "reason": "image_opinion_has_no_qualified_runtime_text",
                    "source_sha256": g.source_sha256,
                }
            )
            continue
        raw = path.read_bytes()
        value = DiligenceInputs.model_validate_json(raw)
        docs = [
            d for d in value.target.snapshot.analysis.documents if d.file_sha256 == g.source_sha256
        ]
        if len(docs) != 1:
            raise ValueError("原件身份不符")
        doc = docs[0]
        if g.case_id in bindings:
            binding = bindings[g.case_id]
            if (
                binding["input_sha256"] != value.sha256
                or str(g.doc_id) != binding["dataset_doc_id"]
            ):
                raise ValueError("新标签与已登记运行输入不符")
        elif g.case_id.startswith("supplement:"):
            archived = next(x for x in records if x["case_id"] == g.case_id)
            if str(doc.doc_id) != archived["store"]["doc_id"]:
                raise ValueError("既有真实运行文档身份不符")
        elif doc.doc_id != g.doc_id:
            raise ValueError("既有开发文档身份不符")
        end = g.case_id.rsplit(":", 1)[1]
        selected = [
            r
            for r in evaluate_rules(value, codes=(g.rule_code,))
            if r.period.end.isoformat() == end
        ]
        if len(selected) != 1:
            raise ValueError("没有唯一同期间原生结果")
        result = selected[0]
        if g.rule_code == "R11":
            old.select_result(g, value)
        predictions[g.case_id] = result.model_dump(mode="json")
        rows.append(
            {
                "case_id": g.case_id,
                "rule": g.rule_code,
                "outcome": result.outcome.value,
                "prediction_produced": True,
                "source_sha256": g.source_sha256,
                "actual_doc_id": str(doc.doc_id),
                "input_path": path.relative_to(ROOT).as_posix(),
                "input_bytes_sha256": sha(raw),
                "input_sha256": value.sha256,
                "policy_sha256": value.policy.sha256,
                "result_sha256": result.sha256,
            }
        )
    scores = [
        score(
            [g for g in scoped if g.rule_code == code], [r for r in rows if r["rule"] == code], code
        ).model_dump(mode="json")
        for code in CODES
    ]
    implementation = {
        path.relative_to(ROOT).as_posix(): sha(path.read_bytes())
        for folder in (
            ROOT / "backend/app/diligence",
            ROOT / "backend/app/rules",
            ROOT / "backend/app/grounding",
        )
        for path in sorted(folder.rglob("*.py"))
    }
    return {
        "implementation": implementation,
        "scope": "development_three_rules_only_not_formal_independent_gate",
        "all_development_labels": len(gold),
        "scoped_gold_records": len(scoped),
        "native_predictions": len(predictions),
        "unassessed": len(scoped) - len(predictions),
        "cases": rows,
        "native_results": predictions,
        "scores": scores,
        "label_sha256": sha((LABELS / "combined-development-gold.json").read_bytes()),
        "sap_views": 8,
        "sap_unique_rule_times": 6,
        "sap_overlapping_version_views": 2,
        "same_implementation_all_inputs": True,
        "same_business_policy_all_inputs": False,
        "old_image_case_replaced": False,
        "new_gold": 0,
        "database_writes": 0,
        "model_calls": 0,
        "threshold_calibration_executed": False,
        "m4_m5_passed": False,
    }


def readiness(result):
    labels = [
        RuleGold.model_validate(x)
        for x in json.loads((LABELS / "combined-development-gold.json").read_bytes())
    ]
    rows = []
    for index in range(1, 13):
        code = f"R{index:02}"
        selected = [g for g in labels if g.rule_code == code]
        positive = sum(g.triggered for g in selected)
        negative = len(selected) - positive
        rows.append(
            {
                "rule": code,
                "positive": positive,
                "negative": negative,
                "positive_record_gap": max(0, 5 - positive),
                "negative_record_gap": max(0, 5 - negative),
                "minimum_record_count_ready": min(positive, negative) >= 5,
                "native_replayed_this_stage": code in CODES,
            }
        )
    return {
        "development_label_records": len(labels),
        "positive": sum(g.triggered for g in labels),
        "negative": sum(not g.triggered for g in labels),
        "rules": rows,
        "positive_record_gap": sum(r["positive_record_gap"] for r in rows),
        "negative_record_gap": sum(r["negative_record_gap"] for r in rows),
        "minimum_record_count_ready_rules": [
            r["rule"] for r in rows if r["minimum_record_count_ready"]
        ],
        "native_replayed_records": result["native_predictions"],
        "blocked_records_in_scoped_denominator": result["unassessed"],
        "label_records_outside_this_native_scope": len(labels) - result["scoped_gold_records"],
        "formal_independent_sample_gate_passed": False,
        "threshold_calibration_executed": False,
        "note": (
            "缺额按逐规则记录数统计，不是独立原件或发行人数；"
            + "57条本轮未重放不等于没有旧运行结果"
        ),
    }


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=AssertionError("本轮离线禁止联网")):
        result = build()
    BASE.mkdir(exist_ok=True)
    path = BASE / "result.json"
    raw = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("禁止覆盖冻结分母结果")
    path.write_bytes(raw)
    readiness_raw = (json.dumps(readiness(result), ensure_ascii=False, indent=2) + "\n").encode()
    readiness_path = BASE / "label-readiness.json"
    if readiness_path.exists() and readiness_path.read_bytes() != readiness_raw:
        raise ValueError("标签资格盘点变化")
    readiness_path.write_bytes(readiness_raw)
    print(
        json.dumps(
            {
                "scoped": result["scoped_gold_records"],
                "predictions": result["native_predictions"],
                "unassessed": result["unassessed"],
                "scores": result["scores"],
            }
        )
    )
