"""转录用户对 F1～F9 的实际整体复核，保留原候选和历史快照。"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.evaluation import RuleGold
from app.runs.canonical import canonical_args_sha256
from scripts.p5_development_data import json_bytes, write_new

PACKET = ROOT / "docs/evaluation/p5/development-expansion-v3"
BATCH = PACKET / "batches/r05-cash-v1"
OUT = PACKET / "reviews/round-006"
ANSWER = "F1～F9：原文与现金范围一致，组成项完整，均未发现不平衡"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    manifest_raw = (BATCH / "manifest.json").read_bytes()
    for name, digest in json.loads(manifest_raw)["files"].items():
        if sha((BATCH / name).read_bytes()) != digest:
            raise ValueError("用户复核展示批次变化")
    raw_candidates = (PACKET / "candidates.jsonl").read_bytes()
    if (
        sha(raw_candidates)
        != json.loads((PACKET / "manifest.json").read_bytes())["files"]["candidates.jsonl"]
    ):
        raise ValueError("冻结候选变化")
    candidates = {c["case_id"]: c for c in map(json.loads, raw_candidates.splitlines())}
    cases = json.loads((BATCH / "cases.json").read_bytes())
    if len(cases) != 9 or [c["display_id"] for c in cases] != [f"F{i}" for i in range(1, 10)]:
        raise ValueError("整体答复必须对应 F1～F9 九个案例")
    records = []
    for case in cases:
        candidate = candidates[case["case_id"]]
        records.append(
            {
                "schema_version": "p5-independent-development-review-v1",
                "case_id": case["case_id"],
                "source_sha256": case["source_sha256"],
                "doc_id": candidate["doc_id"],
                "rule_code": "R05",
                "period": case["period"],
                "display_id": case["display_id"],
                "review_actor": "user",
                "annotation_actor": candidate["annotation_actor"],
                "date_local": "2026-10-18",
                "timezone": "Asia/Shanghai",
                "candidate_sha256": canonical_args_sha256(candidate),
                "cash_batch_manifest_sha256": sha(manifest_raw),
                "cash_source_evidence_sha256": sha(json_bytes(case["values"])),
                "reviewed_cell_ids": sorted(v["cell"]["cell_id"] for v in case["values"].values()),
                "reviewed_batch_case_ids": [c["case_id"] for c in cases],
                "reviewed_cash_scope": case["cash_scope_proposal"],
                "reviewed_component_roles": list(case["values"]),
                "responses": [
                    {
                        "question_reference": "call_86006de8228c472da7cb87a274eb151d",
                        "scope": "F1_to_F9_source_cash_scope_complete_components_and_equations",
                        "exact_answer": ANSWER,
                    }
                ],
                "source_consistency": "consistent",
                "scope_consistency": "consistent",
                "cash_components_complete": True,
                "numeric_rule_judgment": "no_imbalance_observed",
                "review_label": False,
                "additional_reason": None,
                "decision_basis": (
                    "用户明确确认 F1～F9 原文、现金范围一致且组成项完整，均未发现不平衡；"
                    "逐案例转录，未补写理由。"
                ),
                "status": "independently_reviewed_development_negative",
                "final_evaluation_gold_frozen": False,
                "runtime_cash_qualification_admitted": False,
            }
        )
    record_raw = json_bytes(records)
    write_new(OUT / "review.json", record_raw)
    golds = [
        RuleGold(
            case_id=r["case_id"],
            doc_id=r["doc_id"],
            rule_code="R05",
            triggered=False,
            source_sha256=r["source_sha256"],
            annotation_actor=r["annotation_actor"],
            review_actor=r["review_actor"],
            review_receipt_sha256=sha(record_raw),
            kind="real_financial",
        )
        for r in records
    ]
    write_new(OUT / "development-gold.json", json_bytes([g.model_dump(mode="json") for g in golds]))
    all_golds = []
    for folder in sorted(OUT.parent.glob("round-*")):
        data = json.loads((folder / "development-gold.json").read_bytes())
        all_golds += [
            RuleGold.model_validate(g) for g in (data if isinstance(data, list) else [data])
        ]
    if len({g.case_id for g in all_golds}) != len(all_golds):
        raise ValueError("复核案例重复")
    progress = json.loads((OUT.parent / "round-005/progress.json").read_bytes())
    progress.update(
        reviewed_positive_gold=sum(g.triggered for g in all_golds),
        reviewed_negative_gold=sum(not g.triggered for g in all_golds),
        pending_review_cases=len(candidates) - len(all_golds),
        admitted_runtime_disclosures=5,
        admitted_runtime_cash_compositions=0,
        included_rounds=[p.name for p in sorted(OUT.parent.glob("round-*"))],
        files={
            name: sha((OUT / name).read_bytes())
            for name in ("review.json", "development-gold.json")
        },
    )
    for rule in progress["rules"]:
        matching = [g for g in all_golds if g.rule_code == rule["rule_code"]]
        rule["reviewed_positive_gold"] = sum(g.triggered for g in matching)
        rule["reviewed_negative_gold"] = sum(not g.triggered for g in matching)
        rule["ready"] = (
            rule["reviewed_positive_gold"] >= rule["required_positive_gold"]
            and rule["reviewed_negative_gold"] >= rule["required_negative_gold"]
        )
    write_new(OUT / "progress.json", json_bytes(progress))
    return {
        k: progress[k]
        for k in ("reviewed_positive_gold", "reviewed_negative_gold", "pending_review_cases")
    }


if __name__ == "__main__":
    sys.stdout.write(json.dumps(build()) + "\n")
