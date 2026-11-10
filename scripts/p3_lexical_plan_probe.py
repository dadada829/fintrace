"""工程身份在公开只读快照对照原 ORM 与局部 custom plan；不替代三轮性能。"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path
from typing import Any
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import RetrieveRequest
from app.observability.redaction import redact_text
from app.rag.lexical import (
    build_candidate_tsquery,
    default_limit_for,
)
from app.rag.query_analysis import retrieval_query
from app.rag.vector import EvidenceSpace
from scripts.p3_corpus_guard import ValidatedCorpus, corpus_guard
from scripts.p3_gold_contract import canonical_sha256, load_gold
from scripts.p3_public_rank_experiment import percentile
from scripts.p3_split_gold import write_new
from scripts.p3_ts_rank import build_lexical_stmt
from scripts.p3_ts_rank import retrieve_ts_rank as retrieve_lexical_channel

_COUNTERS = text(
    "SELECT name,generic_plans,custom_plans FROM pg_prepared_statements "
    "WHERE statement LIKE 'SELECT chunks.chunk_id, chunks.text, ts_rank(%' ORDER BY name"
)


def engineering_identity() -> str:
    """从系统令牌查询身份；环境变量里的用户名不能充当隔离证明。"""
    if os.name != "nt":
        raise PermissionError("requires_registered_windows_engineering_identity")
    identity = subprocess.run(
        ["C:/Windows/System32/whoami.exe"], capture_output=True, text=True, check=True, timeout=10
    ).stdout.strip()
    if identity.casefold().split("\\")[-1] != "fintrace-engineering":
        raise PermissionError("requires_fintrace_engineering_identity")
    return identity


def load_queries(directory: Path, binding: Path) -> list[dict[str, Any]]:
    """历史实际请求提供输入约束，公开 Gold 只校验题号和 split。"""
    gold, _ = load_gold(binding / "gold.json", binding / "gold.access.json", operator="engineer")
    dev = {c.gold_id for c in gold.cases if c.split == "dev"}
    rows = [json.loads(p.read_bytes()) for p in sorted(directory.glob("*.json"))]
    if len(rows) != len(dev) or {r["gold_id"] for r in rows} != dev:
        raise ValueError("requires_exact_public_dev_request_set")
    queries = []
    for row in rows:
        body = row["bundle"]
        keys = (
            "allowed_doc_ids",
            "entity_id",
            "metric_code",
            "scope",
            "period_start",
            "period_end",
            "period_type",
            "currency",
        )
        request = RetrieveRequest(
            query=body["query"], **{k: body["constraints"].get(k) for k in keys}
        )
        for space in EvidenceSpace:
            if "lexical_wall_" + space.value not in row["durations_ms"]:
                continue  # 纯 Structured 未执行词法，不加入检索分母。
            queries.append(
                {
                    "gold_id": row["gold_id"],
                    "space": space.value,
                    "query": retrieval_query(_parse(request)),
                    "docs": sorted(str(d) for d in request.allowed_doc_ids),
                    "historical_ms": row["durations_ms"]["lexical_wall_" + space.value],
                }
            )
    if not queries:
        raise ValueError("public_dev_lexical_requests_missing")
    return queries


async def query_rows(session: AsyncSession, item: dict[str, Any], arm: str) -> list[tuple]:
    space = EvidenceSpace(item["space"])
    docs = frozenset(UUID(d) for d in item["docs"])
    if arm == "scoped_custom":
        result = await retrieve_lexical_channel(
            session, item["query"], allowed_doc_ids=docs, space=space
        )
        return [(c.chunk_id, c.text, c.score) for c in result.candidates]
    _, _, tsq = build_candidate_tsquery(item["query"])
    if tsq is None:
        return []
    stmt = build_lexical_stmt(
        allowed_doc_ids=docs, space=space, limit=default_limit_for(space), tsq=tsq
    )
    return [tuple(r) for r in (await session.execute(stmt, {"query": item["query"]})).all()]


async def counters(session: AsyncSession) -> list[dict[str, Any]]:
    return [dict(r) for r in (await session.execute(_COUNTERS)).mappings()]


def generic_count(rows: list[dict[str, Any]]) -> int:
    return sum(r["generic_plans"] for r in rows)


async def probe(ctx: ValidatedCorpus, args: Any, queries: list[dict[str, Any]]) -> dict[str, Any]:
    samples: list[dict[str, Any]] = []
    reference: dict[str, list[tuple]] = {}
    repeated = []
    for space in EvidenceSpace:
        # 固定历史最慢题 + 其余题号顺序，不能按本轮结果选取有利样本。
        pool = [q for q in queries if q["space"] == space.value]
        worst = max(pool, key=lambda q: q["historical_ms"])
        repeated.extend([worst, *[q for q in pool if q is not worst]][: args.cases_per_space])
    schedules = [
        ("repeated", [q for q in repeated for _ in range(args.repetitions)]),
        ("mixed_pool_reuse", queries),
    ]
    for phase, schedule in schedules:
        arms = ["auto", "scoped_custom"] if phase == "repeated" else ["scoped_custom", "auto"]
        for arm in arms:
            engine = ctx.async_engine()
            sessions = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
            try:
                for index, item in enumerate(schedule):
                    key = item["gold_id"] + "/" + item["space"]
                    async with sessions() as session:
                        await session.execute(text("SET LOCAL plan_cache_mode = auto"))
                        before = await counters(session)
                        sample = {"phase": phase, "arm": arm, "index": index, **item}
                        start = time.perf_counter()
                        try:
                            async with asyncio.timeout(args.timeout):
                                rows = await query_rows(session, item, arm)
                            sample["elapsed_ms"] = (time.perf_counter() - start) * 1000
                            after = await counters(session)
                            if not after:
                                raise ValueError("lexical_prepared_plan_telemetry_missing")
                            mode = (
                                await session.execute(text("SHOW plan_cache_mode"))
                            ).scalar_one()
                            if mode != "auto":
                                raise ValueError("lexical_plan_setting_not_restored")
                            if arm == "scoped_custom" and generic_count(after) != generic_count(
                                before
                            ):
                                raise ValueError("lexical_custom_plan_not_enforced")
                            if arm == "scoped_custom" and sum(
                                r["custom_plans"] for r in after
                            ) <= sum(r["custom_plans"] for r in before):
                                raise ValueError("lexical_custom_plan_counter_did_not_advance")
                            if key in reference and reference[key] != rows:
                                raise ValueError("lexical_candidates_text_scores_or_order_changed")
                            if rows:
                                actual = (
                                    await session.execute(
                                        text(
                                            "SELECT chunk_id,doc_id,chunk_type FROM chunks "
                                            "WHERE chunk_id=ANY(:ids)"
                                        ),
                                        {"ids": [r[0] for r in rows]},
                                    )
                                ).all()
                                if len(actual) != len(rows) or any(
                                    str(r.doc_id) not in item["docs"]
                                    or r.chunk_type not in EvidenceSpace(item["space"]).chunk_types
                                    for r in actual
                                ):
                                    raise ValueError("lexical_candidate_scope_changed")
                            reference.setdefault(key, rows)
                            sample.update(
                                {
                                    "status": "ok",
                                    "returned": len(rows),
                                    "ordered_rows_sha256": canonical_sha256(
                                        [[str(r[0]), r[1], r[2]] for r in rows]
                                    ),
                                    "prepared_plans_before": before,
                                    "prepared_plans_after": after,
                                    "restored_plan_cache_mode": mode,
                                }
                            )
                        except Exception as exc:  # noqa: BLE001 — 失败保留在分母及逐项证据
                            sample.update(
                                {
                                    "status": "failed",
                                    "error": redact_text(str(exc)),
                                    "elapsed_ms": sample.get(
                                        "elapsed_ms", (time.perf_counter() - start) * 1000
                                    ),
                                }
                            )
                        samples.append(sample)
                        write_new(args.output / "samples" / f"{len(samples):04d}.json", sample)
                        print(
                            json.dumps(
                                {
                                    k: sample[k]
                                    for k in (
                                        "phase",
                                        "arm",
                                        "index",
                                        "gold_id",
                                        "space",
                                        "status",
                                        "elapsed_ms",
                                    )
                                }
                            ),
                            flush=True,
                        )
            finally:
                await engine.dispose()
    summary = []
    for phase, _ in schedules:
        for arm in ("auto", "scoped_custom"):
            for space in EvidenceSpace:
                measured = [
                    r
                    for r in samples
                    if (r["phase"], r["arm"], r["space"]) == (phase, arm, space.value)
                ]
                values = [r["elapsed_ms"] for r in measured]
                summary.append(
                    {
                        "phase": phase,
                        "arm": arm,
                        "space": space.value,
                        "requests": len(measured),
                        "failed": sum(r["status"] != "ok" for r in measured),
                        "p50_ms": percentile(values, 0.5),
                        "p95_ms": percentile(values, 0.95),
                    }
                )
    return {
        "schema_version": "p3-lexical-plan-probe-v1",
        "summary": summary,
        "samples": len(samples),
        "failed": sum(r["status"] != "ok" for r in samples),
        "compared_queries": len(reference),
        "queries_sha256": canonical_sha256(queries),
        "connection_start": "new_pool_per_phase_and_arm; shared_database_buffers_not_flushed",
        "timing_includes_custom_plan_setup_and_restore": True,
        "formal_performance_replacement": False,
        "private_holdout_read": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--historical-queries", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repetitions", type=int, default=8)
    parser.add_argument("--cases-per-space", type=int, default=6)
    parser.add_argument("--timeout", type=float, default=60)
    args = parser.parse_args()
    if args.repetitions < 8 or args.cases_per_space < 2 or args.timeout <= 0:
        parser.error("至少 8 次重复、每空间 2 题、正超时预算")
    identity = engineering_identity()
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        queries = load_queries(args.historical_queries, args.binding)
        write_new(args.output / "inputs.json", {"identity": identity, "queries": queries})
        with corpus_guard(args.manifest, args.binding) as ctx:
            result = asyncio.run(probe(ctx, args, queries))
        result["guard"] = ctx.receipt
        result["engineering_identity"] = identity
        write_new(args.output / "summary.json", result)
        return 1 if result["failed"] else 0
    except Exception as exc:  # noqa: BLE001 — 保留失败包，不覆盖历史轮次
        write_new(
            args.output / "invalid.json",
            {
                "valid": False,
                "error": redact_text(str(exc)),
                "traceback": redact_text(traceback.format_exc()),
            },
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
