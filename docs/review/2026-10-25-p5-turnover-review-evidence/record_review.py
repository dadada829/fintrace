"""保存五项实际共同答复；三项增加投射来源级正例，两项下降保留提醒意见。"""

from __future__ import annotations

import json
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare import BASE, EXPOSURE, GOLD, encoded, freeze, historical, sha, write_new
from verify import inputs, validate

from app.diligence.evaluation import RuleGold


def project(cases, response, manifest):
    if (
        response["response_exact"] != "值得提醒 已核对原文"
        or response["user_source_checked"] is not True
        or response["case_ids_in_question"] != [c["case_id"] for c in cases]
    ):
        raise ValueError("实际共同答复、核对方式或范围不符")
    old, _ = historical()
    by_hash = {s["source_sha256"]: s for s in manifest["sources"]}
    notices, gold = [], []
    for case, (_, prior) in zip(cases, old, strict=True):
        if case["case_id"] != prior["case_id"]:
            raise ValueError("案例身份变化")
        deferred = Fraction(case["calculation"]["exact_delta_fraction"]) <= 0
        source = by_hash[prior["source_sha256"]]
        notices.append(
            {
                "display_id": case["display_id"],
                "case_id": case["case_id"],
                "rule_code": case["rule_code"],
                "candidate_sha256": sha(encoded(case)),
                "review_response_sha256": sha(encoded(response)),
                "review_actor": "user",
                "review_exact": response["response_exact"],
                "user_source_checked": True,
                "user_reason_verbatim": None,
                "notice_judgment": "worthy_of_separate_notice",
                "rule_gold_projection": "deferred_direction_mismatch"
                if deferred
                else "source_level_positive",
                "projection_basis": "ADR-0056：周转下降的正向提醒不投射为单向规则标签"
                if deferred
                else "本人原文核对及该增加案例的明确提醒判断",
                "dependency_group": case["dependency_group"],
                "supporting_source_sha256": sorted(
                    {c["source_sha256"] for c in case["source_cells"].values()}
                ),
                "runtime_admitted": False,
                "business_threshold": None,
            }
        )
        if not deferred:
            gold.append(
                RuleGold(
                    case_id=case["case_id"],
                    doc_id=source["exposure_doc_id"],
                    rule_code=case["rule_code"],
                    triggered=True,
                    source_sha256=prior["source_sha256"],
                    annotation_actor="codex-candidate-preparation",
                    review_actor="user",
                    review_receipt_sha256=sha(encoded(response)),
                    kind="real_financial",
                ).model_dump(mode="json")
            )
    return notices, gold


def payloads():
    validate(*inputs())
    manifest = freeze()
    cases = json.loads((BASE / "candidates.json").read_bytes())
    response = {
        "schema_version": "p5-source-review-response-v1",
        "date_local": "2026-10-25",
        "question_reference": "request_user_input_async:call_cb3702e652144ae59ade98c6dc38be6e",
        "case_ids_in_question": [c["case_id"] for c in cases],
        "display_ids_in_question": [c["display_id"] for c in cases],
        "review_card_sha256": sha((BASE / "review.md").read_bytes()),
        "response_exact": "值得提醒 已核对原文",
        "user_source_checked": True,
        "scope_interpretation": "对问题所列五项的共同答复，未逐项区分",
        "user_reason_verbatim": None,
        "review_actor": "user",
    }
    notices, added = project(cases, response, manifest)
    baseline_raw = GOLD.read_bytes()
    baseline = json.loads(baseline_raw)
    if len(baseline) != 71 or sum(g["triggered"] for g in baseline) != 33:
        raise ValueError("71 条既有标签基线变化")
    combined = baseline + added
    if len({g["case_id"] for g in combined}) != len(combined):
        raise ValueError("重复标签")
    docs = {d["doc_id"]: d for d in json.loads(EXPOSURE.read_bytes())["documents"]}
    for gold in combined:
        RuleGold.model_validate(gold)
        if docs[gold["doc_id"]]["file_sha256"] != gold["source_sha256"]:
            raise ValueError("标签来源不属于现有曝光清单")
    readiness = []
    for number in range(1, 13):
        rule = f"R{number:02}"
        selected = [g for g in combined if g["rule_code"] == rule]
        positive = sum(g["triggered"] for g in selected)
        negative = len(selected) - positive
        readiness.append(
            {
                "rule_code": rule,
                "positive": positive,
                "negative": negative,
                "positive_gap": max(0, 5 - positive),
                "negative_gap": max(0, 5 - negative),
                "minimum_count_ready": positive >= 5 and negative >= 5,
            }
        )
    summary = {
        "new_notice_judgments": len(notices),
        "new_source_level_gold": len(added),
        "deferred_direction_mismatch": [
            n["display_id"]
            for n in notices
            if n["rule_gold_projection"] == "deferred_direction_mismatch"
        ],
        "development_gold": len(combined),
        "positive": sum(g["triggered"] for g in combined),
        "negative": sum(not g["triggered"] for g in combined),
        "positive_quota_gap": sum(r["positive_gap"] for r in readiness),
        "negative_quota_gap": sum(r["negative_gap"] for r in readiness),
        "rules_meeting_minimum_count": sum(r["minimum_count_ready"] for r in readiness),
        "baseline_gold_sha256": sha(baseline_raw),
        "review_dependency_groups": 3,
        "new_runtime_inputs": 0,
        "new_source_families": 0,
        "new_database_writes": 0,
        "new_gold_negative": 0,
        "model_send_attempts": 0,
        "thresholds_calibrated": False,
    }
    return {
        name: encoded(value)
        for name, value in {
            "review-response.json": response,
            "notice-records.json": notices,
            "development-gold.json": added,
            "combined-development-gold.json": combined,
            "label-readiness.json": readiness,
            "label-summary.json": summary,
        }.items()
    }


if __name__ == "__main__":
    result = payloads()
    for name, raw in result.items():
        write_new(BASE / name, raw)
    sys.stdout.write(result["label-summary.json"].decode())
