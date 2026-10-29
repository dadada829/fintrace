"""登记全部16个独立签收标签，明确区分12个抽取受阻视图。"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.diligence.datasets import DatasetManifest
from app.diligence.evaluation import RuleGold
from scripts.p5_prepare_sap_additional_equations import sha
from scripts.p5_probe_sap_signed_fact_readiness import OUT as PROBE
from scripts.p5_probe_sap_signed_fact_readiness import reviewed_cases
from scripts.p5_register_sap_subtotal_sources import save

PARENT = ROOT / "docs/review/2026-10-29-p5-reviewed-label-registration-evidence"
BASE = ROOT / "docs/review/2026-10-29-p5-sap-signed-label-registration-evidence"
ADMISSION = ROOT / "docs/review/2026-10-29-p5-sap-r01-admission-evidence"


def build():
    cases, decision, decision_sha = reviewed_cases()
    old_raw = (PARENT / "combined-development-gold.json").read_bytes()
    old = json.loads(old_raw)
    if len(old) != 83:
        raise ValueError("后继基线必须为已冻结83条")
    data_raw = (PARENT / "dataset-with-reviewed-labels.json").read_bytes()
    manifest = DatasetManifest.model_validate_json(data_raw)
    documents = {d.file_sha256: d for d in manifest.documents}
    probe = json.loads((PROBE / "result.json").read_bytes())
    if probe["decision_sha256"] != decision_sha:
        raise ValueError("原生缺口现场未绑定本次签收")
    actual = json.loads((ADMISSION / "summary.json").read_bytes())
    if actual["decision_sha256"] != decision_sha:
        raise ValueError("运行输入签收身份不一致")
    labels, bindings = list(old), []
    for case in cases:
        identity = case["case_id"]
        signed = next(r for r in decision["labels"] if r["case_id"] == identity)
        source_sha = case["cells"][0]["source_sha256"]
        document = documents[source_sha]
        if (
            signed["source_sha256"] != source_sha
            or document.split != "dev"
            or not document.content_exposed
            or "rule_test" not in document.roles
        ):
            raise ValueError("签收来源或开发用途不符")
        rule = identity.split(":")[2]
        label = RuleGold(
            case_id=identity,
            doc_id=document.doc_id,
            rule_code=rule,
            triggered=signed["label"] != "clear",
            source_sha256=source_sha,
            annotation_actor="codex-candidate-preparation",
            review_actor="user",
            review_receipt_sha256=decision_sha,
            kind="real_financial",
        )
        labels.append(label.model_dump(mode="json"))
        observed = next(r for r in probe["cases"] if r["case_id"] == identity)
        if rule == "R01":
            result = next(r for r in actual["results"] if r["case_id"] == identity)
            if (result["outcome"] == "triggered") != label.triggered:
                raise ValueError("R01原生结果与独立标签不符")
            input_sha, outcome = result["input_sha256"], result["outcome"]
            status = "native_prediction_available"
        else:
            if observed["all_cells_have_unique_native_candidate"]:
                raise ValueError("原生候选已变化，必须先重新登记运行输入")
            input_sha, outcome = None, "unassessed"
            status = "blocked_native_fact_extraction"
        bindings.append(
            {
                "case_id": identity,
                "dataset_doc_id": str(document.doc_id),
                "source_sha256": source_sha,
                "input_sha256": input_sha,
                "outcome": outcome,
                "runtime_status": status,
                "native_prediction_produced": rule == "R01",
                "decision_sha256": decision_sha,
                "dependency_group": "entity:1000184:development-consumed",
                "event_key": "entity:1000184:" + rule + ":" + identity.rsplit(":", 1)[1],
                "independent_new_issuer": False,
            }
        )
    if len(labels) != 99 or len({r["case_id"] for r in labels}) != 99:
        raise ValueError("标签重复或分母不完整")
    for row in labels:
        RuleGold.model_validate(row)
    summary = {
        "parent_gold": 83,
        "added_label_records": 16,
        "gold_records": len(labels),
        "positive": sum(row["triggered"] for row in labels),
        "negative": sum(not row["triggered"] for row in labels),
        "added_native_predictions": sum(b["native_prediction_produced"] for b in bindings),
        "added_blocked_records": sum(not b["native_prediction_produced"] for b in bindings),
        "added_distinct_rule_periods": len({b["event_key"] for b in bindings}),
        "independent_new_issuers": 0,
        "formal_frozen_gold_created": False,
        "formal_independent_sample_gate_passed": False,
        "threshold_calibration_executed": False,
        "model_calls": 0,
        "database_writes": 0,
    }
    return (
        labels,
        bindings,
        summary,
        {"parent_label_sha256": sha(old_raw), "dataset_sha256": sha(data_raw)},
    )


def main():
    labels, bindings, summary, provenance = build()
    BASE.mkdir(exist_ok=True)
    save(BASE / "combined-development-gold.json", labels)
    save(BASE / "added-label-bindings.json", bindings)
    save(BASE / "summary.json", summary)
    save(BASE / "parent-provenance.json", provenance)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
