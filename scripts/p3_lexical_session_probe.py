"""观察真实词法调用的事务与会话成本；不替代包含模型/原件的全链验收。"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from functools import partial
from pathlib import Path
from typing import Any
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.rag.lexical import retrieve_lexical_channel
from app.rag.vector import EvidenceSpace
from scripts.p3_corpus_guard import corpus_guard
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_lexical_native_probe import retrieve_native_once, retrieve_scoped_native_once
from scripts.p3_lexical_plan_probe import engineering_identity, load_queries
from scripts.p3_lexical_restore_probe import (
    RestoreResult,
    retrieve_restoring,
    retrieve_separate_reference,
    retrieve_table_absorbed,
)
from scripts.p3_lexical_server_probe import retrieve_server_timed
from scripts.p3_public_rank_experiment import percentile
from scripts.p3_retrieval_trace import CURRENT, RetrievalTrace, activate
from scripts.p3_split_gold import write_new

SPACE: ContextVar[str | None] = ContextVar("session_probe_space", default=None)


def sql_kind(statement: str) -> str | None:
    if statement.startswith("WITH restored AS MATERIALIZED") and "server_observed_ms" in statement:
        return "server_retrieve_sql"
    if statement.startswith("WITH scoped_chunks AS MATERIALIZED"):
        return "scoped_native_query_sql"
    if statement.startswith("WITH native_query AS MATERIALIZED"):
        return "native_query_sql"
    if statement.startswith("WITH restored AS MATERIALIZED"):
        return "retrieve_restore_sql"
    if statement.startswith("SET TRANSACTION SNAPSHOT"):
        return "snapshot_import"
    if statement.startswith("SET TRANSACTION ISOLATION"):
        return "transaction_isolation"
    if "current_setting('plan_cache_mode')" in statement:
        return "enter_custom"
    if "set_config('plan_cache_mode'" in statement:
        return "restore_plan"
    if statement.startswith("SELECT chunks.chunk_id, chunks.text, ts_rank("):
        return "retrieve_sql"
    return None


class SqlObserver:
    """只记阶段/耗时/错误类型；不保存 SQL、绑定参数或驱动异常正文。"""

    def before(
        self,
        _conn: Any,
        _cursor: Any,
        statement: str,
        _params: Any,
        context: Any,
        _many: Any,
    ) -> None:
        trace, space, kind = CURRENT.get(), SPACE.get(), sql_kind(statement)
        context.p3_session_trace = (
            (trace, space, kind, time.perf_counter()) if trace and kind else None
        )

    def finish(self, context: Any, error: str | None = None) -> None:
        saved = getattr(context, "p3_session_trace", None)
        if saved is None:
            return
        context.p3_session_trace = None
        trace, space, kind, started = saved
        trace.events.append(
            {
                "stage": kind,
                "space": space,
                "elapsed_ms": (time.perf_counter() - started) * 1000,
                "error_type": error,
            }
        )

    def after(
        self,
        _conn: Any,
        _cursor: Any,
        _statement: Any,
        _params: Any,
        context: Any,
        _many: Any,
    ) -> None:
        self.finish(context)

    def error(self, context: Any) -> None:
        self.finish(context.execution_context, type(context.original_exception).__name__)


@contextmanager
def observe_sql(engine: Any) -> Iterator[None]:
    observer = SqlObserver()
    listeners: list[tuple[str, Callable[..., Any]]] = [
        ("before_cursor_execute", observer.before),
        ("after_cursor_execute", observer.after),
        ("handle_error", observer.error),
    ]
    for name, callback in listeners:
        event.listen(engine.sync_engine, name, callback)
    try:
        yield
    finally:
        for name, callback in listeners:
            event.remove(engine.sync_engine, name, callback)


async def call(
    sessions: Any,
    item: dict[str, Any],
    *,
    retrieve_fn: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    trace = RetrievalTrace()
    token = SPACE.set(item["space"])
    start, inner_ms = time.perf_counter(), None
    record = {**item, "status": "ok"}
    try:
        with activate(trace):
            async with asyncio.timeout(60), sessions() as session:
                inner_start = time.perf_counter()
                retrieve = retrieve_fn or retrieve_lexical_channel
                result = await retrieve(
                    session,
                    item["query"],
                    allowed_doc_ids=frozenset(UUID(x) for x in item["docs"]),
                    space=EvidenceSpace(item["space"]),
                )
                inner_ms = (time.perf_counter() - inner_start) * 1000
                if isinstance(result, RestoreResult):
                    record.update(
                        previous_mode=result.previous_mode,
                        restored_mode=result.restored_mode,
                    )
                exit_start = time.perf_counter()
            record["session_exit_ms"] = (time.perf_counter() - exit_start) * 1000
        record["call_ms"] = (time.perf_counter() - start) * 1000
        record.update(
            returned=result.returned,
            ordered_rows_sha256=canonical_sha256(
                [[str(r.chunk_id), r.text, r.score] for r in result.candidates]
            ),
        )
    except Exception as exc:  # noqa: BLE001 保留失败分母，不输出驱动凭证
        record.update(
            status="failed",
            error_type=type(exc).__name__,
            call_ms=(time.perf_counter() - start) * 1000,
        )
    finally:
        SPACE.reset(token)
    record.update(inner_ms=inner_ms, sql_events=trace.events)
    return record


def pair_queries(queries: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in queries:
        groups[item["gold_id"]].append(item)
    for pair in groups.values():
        if len(pair) != 2 or {q["space"] for q in pair} != {s.value for s in EvidenceSpace}:
            raise ValueError("session_probe_requires_exact_space_pair")
        if pair[0]["query"] != pair[1]["query"] or pair[0]["docs"] != pair[1]["docs"]:
            raise ValueError("session_probe_pair_scope_changed")
    if not groups:
        raise ValueError("session_probe_population_empty")
    return list(groups.values())


def stage_metrics(rows: list[dict[str, Any]], kind: str) -> dict[str, Any]:
    events = [e for r in rows for e in r["sql_events"] if e["stage"] == kind]
    metrics: dict[str, Any] = {
        "calls": len(events),
        "p95_ms": percentile([e["elapsed_ms"] for e in events], 0.95),
    }
    observed = [e for e in events if "server_observed_ms" in e]
    if observed:
        metrics.update(
            server_observed_calls=len(observed),
            server_observed_p95_ms=percentile([e["server_observed_ms"] for e in observed], 0.95),
            # 逐调用相减后取分位数，不能拿两个 p95 相减；不是纯网络耗时。
            unobserved_remainder_p95_ms=percentile(
                [e["elapsed_ms"] - e["server_observed_ms"] for e in observed], 0.95
            ),
        )
    return metrics


async def probe(
    ctx: Any,
    output: Path,
    queries: list[dict[str, Any]],
    *,
    comparison: str | None = None,
) -> dict[str, Any]:
    pairs = pair_queries(queries)
    comparisons = {
        None: ("separate",),
        "transaction": ("separate", "driver"),
        "restore": ("separate", "query_restore"),
        "native_once": ("production", "native_once"),
        "native_scope": ("production", "native_scope"),
        "server": ("production", "server"),
        "table_filter": ("production", "table_filter"),
    }
    if comparison not in comparisons:
        raise ValueError("session_probe_comparison_unknown")
    arms = comparisons[comparison]
    engines = {
        arm: ctx.async_engine(transaction_start="driver" if arm == "driver" else "separate")
        for arm in arms
    }
    callers = dict.fromkeys(arms, call)
    if comparison == "restore":
        callers["separate"] = partial(call, retrieve_fn=retrieve_separate_reference)
        callers["query_restore"] = partial(call, retrieve_fn=retrieve_restoring)
    if comparison == "native_once":
        callers["native_once"] = partial(call, retrieve_fn=retrieve_native_once)
    if comparison == "native_scope":
        callers["native_scope"] = partial(call, retrieve_fn=retrieve_scoped_native_once)
    if comparison == "server":
        callers["server"] = partial(call, retrieve_fn=retrieve_server_timed)
    if comparison == "table_filter":
        # 接入后保留接入前两往返控制，不能把两臂都悄悄变成新生产。
        callers["production"] = partial(call, retrieve_fn=retrieve_restoring)
        callers["table_filter"] = partial(call, retrieve_fn=retrieve_table_absorbed)
    sessions = {
        arm: async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        for arm, engine in engines.items()
    }
    reference: dict[tuple[str, str], str] = {}
    samples: list[dict[str, Any]] = []
    try:
        with ExitStack() as stack:
            for engine in engines.values():
                stack.enter_context(observe_sql(engine))
            for n in range(1, 4):
                for arm in arms:
                    for i, pair in enumerate(pairs[:10]):
                        rows = await asyncio.gather(
                            *(callers[arm](sessions[arm], item) for item in pair)
                        )
                        write_new(
                            output / f"round-{n}" / "warmup" / f"{arm}-{i:03d}.json",
                            {"rows": rows},
                        )
                        if any(r["status"] != "ok" for r in rows):
                            raise ValueError("session_probe_warmup_failed")
                for i, pair in enumerate(pairs):
                    order = arms if (i + n) % 2 else tuple(reversed(arms))
                    for arm in order:
                        rows = await asyncio.gather(
                            *(callers[arm](sessions[arm], item) for item in pair)
                        )
                        for row in rows:
                            key = (row["gold_id"], row["space"])
                            if row["status"] == "ok":
                                value = row["ordered_rows_sha256"]
                                if key in reference and value != reference[key]:
                                    raise ValueError("session_probe_ordered_result_changed")
                                reference.setdefault(key, value)
                            row.update(round=n, index=i, arm=arm)
                            samples.append(row)
                        write_new(
                            output / f"round-{n}" / "samples" / f"{arm}-{i:03d}.json",
                            {"rows": rows},
                        )
    finally:
        for engine in engines.values():
            await engine.dispose()
    summary = []
    groups: dict[tuple[int, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in samples:
        groups[(row["round"], row["arm"], row["space"])].append(row)
    for (n, arm, space), rows in sorted(groups.items()):
        kinds = sorted({e["stage"] for r in rows for e in r["sql_events"]})
        summary.append(
            {
                "round": n,
                "arm": arm,
                "space": space,
                "calls": len(rows),
                "failed": sum(r["status"] != "ok" for r in rows),
                "call_p95_ms": percentile([r["call_ms"] for r in rows], 0.95),
                "inner_p95_ms": percentile(
                    [r["inner_ms"] for r in rows if r["inner_ms"] is not None], 0.95
                ),
                "session_exit_p95_ms": percentile(
                    [r["session_exit_ms"] for r in rows if "session_exit_ms" in r], 0.95
                ),
                "sql_stages": {kind: stage_metrics(rows, kind) for kind in kinds},
            }
        )
    return {
        "samples": len(samples),
        "failed": sum(r["status"] != "ok" for r in samples),
        "compared_queries": len(reference),
        "summary": summary,
        "rounds": 3,
        "arms": arms,
        "arm_order": "rotate_per_pair_and_round",
        "queries_sha256": canonical_sha256(queries),
        "warmup_pairs_per_round": 10,
        "lexical_spaces_parallel": True,
        "vector_and_model_calls": False,
        "sql_events_exclude_fetch_and_python_adaptation": True,
        "nested_stage_quantiles_not_additive": True,
        "formal_performance_replacement": False,
        "private_holdout_read": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "binding", "historical-queries", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument(
        "--stage",
        choices=(
            "session",
            "transaction",
            "restore",
            "native_once",
            "native_scope",
            "server",
            "table_filter",
        ),
        default="session",
    )
    args = parser.parse_args()
    identity = engineering_identity()
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        files = archive_source(args.output)
        queries = load_queries(args.historical_queries, args.binding)
        write_new(args.output / "inputs.json", {"queries": queries, "identity": identity})
        with corpus_guard(
            args.manifest, args.binding, audit_directory=args.output / "guard"
        ) as ctx:
            result = asyncio.run(
                probe(
                    ctx,
                    args.output,
                    queries,
                    comparison=None if args.stage == "session" else args.stage,
                )
            )
        if any(content_sha256((ROOT / f["path"]).read_bytes()) != f["sha256"] for f in files):
            raise ValueError("session_probe_source_changed")
        result.update(guard=ctx.receipt, engineering_identity=identity)
        write_new(args.output / "summary.json", result)
        return 1 if result["failed"] else 0
    except Exception as exc:  # noqa: BLE001 不泄露异常正文
        write_new(
            args.output / "invalid.json",
            {"valid": False, "error_type": type(exc).__name__},
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
