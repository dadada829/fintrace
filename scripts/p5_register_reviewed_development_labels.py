"""登记已独立签收且已运行的开发标签后继；保留来源及重叠依赖。"""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.diligence.datasets import DatasetManifest
from app.diligence.evaluation import RULES, RuleGold

BASE = ROOT / "docs/review/2026-10-29-p5-reviewed-label-registration-evidence"
OLD = ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence/combined-development-gold.json"
DATASET = (
    ROOT
    / "docs/review/2026-10-29-p5-r10-okta-pdf-equivalence-evidence/dataset-with-official-ars.json"
)


def load(path):
    return json.loads(path.read_bytes())


def main():
    old = [RuleGold.model_validate(x) for x in load(OLD)]
    if len(old) != 74:
        raise ValueError("原Gold基线不等于已冻74")
    data = load(DATASET)
    by_sha = {d["file_sha256"]: d for d in data["documents"]}
    additions = []
    bindings = []
    decision_path = ROOT / "docs/review/2026-10-29-p5-subtotal-review-evidence/user-decision.json"
    decision = load(decision_path)
    actual = load(ROOT / "docs/review/2026-10-29-p5-subtotal-admission-evidence/summary.json")
    for label in decision["labels"]:
        result = next(r for r in actual["results"] if r["case_id"] == label["case_id"])
        expected = label["label"] != "clear"
        if (result["outcome"] == "triggered") != expected:
            raise ValueError("独立标签与实际结果不符")
        doc = by_sha[label["source_sha256"]]
        rule = label["case_id"].split(":")[-2]
        additions.append(
            RuleGold(
                case_id=label["case_id"],
                doc_id=doc["doc_id"],
                rule_code=rule,
                triggered=expected,
                source_sha256=label["source_sha256"],
                annotation_actor="codex-candidate-preparation",
                review_actor="user",
                review_receipt_sha256=hashlib.sha256(decision_path.read_bytes()).hexdigest(),
                kind="real_financial",
            )
        )
        bindings.append(
            {
                **result,
                "dataset_doc_id": doc["doc_id"],
                "source_sha256": label["source_sha256"],
                "event_key": "entity:1000184:" + rule + ":" + label["case_id"].split(":")[-1],
                "independent_new_issuer": False,
            }
        )
    decision_path = ROOT / "docs/review/2026-10-29-p5-r11-lottery-fy2023-review/user-decision.json"
    decision = load(decision_path)
    source = load(ROOT / "docs/review/2026-10-29-p5-r11-lottery-admission-evidence/summary.json")
    if (
        source["r11_outcome"] != "triggered"
        or decision["classification"] != "qualified_opinion_development_candidate"
    ):
        raise ValueError("后继意见签收或运行不符")
    doc = by_sha[decision["source_sha256"]]
    case = "candidate:ltry-fy2023:R11:2023-12-31"
    additions.append(
        RuleGold(
            case_id=case,
            doc_id=doc["doc_id"],
            rule_code="R11",
            triggered=True,
            source_sha256=decision["source_sha256"],
            annotation_actor="codex-candidate-preparation",
            review_actor="user",
            review_receipt_sha256=hashlib.sha256(decision_path.read_bytes()).hexdigest(),
            kind="real_financial",
        )
    )
    bindings.append(
        {
            "case_id": case,
            "input_sha256": source["input_sha256"],
            "dataset_doc_id": doc["doc_id"],
            "source_sha256": decision["source_sha256"],
            "dependency_group": "entity:1673481:development-consumed",
            "event_key": "entity:1673481:R11:2023-12-31",
            "old_image_case_replaced": False,
            "independent_new_issuer": False,
        }
    )
    labels = old + additions
    if len({x.case_id for x in labels}) != len(labels):
        raise ValueError("重复标签身份")
    for label in additions:
        doc = by_sha[label.source_sha256]
        if doc["split"] != "dev" or not doc["content_exposed"]:
            raise ValueError("不能改动未见或其他split")
        doc["roles"] = sorted(set(doc["roles"]) | {"rule_test"})
    manifest = DatasetManifest.model_validate(data)
    for label in labels:
        doc = next(d for d in manifest.documents if str(d.doc_id) == str(label.doc_id))
        if doc.file_sha256 != label.source_sha256 or (
            label in additions and "rule_test" not in doc.roles
        ):
            raise ValueError("标签来源未登记规则开发用途")
    counts = [
        {
            "rule": code,
            "positive": sum(x.triggered for x in labels if x.rule_code == code),
            "negative": sum(not x.triggered for x in labels if x.rule_code == code),
        }
        for code in RULES
    ]
    summary = {
        "parent_gold": 74,
        "added_label_records": len(additions),
        "gold_records": len(labels),
        "positive": sum(x.triggered for x in labels),
        "negative": sum(not x.triggered for x in labels),
        "rules": counts,
        "dependency_groups_in_additions": 2,
        "sap_views": 8,
        "sap_unique_rule_times": 6,
        "sap_overlapping_version_views": 2,
        "independent_new_issuers": 0,
        "formal_independent_sample_gate_passed": False,
        "formal_frozen_gold_created": False,
        "legacy_dataset_roles_promoted": False,
        "threshold_calibration_executed": False,
        "model_calls": 0,
    }
    BASE.mkdir(exist_ok=True)
    outputs = {
        "combined-development-gold.json": [x.model_dump(mode="json") for x in labels],
        "dataset-with-reviewed-labels.json": manifest.model_dump(mode="json"),
        "runtime-label-bindings.json": bindings,
        "summary.json": summary,
        "parent-provenance.json": {
            "gold_sha256": hashlib.sha256(OLD.read_bytes()).hexdigest(),
            "dataset_sha256": hashlib.sha256(DATASET.read_bytes()).hexdigest(),
        },
    }
    for name, value in outputs.items():
        raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
        path = BASE / name
        if path.exists() and path.read_bytes() != raw:
            raise ValueError("禁止覆盖冻结标签后继")
        path.write_bytes(raw)
    print(json.dumps({k: v for k, v in summary.items() if k != "rules"}))


if __name__ == "__main__":
    main()
