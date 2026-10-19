"""保存 ADR-0058 用户决策及 O 批后继，不改写决策前快照或制造独立复核。"""

from __future__ import annotations

import argparse
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts import p5_prepare_policy_negatives as negatives
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_assisted_direction_review import frozen_files, sha

OUT = ROOT / "docs/review/2026-10-18-p5-development-expansion/r12-timing-policy-v1"
ANSWER = "当期及已宣布未来重大变更均提示，明确区分生效年度和预测金额（推荐）"
EVENT = "entity:789019:R12:2022-07-01:2023-06-30"


def build_payloads():
    parent_sha = frozen_files(negatives.OUT)
    cases = json.loads((negatives.OUT / "cases.json").read_bytes())
    if [c["display_id"] for c in cases] != [f"O{i}" for i in range(1, 7)]:
        raise ValueError("政策后继仅接受已登记六项材料")
    caveats = json.loads((negatives.OUT / "caveats.json").read_bytes())
    future = caveats["future_material_change_scope"]
    if future["related_event_dependency_key"] != EVENT or future["policy_decision"] != "pending":
        raise ValueError("必须链接真实决策前快照及原事件")
    actual = json.loads((negatives.events.OUT / "cases.json").read_bytes())[0]
    actual_dependencies = json.loads(
        (negatives.events.OUT / "event-dependencies.json").read_bytes()
    )[0]
    decision = {
        "schema_version": "p5-policy-timing-user-decision-v1",
        "date_local": "2026-10-19",
        "actor": "user",
        "source": "send_user_message_question_reply",
        "question_call_id": "call_3bac4f19aca94c0ea20c954c5af7b032",
        "question_item": 0,
        "answer_verbatim": ANSWER,
        "adopted_policy": "current_and_announced_future",
        "adr": "docs/adr/0058-p5-policy-change-timing.md",
        "scope": "R12 业务口径选择；不是对 O5 或其他个案原文、重大性及标签的独立复核",
        "independent_case_review": False,
        "individual_gold_labels_added": 0,
        "predecision_manifest_sha256": parent_sha,
    }
    successor = []
    for c in cases:
        is_future = c["display_id"] == "O5"
        successor.append(
            {
                "display_id": c["display_id"],
                "case_id": c["case_id"],
                "source_id": c["source_id"],
                "source_sha256": c["source_sha256"],
                "previous_disposition": c["disposition"],
                "current_disposition": "future_positive_proposal"
                if is_future
                else c["disposition"],
                "proposed_rule_label": True if is_future else c["proposed_rule_label"],
                "proposal_actor": "codex",
                "independent_review_actor": None,
                "rule_gold_label": None,
                "is_gold": False,
                "runtime_input_admitted": False,
                "reason": (
                    "用户已采纳包含已宣布未来重大变更的口径；原文披露 FY2023 生效，37 亿美元为预测。"  # noqa: E501
                    "保留正例候选，与 N1 共用事件依赖，未取得独立逐案复核或运行资格。"
                    if is_future
                    else c["reason"].replace("；未来重大披露如何归入 R12 尚待明确", "")
                ),
                "event_dependency_key": EVENT if is_future else c["event_dependency_key"],
            }
        )
    dependency = {
        "event_dependency_key": EVENT,
        "announcement_view": {
            "display_id": "O5",
            "case_id": cases[4]["case_id"],
            "source_sha256": cases[4]["source_sha256"],
            "reporting_period": cases[4]["period"],
            "measurement": "forecast",
        },
        "realized_view": {
            "display_id": "N1",
            "case_id": actual["case_id"],
            "source_sha256": actual["source_sha256"],
            "reporting_period": actual["period"],
            "measurement": "realized",
        },
        "linked_original_case_ids": actual_dependencies["linked_original_case_ids"],
        "additional_independent_event_count": 0,
    }
    summary = json.loads((negatives.OUT / "summary.json").read_bytes())
    summary.update(
        business_time_scope_decision="current_and_announced_future",
        negative_proposals=sum(c["current_disposition"] == "negative_proposal" for c in successor),
        withheld=sum(c["current_disposition"] == "withheld" for c in successor),
        future_positive_proposals=sum(
            c["current_disposition"] == "future_positive_proposal" for c in successor
        ),
        future_source_views_added=1,
        additional_independent_events=0,
        supplemental_candidate_count_basis="九个补充事件/期间候选；O5 是既有 N1 的预测来源视图，不另加独立事件",  # noqa: E501
        predecision_manifest_sha256=parent_sha,
        decision_sha256=sha(json_bytes(decision)),
        engineering_timing_contract_implemented=True,
        current_business_runtime_inputs_migrated=0,
    )
    return {
        name: json_bytes(value)
        for name, value in {
            "decision.json": decision,
            "dispositions.json": successor,
            "event-dependencies.json": [dependency],
            "summary.json": summary,
            "threshold-readiness.json": negatives.events.label_readiness(),
        }.items()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if (OUT / "manifest.json").exists():
        frozen_files(OUT)
    with patch.object(socket.socket, "connect", side_effect=AssertionError("政策后继禁止 TCP")):
        payloads = build_payloads()
    for name, raw in payloads.items():
        if args.verify_only:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("用户政策、候选状态或独立标签计数变化")
        else:
            write_new(OUT / name, raw)
    print(payloads["summary.json"].decode(), end="")
