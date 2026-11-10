"""公开工程身份拆分词法成本并对照查询形状；候选不自动晋级生产。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
import traceback
import zipfile
from pathlib import Path
from typing import Any, cast
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.sql.elements import TextClause

from app.db.models.chunks import Chunk
from app.observability.redaction import redact_text
from app.rag.lexical import (
    _custom_lexical_plan,
    build_candidate_tsquery,
    default_limit_for,
)
from app.rag.vector import EvidenceSpace
from scripts.p3_corpus_guard import ValidatedCorpus, corpus_guard
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_lexical_plan_probe import engineering_identity, load_queries
from scripts.p3_public_rank_experiment import percentile
from scripts.p3_split_gold import write_new
from scripts.p3_ts_rank import build_lexical_stmt
from scripts.p3_ts_rank import retrieve_ts_rank as retrieve_lexical_channel

ARMS = ("baseline", "bound_auto", "bound_custom", "scalar_auto")
LATE_ARMS = ("baseline", "bound_custom", "late_custom", "bound_late_custom")
_COUNTERS = text(
    "SELECT name,generic_plans,custom_plans FROM pg_prepared_statements "
    "WHERE statement LIKE 'SELECT chunks.chunk_id, chunks.text, ts_rank(%' "
    "OR statement LIKE 'SELECT ranked.chunk_id, chunks.text, ranked.score%' "
    "OR statement LIKE 'SELECT document_chunks.chunk_id, document_chunks.text, ts_rank(%' "
    "ORDER BY name"
)


async def counters(session: AsyncSession) -> list[dict[str, Any]]:
    return [dict(r) for r in (await session.execute(_COUNTERS)).mappings()]


def archive_source(output: Path) -> list[dict[str, Any]]:
    """归档实际公开候选源码；只遍历明确的代码/配置白名单。"""
    files = sorted(
        [
            *(ROOT / "backend/app").rglob("*.py"),
            *(ROOT / "scripts").glob("p3_*.py"),
            ROOT / "scripts/p3_public_container_snapshot.sh",
            ROOT / "scripts/p3_run_lexical_cost_probe.ps1",
            ROOT / "scripts/p3_run_public_accuracy_preaccept.ps1",
            ROOT / "scripts/p3_engineering_console_command.ps1",
            ROOT / "backend/uv.lock",
            ROOT / "backend/pyproject.toml",
            ROOT / "backend/config.yaml",
        ]
    )
    index = []
    with zipfile.ZipFile(output / "source.zip", "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            body = path.read_bytes()
            name = path.relative_to(ROOT).as_posix()
            archive.writestr(name, body)
            index.append({"path": name, "size": len(body), "sha256": content_sha256(body)})
    write_new(
        output / "source-index.json", {"files": index, "files_sha256": canonical_sha256(index)}
    )
    return index


class TimedSession:
    """只在被测调用内记录 execute 往返，不更改 SQL 或驱动结果。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.stages: list[dict[str, Any]] = []

    async def execute(self, statement: Any, parameters: Any = None) -> Any:
        sql = statement.text if isinstance(statement, TextClause) else ""
        if "current_setting('plan_cache_mode')" in sql:
            stage = "enter_custom"
        elif "set_config('plan_cache_mode'" in sql:
            stage = "restore_plan"
        elif sql.startswith("SELECT CAST("):
            stage = "construct_tsquery"
        else:
            stage = "retrieve_sql"
        start = time.perf_counter()
        try:
            return await self.session.execute(statement, parameters)
        finally:
            self.stages.append({"stage": stage, "elapsed_ms": (time.perf_counter() - start) * 1000})


async def experimental_statement(
    session: Any, item: dict[str, Any], arm: str
) -> tuple[Any, dict[str, Any]]:
    """仍用数据库原始 v3 骨架生成词项；绑定值从不进入 SQL 字面量。"""
    _, _, tsq = build_candidate_tsquery(item["query"])
    if tsq is None:
        raise ValueError("diagnostic_requires_nonempty_query")
    if arm in {"bound_auto", "bound_custom", "bound_late_custom"}:
        value = (
            await session.execute(text(f"SELECT CAST({tsq} AS text)"), {"query": item["query"]})
        ).scalar_one()
        tsq = "CAST(:prepared_tsquery AS tsquery)"
        parameters = {"prepared_tsquery": value}
    elif arm == "scalar_auto":
        tsq = f"(SELECT {tsq})"
        parameters = {"query": item["query"]}
    elif arm in {"baseline", "late_custom"}:
        parameters = {"query": item["query"]}
    else:
        raise ValueError("unknown_experiment_arm")
    stmt = build_lexical_stmt(
        allowed_doc_ids=frozenset(UUID(d) for d in item["docs"]),
        space=EvidenceSpace(item["space"]),
        limit=default_limit_for(EvidenceSpace(item["space"])),
        tsq=tsq,
    )
    if arm in {"late_custom", "bound_late_custom"}:
        ranked = stmt.with_only_columns(Chunk.chunk_id, stmt.selected_columns.score).subquery(
            "ranked"
        )
        stmt = (
            select(ranked.c.chunk_id, Chunk.text, ranked.c.score)
            .select_from(ranked.join(Chunk, Chunk.chunk_id == ranked.c.chunk_id))
            .order_by(ranked.c.score.desc(), ranked.c.chunk_id.asc())
        )
    return stmt, parameters


