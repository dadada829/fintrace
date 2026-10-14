"""三轮交替次序验证评分词项压缩；全部范围内匹配行核验原生分值。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
import traceback
from collections import defaultdict
from pathlib import Path
from typing import Any, cast
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from sqlalchemy import Float, func, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models.chunks import Chunk
from app.observability.redaction import redact_text
from app.rag.lexical import _custom_lexical_plan
from app.rag.lexical_filter import absorbed_or_filter
from app.rag.vector import EvidenceSpace
from scripts import p3_lexical_scope_probe as scope_probe
from scripts.p3_corpus_guard import ValidatedCorpus, corpus_guard
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_lexical_cost_probe import (
    TimedSession,
    archive_source,
    counters,
    experimental_statement,
    query_rows,
    schedules,
)
from scripts.p3_lexical_plan_probe import engineering_identity, load_queries
from scripts.p3_lexical_score_query import unique_or_score_query
from scripts.p3_public_rank_experiment import percentile
from scripts.p3_split_gold import write_new

ARMS = ("baseline", "bound_custom", "bound_unique_custom")
_FULL_FILTER_CHECK = text(
    "SELECT count(*) AS scoped_rows, count(*) FILTER (WHERE "
    "(content_tsv @@ CAST(:original AS tsquery)) IS DISTINCT FROM "
    "(content_tsv @@ CAST(:filtered AS tsquery))) AS different_matches "
    "FROM chunks WHERE doc_id = ANY(:docs) AND chunk_type = ANY(:types)"
)
PRODUCTION_ARMS = ("legacy", "production")
_FULL_SCORE_CHECK = text(
    "SELECT count(*) AS matching_rows, count(*) FILTER (WHERE "
    "ts_rank(content_tsv, CAST(:original AS tsquery)) IS DISTINCT FROM "
    "ts_rank(content_tsv, CAST(:score_query AS tsquery))) AS different_scores "
    "FROM chunks WHERE doc_id = ANY(:docs) AND chunk_type = ANY(:types) "
    "AND content_tsv @@ CAST(:original AS tsquery)"
)


def arm_order(index: int, round_no: int, arms: tuple[str, ...] = ARMS) -> tuple[str, ...]:
    rotation = (index + round_no - 1) % len(arms)
    return arms[rotation:] + arms[:rotation]


async def score_statement(session: Any, item: dict[str, Any]) -> tuple[Any, dict[str, Any], Any]:
    stmt, parameters = await experimental_statement(session, item, "bound_custom")
    score_query = unique_or_score_query(parameters["prepared_tsquery"])
    score = func.ts_rank(
        Chunk.content_tsv, text("CAST(:score_tsquery AS tsquery)"), type_=Float()
    ).label("score")
    stmt = (
        stmt.with_only_columns(Chunk.chunk_id, Chunk.text, score)
        .order_by(None)
        .order_by(score.desc(), Chunk.chunk_id.asc())
    )
    return stmt, {**parameters, "score_tsquery": score_query.value}, score_query


async def measured_rows(session: TimedSession, item: dict[str, Any], arm: str) -> list[tuple]:
    if arm in {*scope_probe.ARMS[1:], "absorbed_filter"}:
        return await scope_probe.rows(session, item, arm)
    if arm in {"legacy", "baseline"}:
        # 显式保留 ADR-0037 原始 SQL，避免生产更新后旧基线随之变化。
        stmt, parameters = await experimental_statement(session, item, "baseline")
        async with _custom_lexical_plan(cast(AsyncSession, session)):
            return [tuple(r) for r in (await session.execute(stmt, parameters)).all()]
    if arm != "bound_unique_custom":
        return await query_rows(session, item, "baseline" if arm == "production" else arm)
    stmt, parameters, _ = await score_statement(session, item)
    async with _custom_lexical_plan(cast(AsyncSession, session)):
        return [tuple(r) for r in (await session.execute(stmt, parameters)).all()]


def summary_rows(samples: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for row in samples:
        groups[(row["round"], row["phase"], row["arm"], row["space"])].append(row)
    return [
        {
            "round": key[0],
            "phase": key[1],
            "arm": key[2],
            "space": key[3],
            "requests": len(rows),
            "failed": sum(r["status"] != "ok" for r in rows),
            "p50_ms": percentile([r["elapsed_ms"] for r in rows], 0.5),
            "p95_ms": percentile([r["elapsed_ms"] for r in rows], 0.95),
        }
        for key, rows in sorted(groups.items())
    ]


async def probe(
    ctx: ValidatedCorpus,
    output: Path,
    queries: list[dict[str, Any]],
    arms: tuple[str, ...] = ARMS,
    *,
    warmup: int = 0,
) -> dict[str, Any]:
    samples: list[dict[str, Any]] = []
    reference: dict[str, list[tuple]] = {}
    for round_no in range(1, 4):
        for phase, schedule in schedules(queries):
            engines = {arm: ctx.async_engine() for arm in arms}
            sessions = {
                arm: async_sessionmaker(e, expire_on_commit=False, autoflush=False)
                for arm, e in engines.items()
            }
            try:
                # 固定首十个输入；冷启动在第一项内保留，不能作为静默排除的失败。
                for arm in arms:
                    for wi, item in enumerate(schedule[:warmup]):
                        start = time.perf_counter()
                        record = {"round": round_no, "phase": phase, "arm": arm, **item}
                        async with sessions[arm]() as session:
                            timed = TimedSession(session)
                            try:
                                async with asyncio.timeout(60):
                                    await measured_rows(timed, item, arm)
                                record["status"] = "ok"
                            except Exception as exc:  # noqa: BLE001 预热失败也留痕
                                record.update(status="failed", error=redact_text(str(exc)))
                        record.update(
                            elapsed_ms=(time.perf_counter() - start) * 1000, stages=timed.stages
                        )
                        write_new(output / "warmup" / f"{round_no}-{phase}-{arm}-{wi}.json", record)
                        if record["status"] != "ok":
                            raise ValueError("scope_probe_warmup_failed")
                for index, item in enumerate(schedule):
                    # 各池独立复用连接，依次执行；每个输入轮转先后次序，平衡顺序偏差。
                    order = arm_order(index, round_no, arms)
                    for order_index, arm in enumerate(order):
                        key = item["gold_id"] + "/" + item["space"]
                        async with sessions[arm]() as session:
                            await session.execute(text("SET LOCAL plan_cache_mode = auto"))
                            before = await counters(session)
                            timed = TimedSession(session)
                            sample = {
                                "round": round_no,
                                "phase": phase,
                                "arm": arm,
                                "index": index,
                                "order_index": order_index,
                                **item,
                            }
                            start = time.perf_counter()
                            try:
                                async with asyncio.timeout(60):
                                    rows = await measured_rows(timed, item, arm)
                                sample["elapsed_ms"] = (time.perf_counter() - start) * 1000
                                after = await counters(session)
                                mode = (
                                    await session.execute(text("SHOW plan_cache_mode"))
                                ).scalar_one()
                                if mode != "auto":
                                    raise ValueError("plan_setting_not_restored")
                                if sum(r["generic_plans"] for r in after) != sum(
                                    r["generic_plans"] for r in before
                                ) or sum(r["custom_plans"] for r in after) <= sum(
                                    r["custom_plans"] for r in before
                                ):
                                    raise ValueError("custom_plan_not_enforced")
                                if key in reference and rows != reference[key]:
                                    raise ValueError("candidate_text_score_or_order_changed")
                                reference.setdefault(key, rows)
                                ids = [r[0] for r in rows]
                                actual = (
                                    (
                                        await session.execute(
                                            text(
                                                "SELECT chunk_id,doc_id,chunk_type FROM chunks "
                                                "WHERE chunk_id = ANY(:ids)"
                                            ),
                                            {"ids": ids},
                                        )
                                    ).all()
                                    if ids
                                    else []
                                )
                                if len(actual) != len(rows) or any(
                                    str(r.doc_id) not in item["docs"]
                                    or r.chunk_type not in EvidenceSpace(item["space"]).chunk_types
                                    for r in actual
                                ):
                                    raise ValueError("candidate_scope_changed")
                                sample.update(
                                    status="ok",
                                    returned=len(rows),
                                    ordered_rows_sha256=canonical_sha256(
                                        [[str(r[0]), r[1], r[2]] for r in rows]
                                    ),
                                    restored_plan_cache_mode=mode,
                                    prepared_plans_before=before,
                                    prepared_plans_after=after,
                                )
                            except Exception as exc:  # noqa: BLE001 失败保留在完整分母
                                sample.update(
                                    status="failed",
                                    error=redact_text(str(exc)),
                                    elapsed_ms=sample.get(
                                        "elapsed_ms", (time.perf_counter() - start) * 1000
                                    ),
                                )
                            sample["stages"] = timed.stages
                            samples.append(sample)
                            write_new(output / "samples" / f"{len(samples):04d}.json", sample)
                            print(
                                json.dumps(
                                    {
                                        k: sample[k]
                                        for k in (
                                            "round",
                                            "phase",
                                            "arm",
                                            "index",
                                            "status",
                                            "elapsed_ms",
                                        )
                                    }
                                ),
                                flush=True,
                            )
            finally:
                for engine in engines.values():
                    await engine.dispose()
    audits = []
    engine = ctx.async_engine()
    audit_sessions = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    try:
        if arms in (scope_probe.ARMS, scope_probe.FILTER_ARMS):
            for index, item in enumerate(queries):
                for arm in arms[1:]:
                    async with audit_sessions() as session, asyncio.timeout(60):
                        plan = await scope_probe.explain(session, item, arm)
                    write_new(
                        output / "plans" / f"{index:03d}-{arm}.json",
                        {"item": item, "arm": arm, "plan": plan},
                    )
        # 全部计时结束后核验全匹配集合，避免额外扫描影响某一臂的缓存/次序。
        for index, item in enumerate(queries):
            audit = {"index": index, **item}
            try:
                async with audit_sessions() as session, asyncio.timeout(60):
                    _, parameters, score_query = await score_statement(session, item)
                    async with _custom_lexical_plan(session):
                        row = (
                            (
                                await session.execute(
                                    _FULL_SCORE_CHECK,
                                    {
                                        "docs": [UUID(d) for d in item["docs"]],
                                        "types": list(EvidenceSpace(item["space"]).chunk_types),
                                        "original": parameters["prepared_tsquery"],
                                        "score_query": parameters["score_tsquery"],
                                    },
                                )
                            )
                            .mappings()
                            .one()
                        )
                    audit.update(
                        matching_rows=row["matching_rows"],
                        different_scores=row["different_scores"],
                        original_operands=score_query.original_operands,
                        unique_operands=score_query.unique_operands,
                        reduced=score_query.reduced,
                        reason=score_query.reason,
                        status="ok" if row["different_scores"] == 0 else "failed",
                    )
                    if arms == scope_probe.FILTER_ARMS:
                        filtered = absorbed_or_filter(parameters["prepared_tsquery"])
                        async with _custom_lexical_plan(session):
                            matches = (
                                (
                                    await session.execute(
                                        _FULL_FILTER_CHECK,
                                        {
                                            "docs": [UUID(d) for d in item["docs"]],
                                            "types": list(EvidenceSpace(item["space"]).chunk_types),
                                            "original": parameters["prepared_tsquery"],
                                            "filtered": filtered,
                                        },
                                    )
                                )
                                .mappings()
                                .one()
                            )
                        audit.update(
                            **dict(matches),
                            filter_changed=filtered != parameters["prepared_tsquery"],
                        )
                        if matches["different_matches"]:
                            audit["status"] = "failed"
            except Exception as exc:  # noqa: BLE001 等价核验失败不得伪装为计时成功
                audit.update(status="failed", error=redact_text(str(exc)))
            audits.append(audit)
            write_new(output / "score-audits" / f"{index:04d}.json", audit)
    finally:
        await engine.dispose()
    failed_requests = sum(r["status"] != "ok" for r in samples)
    failed_audits = sum(r["status"] != "ok" for r in audits)
    return {
        "schema_version": "p3-lexical-score-probe-v1",
        "samples": len(samples),
        "failed": failed_requests + failed_audits,
        "failed_requests": failed_requests,
        "score_audits": len(audits),
        "failed_score_audits": failed_audits,
        "all_matching_rows_score_checked": sum(r.get("matching_rows", 0) for r in audits),
        "different_scores": sum(r.get("different_scores", 0) for r in audits),
        "all_scoped_rows_filter_checked": sum(r.get("scoped_rows", 0) for r in audits),
        "different_matches": sum(r.get("different_matches", 0) for r in audits),
        "compared_queries": len(reference),
        "queries_sha256": canonical_sha256(queries),
        "summary": summary_rows(samples),
        "rounds": 3,
        "warmup_per_pool": warmup,
        "timing_includes_construction_normalization_setup_and_restore": True,
        "connection_start": "new_pool_per_round_phase_arm; buffers_not_flushed",
        "arm_order": "rotate_per_input_and_round; all_calls_sequential",
        "formal_performance_replacement": False,
        "private_holdout_read": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "binding", "historical-queries", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument(
        "--stage",
        choices=("score_unique", "score_production", "scope", "filter"),
        default="score_unique",
    )
    args = parser.parse_args()
    arms = PRODUCTION_ARMS if args.stage == "score_production" else ARMS
    if args.stage == "scope":
        arms = scope_probe.ARMS
    elif args.stage == "filter":
        arms = scope_probe.FILTER_ARMS
    identity = engineering_identity()
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        source_index = archive_source(args.output)
        queries = load_queries(args.historical_queries, args.binding)
        write_new(
            args.output / "inputs.json",
            {"identity": identity, "queries": queries, "arms": arms, "rounds": 3},
        )
        with corpus_guard(
            args.manifest, args.binding, audit_directory=args.output / "guard"
        ) as ctx:
            result = asyncio.run(
                probe(
                    ctx,
                    args.output,
                    queries,
                    arms,
                    warmup=10 if args.stage in {"scope", "filter"} else 0,
                )
            )
        if any(
            content_sha256((ROOT / row["path"]).read_bytes()) != row["sha256"]
            for row in source_index
        ):
            raise ValueError("archived_source_changed_during_probe")
        result.update(guard=ctx.receipt, engineering_identity=identity)
        write_new(args.output / "summary.json", result)
        return 1 if result["failed"] else 0
    except Exception as exc:  # noqa: BLE001 完整保留失败包，禁止改签历史轮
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
