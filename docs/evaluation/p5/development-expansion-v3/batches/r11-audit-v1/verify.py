"""只读回查新 E 批意见、上下文及切片绑定；不批准标签，不访问模型。"""

# ruff: noqa: E402

import hashlib
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT / "backend"))

from app.diligence.contracts import NarrativeSource

BASE = Path(__file__).parent
PACKET = BASE.parents[1]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify():
    manifest = json.loads((BASE / "manifest.json").read_bytes())
    for name, digest in manifest["files"].items():
        if sha((BASE / name).read_bytes()) != digest:
            raise ValueError("E 批展示或源文变化")
    original = {
        c["case_id"]: c
        for c in map(json.loads, (PACKET / "candidates.jsonl").read_bytes().splitlines())
    }
    cases = json.loads((BASE / "cases.json").read_bytes())
    for case in cases:
        candidate = original[case["case_id"]]
        reference = candidate["narrative_candidates"][0]
        if (
            case["source_sha256"] != candidate["source_sha256"]
            or case["opinion_block_id"] != reference["block_id"]
            or sha(case["opinion_text"].encode()) != reference["block_sha256"]
        ):
            raise ValueError("财报意见未绑定冻结候选原文")
        blocks = case["context_blocks"]
        if any(sha(b["text"].encode()) != b["text_sha256"] for b in blocks):
            raise ValueError("报告上下文原文变化")
        if [b["order_index"] for b in blocks] != list(
            range(case["context_start_order"], case["context_end_exclusive"])
        ):
            raise ValueError("上下文块不连续")
        raw = (json.dumps(blocks, ensure_ascii=False, indent=2) + "\n").encode()
        if sha(raw) != case["context_sha256"] or not any("/s/" in b["text"] for b in blocks):
            raise ValueError("报告上下文摘要或签署范围不符")
        source = NarrativeSource.model_validate(case["narrative_source"])
        chunk = case["quote_chunk"]
        if (
            case["opinion_text"][source.start : source.end] != source.raw_text
            or str(source.chunk_id) != chunk["chunk_id"]
            or sha(chunk["text"].encode()) != chunk["text_sha256"]
            or source.raw_text not in chunk["text"]
        ):
            raise ValueError("原文片段与真实切片不一致")
        if case["is_gold"] or case["reviewed_label"] is not None:
            raise ValueError("本批准备快照不得声称独立复核完成")
    return {
        "verified_audit_sources": len(cases),
        "verified_contexts": len(cases),
        "verified_quote_chunks": len(cases),
        "reviewed_cases_in_preparation": 0,
        "model_send_attempts": 0,
    }


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线核验禁止 TCP")):
        result = verify()
    sys.stdout.write(json.dumps(result) + "\n")
