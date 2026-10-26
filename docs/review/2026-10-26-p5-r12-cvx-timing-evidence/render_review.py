"""准备可绑定的运行命题；保留原问题范围，不重复索取既有判断。"""

# ruff: noqa: E501 -- 完整来源说明与 Markdown 段落保持展示字节。

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import BASE, encoded, sha, write_new


def main():
    event = json.loads((BASE / "event-proposal.json").read_bytes())
    metadata = json.loads((BASE / "filing-metadata.json").read_bytes())
    lines = [
        "# Chevron R12 时间资格与待绑定命题",
        "",
        "原提问已明确涉及“是否值得作为重大会计政策变更单独提醒”，本人共同答复为“已核对原文 值得提醒”。保留该问题范围与原话，不重复索取判断，也不新增独立案例。新增日期和字节版本对照由助手技术核验，不声称本人另外复核过这些新字段。",
        "",
        f"[SEC 申报索引](https://www.sec.gov/Archives/edgar/data/93410/000009341026000078/0000093410-26-000078-index.html)与 submissions 同时证明：申报 0000093410-26-000078，报告期末 2025-12-31，本份年报披露日 **{metadata['source_disclosed_on']}**。",
        "",
        "拟登记命题：Chevron 已采用 ASU 2023-09，FY2025 采用新披露要求并选择前瞻列报；类型为“已发生的会计政策／披露变更”（policy_changed），适用报告期间为 2025-01-01～2025-12-31，影响性质为已实施而非未来预测。",
        "",
        "既有重大提醒问题的答复不表示财务金额受到重大影响；发行人明确称采用对合并财务状况和经营结果无影响。没有将零量化影响扩张为“所有披露均无影响”。旧准备记录里的未签收状态保留，后继须结合真实段落来源身份、当前命题和实际意见登记回执，不能直接改写旧记录。",
        "",
        "精确的实际采用日、事件首次公开日仍为空。生效／适用的完整报告年度不冒充具体采用日，2026-02-24 也不冒充事件首次公开日。",
        "",
        "## 完整原文",
        "",
        event["source_block"]["text"],
        "",
    ]
    for block in event["supporting_blocks"]:
        lines.extend([block["text"], ""])
    lines.extend(
        [
            "## 后继技术绑定",
            "",
            "本阶段只补齐源年报披露日和适用年度的可核验证据。仍需在真实来源库核对 Doc／Block／Chunk 身份、完整原文及当前命题，再按既有实际意见登记适用回执；本卡不伪造来源 UUID，不签发 ReviewReceipt，不改业务配置或旧报告。",
            "",
        ]
    )
    write_new(BASE / "review.md", "\n".join(lines).encode())
    write_new(
        BASE / "review-template.json",
        encoded(
            {
                "case_id": event["case_id"],
                "event_key": event["event_key"],
                "event_proposal_sha256": sha((BASE / "event-proposal.json").read_bytes()),
                "proposed_classification": "policy_changed",
                "actual_user_classification": None,
                "material": None,
                "review_actor": None,
                "reason_verbatim": None,
                "receipt_issued": False,
                "existing_answer_to_major_notice_question": "已核对原文 值得提醒",
                "new_user_judgment_requested": False,
            }
        ),
    )
    write_new(
        BASE / "prior-question-scope.json",
        encoded(
            {
                "question_reference": "request_user_input_async:call_d9e101fa44984fe08c4061f7484b538a",
                "relevant_original_question_exact": "C4 Chevron FY2025（R12）：已采用 ASU 2023-09 并扩展所得税披露；发行人称采用对合并财务状况及经营结果无影响。是否值得作为重大会计政策变更单独提醒？",
                "response_exact": "已核对原文 值得提醒",
                "case_id": event["case_id"],
                "source_sha256": event["source_sha256"],
                "new_independent_judgment": False,
                "new_gold": 0,
                "new_metadata_annotation_actor": "codex-source-timing-verification",
                "new_metadata_human_verified": False,
                "receipt_issued": False,
            }
        ),
    )


if __name__ == "__main__":
    main()
