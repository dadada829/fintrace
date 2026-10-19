"""按明确问答范围转录商誉复核；不扩大到其他 H 项或批准业务阈值。"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.contracts import SnapshotFact
from app.diligence.evaluation import RuleGold
from app.runs.canonical import canonical_args_sha256
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_growth_review import sha

PACKET = ROOT / "docs/evaluation/p5/development-expansion-v3"
BATCH = PACKET / "batches/r09-goodwill-v1"
APPROVALS = {
    "round-008": {
        "ids": ("H1", "H2"),
        "previous": "round-007",
        "question_reference": "call_d54fb1921bf44b16ab689e03ed1bdc47",
        "scope": "only_H1_H2_source_date_scope_and_high_goodwill_notice",
        "exact_answer": "一致 值得提醒",
        "decision_basis": (
            "本次问题仅列 H1/H2；用户整体回复原文一致、值得提醒，逐案例转录，"
            "不推及 H3～H10 或业务阈值。"
        ),
    },
    "round-009": {
        "ids": ("H3", "H4"),
        "previous": "round-008",
        "question_reference": "call_daea114b498049eaa2214852d5665f5f",
        "scope": "only_H3_H4_source_date_scope_and_high_goodwill_notice",
        "exact_answer": "一致 值得提醒",
        "decision_basis": (
            "本次问题仅列 H3/H4；用户整体回复原文一致、值得提醒，逐案例转录，"
            "不推及 H5～H10 或业务阈值。"
        ),
    },
    "round-010": {
        "ids": ("H5", "H6"),
        "previous": "round-009",
        "question_reference": "call_b5d4321a22eb4c32944bee7158a2eec7",
        "scope": "only_H5_H6_source_date_scope_and_high_goodwill_notice",
        "exact_answer": "一致 值得提醒",
        "decision_basis": (
            "本次问题仅列 H5/H6；用户整体回复原文一致、值得提醒，逐案例转录，"
            "不推及 H7～H10 或业务阈值。"
        ),
    },
    "round-011": {
        "ids": ("H7", "H8"),
        "previous": "round-010",
        "question_reference": "call_e7ba004759a54d5a86466228c284b99a",
        "scope": "only_H7_H8_source_date_scope_and_high_goodwill_notice",
        "exact_answer": "一致 值得提醒",
        "decision_basis": (
            "本次问题仅列 H7/H8；用户整体回复原文一致、值得提醒，逐案例转录，"
            "不推及 H9/H10 或业务阈值。"
        ),
    },
    "round-012": {
        "ids": ("H9", "H10"),
        "previous": "round-011",
        "date_local": "2026-10-19",
        "question_reference": "call_e8f5f76f735942a0994bcff140eda906",
        "scope": "only_H9_H10_source_date_scope_and_high_goodwill_notice",
        "exact_answer": "一致 值得提醒",
        "decision_basis": (
            "本次问题仅列 H9/H10；用户整体回复原文一致、值得提醒，逐案例转录，"
            "不批准其他案例或业务阈值。"
        ),
    },
}


def responses_for(approval):
    return [{k: approval[k] for k in ("question_reference", "scope", "exact_answer")}]


def check_record(record, case, candidate, batch_sha):
    matching = [a for a in APPROVALS.values() if record["responses"] == responses_for(a)]
    if len(matching) != 1:
        raise ValueError("H 批复核范围没有对应的实际用户答复")
    approval = matching[0]
    approved = [
        c
        for c in json.loads((BATCH / "cases.json").read_bytes())
        if c["display_id"] in approval["ids"]
    ]
    if (
        case["display_id"] not in approval["ids"]
        or record["display_id"] != case["display_id"]
        or record["case_id"] != case["case_id"]
        or record["candidate_sha256"] != canonical_args_sha256(candidate)
        or record["source_sha256"] != candidate["source_sha256"]
        or record["doc_id"] != candidate["doc_id"]
        or record["period"] != candidate["period"]
        or record["goodwill_batch_manifest_sha256"] != batch_sha
        or record["goodwill_evidence_sha256"] != sha(json_bytes(case))
        or record["reviewed_batch_case_ids"] != [c["case_id"] for c in approved]
        or record["responses"] != responses_for(approval)
        or record["source_consistency"] != "consistent"
        or record["scope_consistency"] != "consistent"
        or record["notice_judgment"] != "worthy_of_separate_notice"
        or record["review_label"] is not True
        or record["review_actor"] != "user"
        or record["annotation_actor"] != candidate["annotation_actor"]
        or record["additional_reason"] is not None
    ):
        raise ValueError("H 批复核范围、原文或实际判断不一致")
    for fact_data in case["facts"].values():
        fact = SnapshotFact.model_validate(fact_data)
        if (
            fact.period.model_dump(mode="json") != case["period"]
            or fact.source.file_sha256 != case["source_sha256"]
        ):
            raise ValueError("商誉/权益事实的期间或原件身份不符")


def build(round_name="round-008"):
    approval = APPROVALS[round_name]
    out = PACKET / "reviews" / round_name
    manifest_raw = (BATCH / "manifest.json").read_bytes()
    for name, digest in json.loads(manifest_raw)["files"].items():
        if sha((BATCH / name).read_bytes()) != digest:
            raise ValueError("已展示商誉复核材料变化")
    candidates_raw = (PACKET / "candidates.jsonl").read_bytes()
    if (
        sha(candidates_raw)
        != json.loads((PACKET / "manifest.json").read_bytes())["files"]["candidates.jsonl"]
    ):
        raise ValueError("原候选变化")
    candidates = {c["case_id"]: c for c in map(json.loads, candidates_raw.splitlines())}
    cases = [
        c
        for c in json.loads((BATCH / "cases.json").read_bytes())
        if c["display_id"] in approval["ids"]
    ]
    if tuple(c["display_id"] for c in cases) != approval["ids"]:
        raise ValueError("本次只能保存对应问答明确提出的两项")
    records = []
    for case in cases:
        candidate = candidates[case["case_id"]]
        record = {
            "schema_version": "p5-independent-development-review-v1",
            "case_id": case["case_id"],
            "source_sha256": candidate["source_sha256"],
            "doc_id": candidate["doc_id"],
            "rule_code": "R09",
            "period": case["period"],
            "display_id": case["display_id"],
            "review_actor": "user",
            "annotation_actor": candidate["annotation_actor"],
            "date_local": approval.get("date_local", "2026-10-18"),
            "timezone": "Asia/Shanghai",
            "candidate_sha256": canonical_args_sha256(candidate),
            "goodwill_batch_manifest_sha256": sha(manifest_raw),
            "goodwill_evidence_sha256": sha(json_bytes(case)),
            "reviewed_batch_case_ids": [c["case_id"] for c in cases],
            "responses": responses_for(approval),
            "source_consistency": "consistent",
            "scope_consistency": "consistent",
            "notice_judgment": "worthy_of_separate_notice",
            "review_label": True,
            "additional_reason": None,
            "status": "independently_reviewed_development_positive",
            "decision_basis": approval["decision_basis"],
            "final_evaluation_gold_frozen": False,
            "thresholds_calibrated": False,
        }
        check_record(record, case, candidate, sha(manifest_raw))
        records.append(record)
    record_raw = json_bytes(records)
    write_new(out / "review.json", record_raw)
    golds = [
        RuleGold(
            case_id=r["case_id"],
            doc_id=r["doc_id"],
            rule_code="R09",
            triggered=True,
            source_sha256=r["source_sha256"],
            annotation_actor=r["annotation_actor"],
            review_actor=r["review_actor"],
            review_receipt_sha256=sha(record_raw),
            kind="real_financial",
        )
        for r in records
    ]
    write_new(out / "development-gold.json", json_bytes([g.model_dump(mode="json") for g in golds]))
    folders = [p for p in sorted(out.parent.glob("round-*")) if p.name <= out.name]
    labels, reviewed = [], []
    for folder in folders:
        data = json.loads((folder / "development-gold.json").read_bytes())
        labels += [RuleGold.model_validate(g) for g in (data if isinstance(data, list) else [data])]
        data = json.loads((folder / "review.json").read_bytes())
        reviewed += [r["case_id"] for r in (data if isinstance(data, list) else [data])]
    if len(set(reviewed)) != len(reviewed) or len({g.case_id for g in labels}) != len(labels):
        raise ValueError("案例不能重复计入复核或标签数")
    all_cases = {c["case_id"]: c for c in json.loads((BATCH / "cases.json").read_bytes())}
    goodwill_labels = [g for g in labels if g.rule_code == "R09"]
    historical_reasons = {
        2: "仅两条正例、零负例，不足以选定阈值或通过每规则五正五负门。",
        4: "目前四条正例、零负例，不足以选定阈值或通过每规则五正五负门。",
    }
    constraints = {
        "schema_version": "p5-r09-development-threshold-constraints-v1",
        "reviewed_positive_cases": len(goodwill_labels),
        "reviewed_negative_cases": 0,
        "threshold_minimum_inclusive": "0",
        "threshold_maximum_exclusive": str(
            min(Decimal(all_cases[g.case_id]["goodwill_to_equity"]) for g in goodwill_labels)
        ),
        "strict_operator": "ratio > threshold",
        "threshold_calibrated": False,
        "runtime_threshold": None,
        "reason": historical_reasons.get(
            len(goodwill_labels),
            f"目前 {len(goodwill_labels)} 条正例、零负例，不足以选定阈值或通过每规则五正五负门。",
        ),
        "review_record_sha256": sha(record_raw),
        "model_send_attempts": 0,
    }
    write_new(out / "calibration-constraints.json", json_bytes(constraints))
    progress = json.loads((out.parent / approval["previous"] / "progress.json").read_bytes())
    progress.update(
        independently_reviewed_cases=len(reviewed),
        usable_rule_gold_cases=len(labels),
        reviewed_cases_without_rule_gold=len(reviewed) - len(labels),
        reviewed_positive_gold=sum(g.triggered for g in labels),
        reviewed_negative_gold=sum(not g.triggered for g in labels),
        pending_review_cases=len(candidates) - len(reviewed),
        pending_rule_gold_cases=len(candidates) - len(labels),
        included_rounds=[p.name for p in folders],
        files={
            name: sha((out / name).read_bytes())
            for name in ("review.json", "development-gold.json", "calibration-constraints.json")
        },
    )
    for rule in progress["rules"]:
        matching = [g for g in labels if g.rule_code == rule["rule_code"]]
        rule["reviewed_positive_gold"] = sum(g.triggered for g in matching)
        rule["reviewed_negative_gold"] = sum(not g.triggered for g in matching)
        rule["ready"] = (
            rule["reviewed_positive_gold"] >= rule["required_positive_gold"]
            and rule["reviewed_negative_gold"] >= rule["required_negative_gold"]
        )
    write_new(out / "progress.json", json_bytes(progress))
    return {
        k: progress[k]
        for k in (
            "independently_reviewed_cases",
            "usable_rule_gold_cases",
            "reviewed_positive_gold",
            "reviewed_negative_gold",
            "reviewed_cases_without_rule_gold",
            "pending_review_cases",
            "pending_rule_gold_cases",
        )
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--round", choices=tuple(APPROVALS), default="round-008")
    args = parser.parse_args()
    sys.stdout.write(json.dumps(build(args.round)) + "\n")
