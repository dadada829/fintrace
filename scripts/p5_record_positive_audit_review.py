"""保存 P1～P6 用户原答复，核验独立开发标签，分开原池与补充案例。"""

from __future__ import annotations

import argparse
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.evaluation import RuleGold
from scripts import p5_prepare_positive_audits as preparation
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_assisted_direction_review import PACKET, frozen_files, sha

OUT = PACKET / "reviews/supplemental/round-001"
CALL_ID = "call_53bedb4625cb44a9830d6b33f504d72b"
ANSWER = "一致 需要单独提醒"
QUESTION = "新批次 P 的六张审计复核卡已备好：docs/evaluation/p5/development-expansion-v3/batches/r11-positive-audits-v1/REVIEW-CARDS.md。请独立核对 P1～P6 的原件后，按编号回复“原文是否一致；是否需要单独提醒”，可分批、也可保留判断不了。P1～P5 是持续经营疑虑，P6 是财报保留意见；只有六项都实际核对后才整体确认。先前已完成的复核无需重复，我会继续验证来源、图片和意见范围。"  # noqa: E501


def binding(case):
    return {
        "display_id": case["display_id"],
        "case_id": case["case_id"],
        "source_sha256": case["source_sha256"],
        "candidate_sha256": sha(json_bytes(case)),
        "report_scope_sha256": case.get("report_scope", {}).get("blocks_sha256"),
        "image_sha256": [a["source_sha256"] for a in case.get("image_assets", ())],
    }


def verify_receipt(receipt, cases, manifest_sha):
    expected_ids = [f"P{i}" for i in range(1, 7)]
    if (
        [c["display_id"] for c in cases] != expected_ids
        or receipt["question_verbatim"] != QUESTION
        or receipt["question_call_id"] != CALL_ID
        or receipt["answer_verbatim"] != ANSWER
        or receipt["review_actor"] != "user"
        or receipt["annotation_actor"] != "codex-candidate-preparation"
        or receipt["reviewed_display_ids"] != expected_ids
        or receipt["preparation_manifest_sha256"] != manifest_sha
        or receipt["review_cards_sha256"] != sha((preparation.OUT / "REVIEW-CARDS.md").read_bytes())
        or receipt["case_bindings"] != [binding(c) for c in cases]
        or receipt["reviewer_additional_reason"] is not None
        or not receipt["source_consistent"]
        or not receipt["requires_separate_notice"]
        or any(c["rule_code"] != "R11" or not c["proposed_rule_label"] for c in cases)
        or len({c["event_dependency_key"] for c in cases}) != len(cases)
    ):
        raise ValueError("用户原答复、复核范围、独立责任或原件绑定不一致")


def current_readiness(base, added, original):
    ids = {g["case_id"] for g in original}
    events = set()
    rows = {r["rule_code"]: dict(r) for r in base["rules"]}
    for value in added:
        gold = RuleGold.model_validate(value)
        if gold.case_id in ids or gold.kind != "real_financial":
            raise ValueError("补充标签重复或并非真实财务独立标签")
        if (str(gold.doc_id), gold.rule_code) in events:
            raise ValueError("同一来源及规则不能通过改 case_id 再增加标签")
        ids.add(gold.case_id)
        rows[gold.rule_code]["positive" if gold.triggered else "negative"] += 1
        events.add((str(gold.doc_id), gold.rule_code))
    for r in rows.values():
        r["positive_quota_gap"] = max(0, 5 - r["positive"])
        r["negative_quota_gap"] = max(0, 5 - r["negative"])
        r["label_quota_ready"] = not (r["positive_quota_gap"] or r["negative_quota_gap"])
    return base | {
        "independent_gold_cases": len(ids),
        "rules": list(rows.values()),
        "rules_meeting_label_quota": sum(r["label_quota_ready"] for r in rows.values()),
        "positive_quota_gap": sum(r["positive_quota_gap"] for r in rows.values()),
        "negative_quota_gap": sum(r["negative_quota_gap"] for r in rows.values()),
        "supplemental_gold_added": len(added),
        "supplemental_source_rule_pairs": len(events),
        "original_192_case_labels_changed": 0,
        "label_quota_ready_is_not_rule_acceptance": True,
    }


