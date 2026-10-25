"""记录本轮实际共同答复；按既有方向约束投射来源级标签，不补运行批准。"""

from __future__ import annotations

import json
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture import BASE, EXPOSURE, PRIOR, encoded, sha, write_new
from verify import validate_cases

from app.diligence.evaluation import RuleGold


def project(cases, response):
    if (
        response["response_exact"] != "已核对原文 值得提醒"
        or response["case_ids_in_question"] != [c["case_id"] for c in cases]
        or response["user_source_checked"] is not True
    ):
        raise ValueError("实际原文核对、共同答复或本轮范围变化")
    notices = []
    added = []
    response_sha = sha(encoded(response))
    for case in cases:
        deferred = (
            case["rule_code"] == "R06"
            and Fraction(case["calculation"]["growth_difference"]["fraction"]) <= 0
        )
        notice = {
            "case_id": case["case_id"],
            "display_id": case["display_id"],
            "rule_code": case["rule_code"],
            "candidate_sha256": sha(encoded(case)),
            "source_sha256": case["source"]["sha256"],
            "review_response_sha256": response_sha,
            "review_actor": "user",
            "review_exact": response["response_exact"],
            "user_source_checked": True,
            "user_reason_verbatim": None,
            "notice_judgment": "worthy_of_separate_notice",
            "rule_gold_projection": "deferred_direction_mismatch"
            if deferred
            else "source_level_positive",
            "projection_basis": (
                "ADR-0056：现金流增速更快的正向提醒保留意见，不投射为单向规则标签"
                if deferred
                else "本轮对该规则的明确提醒问题已取得本人原文核对与正向判断"
            ),
            "runtime_admitted": False,
            "business_threshold": None,
            "dependency_keys": case.get(
                "dependency_keys",
                [
                    f"SEC-{case['source']['cik']}-fy{case['source']['fiscal_year']}",
                    f"entity:{case['source']['cik']}:development-consumed",
                ],
            ),
        }
        if case["rule_code"] == "R12":
            notice["runtime_qualification_open"] = case["qualification_open"]
            notice["source_supported_impact"] = case["source_supported_impact"]
            notice["material_proposition_approved"] = False
            notice["disclosure_receipt_issued"] = False
        notices.append(notice)
        if deferred:
            continue
        added.append(
            RuleGold(
                case_id=case["case_id"],
                doc_id=case["source"]["exposure_doc_id"],
                rule_code=case["rule_code"],
                triggered=True,
                source_sha256=case["source"]["sha256"],
                annotation_actor="codex-candidate-preparation",
                review_actor="user",
                review_receipt_sha256=response_sha,
                kind="real_financial",
            ).model_dump(mode="json")
        )
    return notices, added


def payloads():
    cases = json.loads((BASE / "candidates.json").read_bytes())
    validate_cases(cases)
    response = {
        "schema_version": "p5-source-review-response-v1",
        "date_local": "2026-10-25",
        "question_reference": "request_user_input_async:call_d9e101fa44984fe08c4061f7484b538a",
        "case_ids_in_question": [c["case_id"] for c in cases],
        "display_ids_in_question": [c["display_id"] for c in cases],
        "review_card_sha256": sha((BASE / "review.md").read_bytes()),
        "response_exact": "已核对原文 值得提醒",
        "user_source_checked": True,
        "scope_interpretation": "对本轮列示四项的共同答复，未逐项区分",
        "user_reason_verbatim": None,
        "review_actor": "user",
    }
    notices, added = project(cases, response)
    baseline_raw = (PRIOR / "combined-development-gold.json").read_bytes()
    baseline = json.loads(baseline_raw)
    if len(baseline) != 69 or sum(g["triggered"] for g in baseline) != 31:
        raise ValueError("69 条既有标签基线变化")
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
        "independent_development_gold": len(combined),
        "positive": sum(g["triggered"] for g in combined),
        "negative": sum(not g["triggered"] for g in combined),
        "positive_quota_gap": sum(r["positive_gap"] for r in readiness),
        "negative_quota_gap": sum(r["negative_gap"] for r in readiness),
        "rules_meeting_minimum_count": sum(r["minimum_count_ready"] for r in readiness),
        "baseline_gold_sha256": sha(baseline_raw),
        "exposure_manifest_sha256": sha(EXPOSURE.read_bytes()),
        "new_gold_negative": 0,
        "new_runtime_inputs": 0,
        "new_source_families": 0,
        "new_database_writes": 0,
        "model_send_attempts": 0,
        "thresholds_calibrated": False,
    }
    return {
        "review-response.json": encoded(response),
        "notice-records.json": encoded(notices),
        "development-gold.json": encoded(added),
        "combined-development-gold.json": encoded(combined),
        "label-readiness.json": encoded(readiness),
        "label-summary.json": encoded(summary),
    }


def main():
    result = payloads()
    for name, raw in result.items():
        write_new(BASE / name, raw)
    sys.stdout.write(result["label-summary.json"].decode())


if __name__ == "__main__":
    main()