async def query_rows(session: TimedSession, item: dict[str, Any], arm: str) -> list[tuple]:
    if arm == "baseline":
        result = await retrieve_lexical_channel(
            cast(AsyncSession, session),  # 仅透明 execute 观测器，不替换数据库会话。
            item["query"],
            allowed_doc_ids=frozenset(UUID(d) for d in item["docs"]),
            space=EvidenceSpace(item["space"]),
        )
        return [(c.chunk_id, c.text, c.score) for c in result.candidates]
    stmt, parameters = await experimental_statement(session, item, arm)
    if arm.endswith("_custom"):
        async with _custom_lexical_plan(cast(AsyncSession, session)):
            return [tuple(r) for r in (await session.execute(stmt, parameters)).all()]
    return [tuple(r) for r in (await session.execute(stmt, parameters)).all()]


async def explain(session: AsyncSession, item: dict[str, Any], arm: str) -> Any:
    stmt, parameters = await experimental_statement(session, item, arm)
    connection = await session.connection()
    compiled = stmt.params(**parameters).compile(
        dialect=connection.dialect, compile_kwargs={"render_postcompile": True}
    )
    values = tuple(compiled.params[name] for name in compiled.positiontup or [])
    sql = "EXPLAIN (ANALYZE, BUFFERS, SETTINGS, FORMAT JSON) " + str(compiled)
    if arm == "baseline" or arm.endswith("_custom"):
        async with _custom_lexical_plan(session):
            return (await connection.exec_driver_sql(sql, values)).scalar_one()
    return (await connection.exec_driver_sql(sql, values)).scalar_one()


def schedules(queries: list[dict[str, Any]]) -> list[tuple[str, list[dict[str, Any]]]]:
    repeated = []
    for space in EvidenceSpace:
        pool = [q for q in queries if q["space"] == space.value]
        worst = max(pool, key=lambda q: q["historical_ms"])
        repeated.extend([worst, *[q for q in pool if q is not worst]][:6])
    return [("repeated", [q for q in repeated for _ in range(8)]), ("mixed", queries)]


def summarize(samples: list[dict[str, Any]], arms: tuple[str, ...] = ARMS) -> list[dict[str, Any]]:
    result = []
    for phase in ("repeated", "mixed"):
        for arm in arms:
            for space in EvidenceSpace:
                rows = [
                    r
                    for r in samples
                    if (r["phase"], r["arm"], r["space"]) == (phase, arm, space.value)
                ]
                values = [r["elapsed_ms"] for r in rows]
                stages = {}
                for stage in ("enter_custom", "restore_plan", "construct_tsquery", "retrieve_sql"):
                    durations = [
                        s["elapsed_ms"] for r in rows for s in r["stages"] if s["stage"] == stage
                    ]
                    if durations:
                        stages[stage] = {
                            "calls": len(durations),
                            "p50_ms": percentile(durations, 0.5),
                            "p95_ms": percentile(durations, 0.95),
                        }
                result.append(
                    {
                        "phase": phase,
                        "arm": arm,
                        "space": space.value,
                        "requests": len(rows),
                        "failed": sum(r["status"] != "ok" for r in rows),
                        "p50_ms": percentile(values, 0.5),
                        "p95_ms": percentile(values, 0.95),
                        "stages": stages,
                    }
                )
    return result


