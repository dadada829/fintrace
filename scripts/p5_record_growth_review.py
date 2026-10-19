"""保存 G 批全部提醒判断；期间或规则方向不符者保留意见，不擅自填规则标签。"""

from __future__ import annotations

import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.evaluation import RuleGold
from app.runs.canonical import canonical_args_sha256
from scripts.p5_development_data import json_bytes, write_new

PACKET = ROOT / "docs/evaluation/p5/development-expansion-v3"
BATCH = PACKET / "batches/r06-growth-v1"
OUT = PACKET / "reviews/round-007"
RESPONSES = [
    {
        "question_reference": "user_reply_after_period_recommendation",
        "scope": "period_recommendation_source_consistency_and_notice_judgment",
        "exact_answer": "按照你的建议来 原文一致 值得提醒",
    },
    {
        "question_reference": "call_09e02399f9cf4bd4837b1e6a356ba1e5",
        "scope": "explicitly_all_G1_to_G6",
        "exact_answer": "全部",
    },
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def disposition(case):
    reasons = []
    if case["day_count_difference"] > 1:
        reasons.append("period_length_excluded_from_calibration")
    if Decimal(case["growth_difference"]) <= 0:
        reasons.append("notice_outside_current_r06_direction")
    return reasons


def check_record(record, case, candidate, batch_sha):
    expected_reasons = disposition(case)
    if (
        record["candidate_sha256"] != canonical_args_sha256(candidate)
        or record["source_sha256"] != candidate["source_sha256"]
        or record["doc_id"] != candidate["doc_id"]
        or record["growth_batch_manifest_sha256"] != batch_sha
        or record["growth_evidence_sha256"] != sha(json_bytes(case))
        or record["responses"] != RESPONSES
        or record["source_consistency"] != "consistent"
        or record["notice_judgment"] != "worthy_of_separate_notice"
        or record["period_policy_max_day_difference"] != 1
        or record["period_disposition"]
        != (
            "display_only_excluded_calibration"
            if case["day_count_difference"] > 1
            else "accepted_complete_annual_period"
        )
        or record["reviewed_batch_case_ids"]
        != [c["case_id"] for c in json.loads((BATCH / "cases.json").read_bytes())]
        or record["exclusion_reasons"] != expected_reasons
        or record["review_label"] != (None if expected_reasons else True)
        or record["review_actor"] != "user"
        or record["annotation_actor"] != candidate["annotation_actor"]
        or record["additional_reason"] is not None
    ):
        raise ValueError("G 批原始判断、源证据或规则适用范围变化")


def build():
    manifest_raw = (BATCH / "manifest.json").read_bytes()
    for name, digest in json.loads(manifest_raw)["files"].items():
        if sha((BATCH / name).read_bytes()) != digest:
            raise ValueError("已复核 G 批展示材料变化")
    cases = json.loads((BATCH / "cases.json").read_bytes())
    if [c["display_id"] for c in cases] != [f"G{i}" for i in range(1, 7)]:
        raise ValueError("用户确认范围须为 G1～G6 全部")
    candidates_raw = (PACKET / "candidates.jsonl").read_bytes()
    if (
        sha(candidates_raw)
        != json.loads((PACKET / "manifest.json").read_bytes())["files"]["candidates.jsonl"]
    ):
        raise ValueError("冻结候选包变化")
    candidates = {c["case_id"]: c for c in map(json.loads, candidates_raw.splitlines())}
    records = []
    for case in cases:
        candidate = candidates[case["case_id"]]
        reasons = disposition(case)
        record = {
            "schema_version": "p5-independent-development-review-v1",
            "case_id": case["case_id"],
            "source_sha256": candidate["source_sha256"],
            "doc_id": candidate["doc_id"],
            "rule_code": "R06",
            "period": case["period"],
            "display_id": case["display_id"],
            "review_actor": "user",
            "annotation_actor": candidate["annotation_actor"],
            "date_local": "2026-10-18",
            "timezone": "Asia/Shanghai",
            "candidate_sha256": canonical_args_sha256(candidate),
            "growth_batch_manifest_sha256": sha(manifest_raw),
            "growth_evidence_sha256": sha(json_bytes(case)),
            "reviewed_batch_case_ids": [c["case_id"] for c in cases],
            "responses": RESPONSES,
            "source_consistency": "consistent",
            "notice_judgment": "worthy_of_separate_notice",
            "period_policy_max_day_difference": 1,
            "period_disposition": "display_only_excluded_calibration"
            if case["day_count_difference"] > 1
            else "accepted_complete_annual_period",
            "exclusion_reasons": reasons,
            "review_label": None if reasons else True,
            "additional_reason": None,
            "status": "independently_reviewed_notice_pending_rule_gold"
            if reasons
            else "independently_reviewed_development_positive",
            "decision_basis": (
                "用户确认六项原文一致且均值得提醒，并采纳已说明的期间建议。"
                "保留全部提醒意见；周数差或反向增速案例暂不投射为当前单向 R06 触发标签。"
            ),
            "final_evaluation_gold_frozen": False,
            "thresholds_calibrated": False,
        }
        check_record(record, case, candidate, sha(manifest_raw))
        records.append(record)
    raw = json_bytes(records)
    write_new(OUT / "review.json", raw)
    golds = [
        RuleGold(
            case_id=r["case_id"],
            doc_id=r["doc_id"],
            rule_code="R06",
            triggered=True,
            source_sha256=r["source_sha256"],
            annotation_actor=r["annotation_actor"],
            review_actor=r["review_actor"],
            review_receipt_sha256=sha(raw),
            kind="real_financial",
        )
        for r in records
        if r["review_label"] is True
    ]
    write_new(OUT / "development-gold.json", json_bytes([g.model_dump(mode="json") for g in golds]))
    folders = [p for p in sorted(OUT.parent.glob("round-*")) if p.name <= OUT.name]
    labels, reviewed_ids = [], []
    for folder in folders:
        data = json.loads((folder / "development-gold.json").read_bytes())
        labels += [RuleGold.model_validate(g) for g in (data if isinstance(data, list) else [data])]
        data = json.loads((folder / "review.json").read_bytes())
        reviewed_ids += [r["case_id"] for r in (data if isinstance(data, list) else [data])]
    if len(set(reviewed_ids)) != len(reviewed_ids):
        raise ValueError("复核案例重复")
    progress = json.loads((OUT.parent / "round-006/progress.json").read_bytes())
    progress.update(
        independently_reviewed_cases=len(reviewed_ids),
        usable_rule_gold_cases=len(labels),
        reviewed_cases_without_rule_gold=len(reviewed_ids) - len(labels),
        reviewed_positive_gold=sum(g.triggered for g in labels),
        reviewed_negative_gold=sum(not g.triggered for g in labels),
        pending_review_cases=len(candidates) - len(reviewed_ids),
        pending_rule_gold_cases=len(candidates) - len(labels),
        admitted_runtime_cash_compositions=9,
        included_rounds=[p.name for p in folders],
        files={
            name: sha((OUT / name).read_bytes())
            for name in ("review.json", "development-gold.json")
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
    write_new(OUT / "progress.json", json_bytes(progress))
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
    sys.stdout.write(json.dumps(build()) + "\n")
