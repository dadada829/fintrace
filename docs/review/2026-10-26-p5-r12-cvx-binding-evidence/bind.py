"""将已取得的 C4 原意见绑定真实来源；不登记服务端白名单、不增加 Gold。"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
TIMING = ROOT / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence"
REVIEW = ROOT / "docs/review/2026-10-25-p5-r06-r12-review-evidence"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
from app.diligence.contracts import NarrativeSource
from app.diligence.inputs import Disclosure, PolicyChangeContext, ReviewReceipt
from app.runs.canonical import canonical_args_sha256


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"已冻结结果变化：{path.name}")
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def validate_readbacks(owner, engineering, event):
    prefix = "S-1-5-21-209110835-2573414607-402027490-"
    if (
        owner["actor"]["sid"] != prefix + "1003"
        or engineering["actor"]["sid"] != prefix + "1011"
    ):
        raise ValueError("缺少两个独立 Windows 身份的实际复查")
    if {k: v for k, v in owner.items() if k != "actor"} != {
        k: v for k, v in engineering.items() if k != "actor"
    }:
        raise ValueError("两个身份的来源回查不一致")
    if owner["probe_sha256"] != sha((BASE / "read_source.py").read_bytes()):
        raise ValueError("回查脚本版本变化")
    if owner["event_proposal_sha256"] != sha(
        (TIMING / "event-proposal.json").read_bytes()
    ):
        raise ValueError("时间原文证据版本变化")
    if (
        not owner["read_only_transaction"]
        or not owner["environment_verified_before_and_after"]
    ):
        raise ValueError("没有完整只读环境校验")
    if owner["file_sha256"] != event["source_sha256"]:
        raise ValueError("冻结原件摘要不符")
    expected = [event["source_block"], *event["supporting_blocks"]]
    records = owner["source_records"]
    if len(records) != len(expected):
        raise ValueError("真实来源段落数量不符")
    for record, block in zip(records, expected, strict=True):
        if (record["order_index"], record["raw_text"], record["source_anchor"]) != (
            block["order_index"],
            block["text"],
            block["source_anchor"],
        ) or record["raw_sha256"] != sha(block["text"].encode()):
            raise ValueError("实际来源不是完整原文")
        if (
            record["doc_id"] != owner["doc_id"]
            or not (
                record["chunk_min_block_order"]
                <= record["order_index"]
                <= record["chunk_max_block_order"]
            )
            or record["chunk_id"] not in record["covering_chunk_ids"]
        ):
            raise ValueError("真实块或覆盖切片不属于同一文档")
    return records


def bind():
    event = load(TIMING / "event-proposal.json")
    scope = load(TIMING / "prior-question-scope.json")
    response = load(REVIEW / "review-response.json")
    candidate = next(
        c for c in load(REVIEW / "candidates.json") if c["case_id"] == event["case_id"]
    )
    if (
        scope["case_id"] != event["case_id"]
        or scope["source_sha256"] != event["source_sha256"]
        or candidate["source_block"] != event["source_block"]
        or response["question_reference"] != scope["question_reference"]
        or event["case_id"] not in response["case_ids_in_question"]
        or not response["user_source_checked"]
        or response["review_actor"] != "user"
        or response["response_exact"] != scope["response_exact"]
        or scope["response_exact"] != "已核对原文 值得提醒"
        or "重大会计政策变更单独提醒" not in scope["relevant_original_question_exact"]
    ):
        raise ValueError("原问题、原意见和原文未覆盖本案；不代作新判断")
    records = validate_readbacks(
        load(BASE / "owner-readback.json"),
        load(BASE / "engineering-readback.json"),
        event,
    )
    primary = records[0]
    source = NarrativeSource(
        doc_id=primary["doc_id"],
        file_sha256=event["source_sha256"],
        chunk_id=primary["chunk_id"],
        block_ids=(primary["block_id"],),
        start=0,
        end=len(primary["raw_text"]),
        raw_text=primary["raw_text"],
        raw_sha256=primary["raw_sha256"],
        source_anchor=primary["source_anchor"],
        page=None,
    )
    context = PolicyChangeContext.model_validate(load(TIMING / "typed-context.json"))
    data = {
        "entity_id": load(BASE / "owner-readback.json")["entity_id"],
        "period": event["reporting_period"],
        "rule_code": "R12",
        "source": source.model_dump(mode="json"),
        "classification": "policy_changed",
        "material": True,
        "change_context": context.model_dump(mode="json"),
    }
    receipt = ReviewReceipt(
        source_sha256=source.raw_sha256,
        proposition_sha256=canonical_args_sha256(data),
        actor="user",
        version="p5-r12-c4-source-review-20261025-bound-v1",
        mode="human_verified",
        reason=(
            "原问题已明确询问作为重大会计政策变更单独提醒；共同答复：已核对原文 值得提醒。"
            "仅将原意见绑定同一C4原块及真实身份；新增披露日期和适用年度由"
            "codex-source-timing-verification技术补证，不声称用户重新核对或新增意见。"
            "原引用request_user_input_async:call_d9e101fa44984fe08c4061f7484b538a；"
            "不表示财务影响金额重大。"
        ),
    )
    disclosure = Disclosure(**data, receipt=receipt)
    return disclosure


if __name__ == "__main__":
    disclosure = bind()
    save(BASE / "disclosure.json", disclosure.model_dump(mode="json"))
    evidence_paths = [
        BASE / "owner-readback.json",
        BASE / "engineering-readback.json",
        BASE / "read_source.py",
        TIMING / "event-proposal.json",
        TIMING / "typed-context.json",
        TIMING / "prior-question-scope.json",
        REVIEW / "review-response.json",
        REVIEW / "candidates.json",
    ]
    save(
        BASE / "receipt-provenance.json",
        {
            "case_id": load(TIMING / "event-proposal.json")["case_id"],
            "disclosure_sha256": disclosure.sha256,
            "receipt_sha256": disclosure.receipt.sha256,
            "source_sha256": disclosure.source.raw_sha256,
            "proposition_sha256": disclosure.proposition_sha256,
            "human_judgment_origin": load(TIMING / "prior-question-scope.json"),
            "technical_annotation_actor": disclosure.change_context.annotation_actor,
            "new_metadata_human_verified": False,
            "material_means": "同一C4作为重大会计政策变更单独提醒的既有意见；非货币损益重大结论",
            "service_qualification_registered": False,
            "runtime_admitted": False,
            "new_independent_judgments": 0,
            "new_gold": 0,
            "database_writes": 0,
            "model_send_attempts": 0,
            "evidence_sha256": {
                str(p.relative_to(ROOT)).replace("\\", "/"): sha(p.read_bytes())
                for p in evidence_paths
            },
        },
    )
    print("真实来源 Disclosure 与原意见回执已绑定；未登记服务端白名单，未运行报告")