async def probe(
    ctx: ValidatedCorpus, output: Path, queries: list[dict[str, Any]], arms: tuple[str, ...] = ARMS
) -> dict[str, Any]:
    samples: list[dict[str, Any]] = []
    reference: dict[str, list[tuple]] = {}
    for phase, schedule in schedules(queries):
        # 每个输入先建立 baseline，再逆序对照三种候选，避免缺失基准。
        ordered_arms = arms if phase == "repeated" else (arms[0], *reversed(arms[1:]))
        for arm in ordered_arms:
            engine = ctx.async_engine()
            sessions = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
            try:
                for index, item in enumerate(schedule):
                    key = item["gold_id"] + "/" + item["space"]
                    async with sessions() as session:
                        await session.execute(text("SET LOCAL plan_cache_mode = auto"))
                        before = await counters(session)
                        timed = TimedSession(session)
                        sample = {"phase": phase, "arm": arm, "index": index, **item}
                        start = time.perf_counter()
                        try:
                            async with asyncio.timeout(60):
                                rows = await query_rows(timed, item, arm)
                            sample["elapsed_ms"] = (time.perf_counter() - start) * 1000
                            after = await counters(session)
                            mode = (
                                await session.execute(text("SHOW plan_cache_mode"))
                            ).scalar_one()
                            if mode != "auto":
                                raise ValueError("plan_setting_changed")
                            if key in reference and rows != reference[key]:
                                raise ValueError("candidate_text_score_or_order_changed")
                            if arm == "baseline":
                                reference.setdefault(key, rows)
                            elif key not in reference:
                                raise ValueError("baseline_reference_missing")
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
                            if not after:
                                raise ValueError("plan_telemetry_missing")
                            if (arm == "baseline" or arm.endswith("_custom")) and sum(
                                r["generic_plans"] for r in before
                            ) != sum(r["generic_plans"] for r in after):
                                raise ValueError("custom_plan_not_enforced")
                            if (arm == "baseline" or arm.endswith("_custom")) and sum(
                                r["custom_plans"] for r in after
                            ) <= sum(r["custom_plans"] for r in before):
                                raise ValueError("custom_plan_counter_did_not_advance")
                            sample.update(
                                status="ok",
                                returned=len(rows),
                                ordered_rows_sha256=canonical_sha256(
                                    [[str(r[0]), r[1], r[2]] for r in rows]
                                ),
                                prepared_plans_before=before,
                                prepared_plans_after=after,
                                restored_plan_cache_mode=mode,
                            )
                        except Exception as exc:  # noqa: BLE001 失败保留在分母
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
                                    for k in ("phase", "arm", "index", "status", "elapsed_ms")
                                }
                            ),
                            flush=True,
                        )
                if phase == "repeated":
                    for space in EvidenceSpace:
                        worst = max(
                            (q for q in queries if q["space"] == space.value),
                            key=lambda q: q["historical_ms"],
                        )
                        async with sessions() as session:
                            async with asyncio.timeout(60):
                                plan = await explain(session, worst, arm)
                            write_new(
                                output / "plans" / f"{arm}-{space.value}.json",
                                {
                                    "item": worst,
                                    "arm": arm,
                                    "separate_diagnostic_not_timed_request": True,
                                    "plan": plan,
                                },
                            )
            finally:
                await engine.dispose()
    return {
        "schema_version": "p3-lexical-cost-probe-v2",
        "samples": len(samples),
        "failed": sum(r["status"] != "ok" for r in samples),
        "compared_queries": len(reference),
        "queries_sha256": canonical_sha256(queries),
        "summary": summarize(samples, arms),
        "includes_all_query_construction_and_settings": True,
        "connection_start": "new_pool_per_phase_and_arm; shared_database_buffers_not_flushed",
        "formal_performance_replacement": False,
        "private_holdout_read": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "binding", "historical-queries", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--stage", choices=("cost", "late_text"), default="cost")
    args = parser.parse_args()
    identity = engineering_identity()
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        source_index = archive_source(args.output)
        queries = load_queries(args.historical_queries, args.binding)
        arms = ARMS if args.stage == "cost" else LATE_ARMS
        write_new(
            args.output / "inputs.json",
            {"identity": identity, "queries": queries, "arms": arms, "stage": args.stage},
        )
        with corpus_guard(
            args.manifest, args.binding, audit_directory=args.output / "guard"
        ) as ctx:
            result = asyncio.run(probe(ctx, args.output, queries, arms))
        if any(
            content_sha256((ROOT / row["path"]).read_bytes()) != row["sha256"]
            for row in source_index
        ):
            raise ValueError("archived_source_changed_during_probe")
        result.update(guard=ctx.receipt, engineering_identity=identity, stage=args.stage)
        write_new(args.output / "summary.json", result)
        return 1 if result["failed"] else 0
    except Exception as exc:  # noqa: BLE001 保留整轮无效原因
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