def build_payloads():
    manifest_sha = frozen_files(preparation.OUT)
    # 回读真实字节、报告范围和图片；不是只核对一份手填 PASS 文件。
    replay = preparation.build_payloads()
    if any((preparation.OUT / name).read_bytes() != raw for name, raw in replay.items()):
        raise ValueError("已展示候选无法从原件回放")
    cases = json.loads(replay["cases.json"])
    docs = json.loads(replay["dataset-with-audits.json"])["documents"]
    source_docs = {d["file_sha256"]: d for d in docs}
    receipt = {
        "schema_version": "p5-supplemental-independent-review-v1",
        "date_local": "2026-10-19",
        "timezone": "Asia/Shanghai",
        "source": "send_user_message_question_reply",
        "question_call_id": CALL_ID,
        "question_item": 0,
        "question_verbatim": QUESTION,
        "answer_verbatim": ANSWER,
        "review_actor": "user",
        "annotation_actor": "codex-candidate-preparation",
        "reviewer_additional_reason": None,
        "reviewed_display_ids": [c["display_id"] for c in cases],
        "source_consistent": True,
        "requires_separate_notice": True,
        "preparation_manifest_sha256": manifest_sha,
        "review_cards_sha256": sha((preparation.OUT / "REVIEW-CARDS.md").read_bytes()),
        "case_bindings": [binding(c) for c in cases],
        "scope_interpretation": "提问明确限定 P1～P6，并要求六项实际核对后才整体确认；用户整体回答两个判断，据此记录该六项，不推广到原 192 项或其他候选。",  # noqa: E501
        "final_evaluation_gold_frozen": False,
        "runtime_disclosure_qualification_admitted": False,
    }
    verify_receipt(receipt, cases, manifest_sha)
    receipt_sha = sha(json_bytes(receipt))
    added = []
    for case in cases:
        doc = source_docs[case["source_sha256"]]
        if doc["split"] != "dev" or not doc["content_exposed"] or doc.get("derived_from"):
            raise ValueError("独立案例必须绑定登记的开发年报，不能将图片另计一例")
        gold = RuleGold(
            case_id=case["case_id"],
            doc_id=doc["doc_id"],
            rule_code="R11",
            triggered=True,
            source_sha256=case["source_sha256"],
            annotation_actor=receipt["annotation_actor"],
            review_actor=receipt["review_actor"],
            review_receipt_sha256=receipt_sha,
            kind="real_financial",
        )
        added.append(gold.model_dump(mode="json"))
    base = preparation.timing.negatives.events.label_readiness()
    progress = json.loads((PACKET / "reviews/round-012/progress.json").read_bytes())
    original = []
    for name in progress["included_rounds"]:
        value = json.loads((PACKET / "reviews" / name / "development-gold.json").read_bytes())
        original.extend(value if isinstance(value, list) else [value])
    if len(original) != base["independent_gold_cases"]:
        raise ValueError("原池独立标签重算不一致")
    readiness = current_readiness(base, added, original)
    dataset = json.loads(replay["dataset-with-audits.json"])
    combined = original + added
    summary = {
        "date_local": "2026-10-19",
        "new_independent_reviews": len(added),
        "new_positive_gold": sum(g["triggered"] for g in added),
        "independent_gold_cases": len(combined),
        "positive_gold": sum(g["triggered"] for g in combined),
        "negative_gold": sum(not g["triggered"] for g in combined),
        "independently_reviewed_cases": progress["candidate_cases"]
        - progress["pending_review_cases"]
        + len(added),
        "original_packet": {
            "candidate_cases": progress["candidate_cases"],
            "independently_reviewed_cases": progress["candidate_cases"]
            - progress["pending_review_cases"],
            "independent_gold_cases": len(original),
            "pending_independent_review_cases": progress["pending_review_cases"],
            "pending_independent_rule_labels": progress["candidate_cases"] - len(original),
            "any_review_record_cases": json.loads(replay["summary.json"])[
                "original_packet_reviewed_cases"
            ],
        },
        "supplemental_independent_gold_cases": len(added),
        "supplemental_candidate_cases": json.loads(replay["summary.json"])[
            "supplemental_candidate_cases"
        ],
        "consumed_local_files": len(dataset["documents"]),
        "consumed_annual_filing_files": json.loads(replay["summary.json"])[
            "consumed_annual_filing_files"
        ],
        "consumed_local_report_families": len({d["family"] for d in dataset["documents"]}),
        "rules_meeting_label_quota": readiness["rules_meeting_label_quota"],
        "positive_quota_gap": readiness["positive_quota_gap"],
        "negative_quota_gap": readiness["negative_quota_gap"],
        "runtime_disclosures_admitted": 0,
        "thresholds_calibrated": False,
        "final_evaluation_gold_frozen": False,
        "model_send_attempts": 0,
    }
    return {
        name: json_bytes(value)
        for name, value in {
            "review.json": receipt,
            "development-gold.json": added,
            "combined-development-gold.json": combined,
            "threshold-readiness.json": readiness,
            "summary.json": summary,
        }.items()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if (OUT / "manifest.json").exists():
        frozen_files(OUT)
    with patch.object(socket.socket, "connect", side_effect=AssertionError("独立复核回读禁止 TCP")):
        payloads = build_payloads()
    for name, raw in payloads.items():
        if args.verify_only:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("独立复核原答复、标签或进度发生变化")
        else:
            write_new(OUT / name, raw)
    print(payloads["summary.json"].decode(), end="")
