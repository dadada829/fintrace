"""离线核验单次真实年报问答和压缩空间；不启动应用、不发送模型请求。"""

from __future__ import annotations

import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.diligence.context_audit import ContextSection, compress_context

EVIDENCE = ROOT / "docs/review/2026-10-29-context-real-question-evidence"


def read(name):
    return json.loads((EVIDENCE / name).read_text(encoding="utf-8"))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def main() -> None:
    plan = read("plan.json")
    source = plan["source"]
    check(
        hashlib.sha256((ROOT / source["source_path"]).read_bytes()).hexdigest()
        == source["source_sha256"],
        "年报摘要变化",
    )
    upload = read("upload.json")
    ingest = read("ingest.json")
    answer = read("answer.json")
    check(upload["status"] == 202 and ingest["status"] == "succeeded", "上传未成功")
    check(answer["status"] == 200, "问答未成功")
    check(ingest["file_hash"] == source["source_sha256"], "上传原件身份不一致")
    doc_id = ingest["doc_id"]
    data = answer["body"]["data"]
    citations = data["citations"]
    check(bool(citations), "没有返回引用")
    for citation in citations:
        check(citation["doc_id"] == doc_id, "引用越过授权文档")
        check(citation["document_hash"] == source["source_sha256"], "引用摘要不一致")
    requests = read("model-requests.json")
    receipts = read("model-receipts.json")
    check(len(requests) == len(receipts) == 3, "发送尝试数不等于三次")
    check(all(r["state"] == "provider_succeeded" for r in receipts), "供应商未全部成功")
    metrics = []
    for request in requests:
        role, body = request["role"], request["body"]
        sections = []
        if role == "llm":
            sections.append(ContextSection("system", "system", body["messages"][0]["content"]))
            user = json.loads(body["messages"][1]["content"])
            sections.append(ContextSection("question", "task", user["question"]))
            for index, item in enumerate(user["evidence"]):
                sections.append(
                    ContextSection(str(index), "sources", item["quote"], source_refs=(item["id"],))
                )
        elif role == "rerank":
            sections.append(ContextSection("query", "task", body["query"]))
            sections.extend(
                ContextSection(str(i), "sources", content)
                for i, content in enumerate(body["documents"])
            )
        else:
            # 查询向量只含问题，没有历史对话或阶段摘要。
            sections.append(
                ContextSection("input", "task", json.dumps(body["input"], ensure_ascii=False))
            )
        result = compress_context(sections, run_id=UUID(int=0), step_id=None)
        check(result.sections == tuple(sections), "保护内容被改写")
        metrics.append(
            {
                "role": role,
                "serialized_request_json_bytes": len(json.dumps(body, ensure_ascii=False).encode()),
                "section_count": len(sections),
                "source_sections": sum(s.kind == "sources" for s in sections),
                "reduction_ratio": result.audit.reduction_ratio,
                "input_sha256": result.audit.input_sha256,
                "output_sha256": result.audit.output_sha256,
            }
        )
    reserved = sum(Decimal(r["reserved"]) for r in receipts)
    known = sum(Decimal(r["actual"]) for r in receipts if r["actual"] is not None)
    result = {
        "source_sha256": source["source_sha256"],
        "question": plan["question"],
        "new_questions": 1,
        "citation_fragments_checked": len(citations),
        "provider_successes": len(receipts),
        "provider_attempts": len(requests),
        "reservation_cny": str(reserved),
        "known_usage_cost_cny": str(known),
        "unknown_usage_calls": sum(r["actual"] is None for r in receipts),
        "sufficiency": data["sufficiency"],
        "health": data["health"],
        "contexts": metrics,
        "new_model_calls_during_verification": 0,
    }
    (EVIDENCE / "verification.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
