"""只读准备一次真实全链试验的请求及费用草案，不生成可运行能力、不发送模型请求。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
import time
from decimal import Decimal
from pathlib import Path
from typing import Any

from dotenv import dotenv_values
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import RetrieveRequest
from app.rag.query_analysis import retrieval_query
from app.rag.rrf import TOP_N
from app.rag.structured import run_structured
from app.runs.isolation import EnvironmentBinding, verify_environment
from app.runs.usage import receipt_json
from scripts.p4_oq9_p3_protection import write_new

QUERY = "Explain Apple's dependence on outsourced manufacturing and risks to its supply chain."


async def proposal(copy_dir: Path, audit_file: Path, out: Path) -> dict[str, Any]:
    copied = json.loads((copy_dir / "copy.json").read_bytes())
    draft = json.loads((copy_dir / "retrieval-manifest.draft.json").read_bytes())
    binding = EnvironmentBinding.model_validate_json(
        (copy_dir / "reader-binding.json").read_bytes()
    )
    private = (ROOT / copied["credentials_file"]).resolve(strict=True)
    if not private.is_relative_to((ROOT / "backend/var/p4-reader").resolve()):
        raise ValueError("reader_credentials_outside_private_directory")
    dsn = dotenv_values(private).get("FINTRACE_RUNS_RETRIEVAL_DATABASE_URL")
    if not dsn:
        raise ValueError("reader_credentials_missing")
    audit_bytes = await asyncio.to_thread(audit_file.read_bytes)
    audit = json.loads(audit_bytes)
    body = RetrieveRequest.model_validate(
        {
            "query": QUERY,
            "allowed_doc_ids": draft["allowed_doc_ids"],
            "manifest": {"parser_version": draft["parser_version"]},
        }
    )
    engine = create_async_engine(
        dsn,
        connect_args={
            "server_settings": {
                "search_path": ",".join(binding.search_path),
                "default_transaction_read_only": "on",
            }
        },
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    try:
        before = await verify_environment(factory, binding)
        parsed = _parse(body)
        async with factory() as session:
            structured = await run_structured(
                session, parsed, deadline_monotonic=time.monotonic() + 30
            )
            inventory = (
                (
                    await session.execute(
                        text(
                            "SELECT chunk_id::text,octet_length(text) AS utf8_bytes,"
                            "encode(sha256(convert_to(text,'UTF8')),'hex') AS text_sha256 "
                            "FROM chunks WHERE doc_id=:doc ORDER BY chunk_id"
                        ),
                        {"doc": copied["doc_id"]},
                    )
                )
                .mappings()
                .all()
            )
        if structured.channel.value != "text_retrieval":
            raise ValueError("trial_query_does_not_require_probability_retrieval")
        after = await verify_environment(factory, binding)
        if before != after:
            raise ValueError("reader_changed_during_proposal")
    finally:
        await engine.dispose()
    prices = audit["prices"]
    # 仅演算旧假设的后果；contextLen 仍不构成托管服务的总计费保证。
    hypothetical_cost = (
        Decimal(TOP_N)
        * Decimal(32768)
        * Decimal(prices["Qwen/Qwen3-Reranker-8B"]["input_price"])
        / Decimal(1_000_000)
    )
    result = {
        "schema_version": "p4-full-chain-trial-draft-v1",
        "status": "blocked_not_executable",
        "is_runtime_manifest": False,
        "approval": "not_requested",
        "input": body.model_dump(mode="json"),
        "input_sha256": hashlib.sha256(
            receipt_json(body.model_dump(mode="json")).encode()
        ).hexdigest(),
        "observed_zero_model_route": structured.channel.value,
        "source": {
            "database": binding.database,
            "document": "aapl-2025",
            "split": "public_train",
            "copy_manifest_sha256": hashlib.sha256(
                (copy_dir / "copy.json").read_bytes()
            ).hexdigest(),
            "reader_binding_sha256": hashlib.sha256(
                (copy_dir / "reader-binding.json").read_bytes()
            ).hexdigest(),
            "chunk_inventory": [dict(row) for row in inventory],
            "max_chunk_utf8_bytes": max(row["utf8_bytes"] for row in inventory),
        },
        "pricing_audit_sha256": hashlib.sha256(audit_bytes).hexdigest(),
        "prices": prices,
        "physical_sends": [
            {
                "kind": "embedding",
                "endpoint": "https://api.siliconflow.cn/v1/embeddings",
                "model": "BAAI/bge-m3",
                "batches": 1,
                "max_attempts": 1,
                "input": [retrieval_query(parsed)],
                "max_inputs": 1,
                "verified_total_billable_tokens_per_input": None,
            },
            {
                "kind": "rerank",
                "endpoint": "https://api.siliconflow.cn/v1/rerank",
                "model": "Qwen/Qwen3-Reranker-8B",
                "batches": 1,
                "max_attempts": 1,
                "query": retrieval_query(parsed),
                "max_inputs": TOP_N,
                "top_n": 10,
                "documents": "仅从绑定副本产生 RRF Top-100；实际候选 ID 与请求摘要在发送前冻结",
                "verified_total_billable_tokens_per_input": None,
            },
        ],
        "max_physical_http_attempts": 2,
        "max_retries": 0,
        "provider_receipt_lookup_calls": 0,
        "fallback_additional_sends": 0,
        "replay_new_sends": 0,
        "run_count": 1,
        "concurrency": 1,
        "request_timeout_s": 120,
        "desired_spend_ceiling_cny": "1.00",
        "enforceable_spend_ceiling_cny": None,
        "verified_worst_case_cost_cny": None,
        "conditional_rerank_cost_cny": str(hypothetical_cost),
        "conditional_assumptions_verified": False,
        "conditional_assumptions": (
            "100 对 × 每对总计费 32768 token，仅输入收费且无其他费用；均未证实"
        ),
        "runtime_capabilities_generated": False,
        "model_api_calls": 0,
        "stop_on": [
            "missing_or_invalid_usage",
            "unknown",
            "any_http_error",
            "bound_exceeded",
            "reader_binding_changed",
            "unexpected_model_or_endpoint",
            "more_than_two_physical_sends",
            "any_degraded_channel_or_rerank",
            "embedding_or_rerank_not_executed",
        ],
        "execution_blockers": [
            "官方托管同步总计费硬上界（含 query/instruction/模板/output）",
            "官方失败、超时计费范围与对账语义",
            "与具体试验一致、可在发送前执行的限额及已确认的计价范围",
            "前述证据齐备后取得用户对具体可执行费用方案的明确批准",
        ],
        "limits_of_plan": (
            "本地只证明候选条数有限；计费 token 上界仍未证明。单独批准金额不能解除能力阻断。"
        ),
    }
    write_new(out, result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--copy", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = asyncio.run(proposal(args.copy, args.audit, args.out))
    print(
        json.dumps(
            {
                key: result[key]
                for key in (
                    "status",
                    "observed_zero_model_route",
                    "max_physical_http_attempts",
                    "conditional_rerank_cost_cny",
                    "verified_worst_case_cost_cny",
                    "model_api_calls",
                )
            },
            ensure_ascii=False,
            indent=2,
        )
    )
