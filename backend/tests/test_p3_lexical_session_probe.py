"""事务观测保留边界、失败分母及真实生产调用，不记录 SQL/参数。"""

import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import p3_lexical_session_probe as probe
from scripts.p3_retrieval_trace import RetrievalTrace, activate


@pytest.mark.parametrize(
    ("sql", "kind"),
    [
        ("SET TRANSACTION SNAPSHOT 'internal-id'", "snapshot_import"),
        ("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY", "transaction_isolation"),
        (
            "WITH previous AS MATERIALIZED (SELECT current_setting('plan_cache_mode'))",
            "enter_custom",
        ),
        ("SELECT set_config('plan_cache_mode', $1, true)", "restore_plan"),
        ("SELECT chunks.chunk_id, chunks.text, ts_rank(chunks.content_tsv, $1)", "retrieve_sql"),
        ("SELECT unrelated_secret FROM ingest_jobs", None),
        ("WITH native_query AS MATERIALIZED (SELECT 1)", "native_query_sql"),
        ("WITH scoped_chunks AS MATERIALIZED (SELECT 1)", "scoped_native_query_sql"),
        (
            "WITH restored AS MATERIALIZED (SELECT 1) SELECT server_observed_ms",
            "server_retrieve_sql",
        ),
        ("WITH restored AS MATERIALIZED (SELECT set_config($1, $2, $3))", "retrieve_restore_sql"),
    ],
)
def test_sql_classification_is_stage_only(sql, kind):
    assert probe.sql_kind(sql) == kind


def test_observer_never_records_sql_parameters_or_exception_message(monkeypatch):
    times = iter([1.0, 1.05])
    monkeypatch.setattr(probe.time, "perf_counter", lambda: next(times))
    trace, context = RetrievalTrace(), SimpleNamespace()
    observer = probe.SqlObserver()
    token = probe.SPACE.set("narrative")
    try:
        with activate(trace):
            observer.before(
                None,
                None,
                "SET TRANSACTION SNAPSHOT 'private-value'",
                {"password": "fixture-secret"},
                context,
                False,
            )
            observer.error(
                SimpleNamespace(
                    execution_context=context, original_exception=ValueError("fixture-secret")
                )
            )
            observer.after(None, None, None, None, context, False)
    finally:
        probe.SPACE.reset(token)
    assert len(trace.events) == 1
    assert trace.events[0] == {
        "stage": "snapshot_import",
        "space": "narrative",
        "elapsed_ms": pytest.approx(50),
        "error_type": "ValueError",
    }


def test_pairs_refuse_missing_or_changed_scope():
    narrative = {"gold_id": "a", "space": "narrative", "query": "public", "docs": ["a"]}
    table = {**narrative, "space": "table"}
    assert probe.pair_queries([narrative, table]) == [[narrative, table]]
    for bad in [
        [],
        [narrative],
        [narrative, narrative],
        [narrative, {**table, "docs": ["other"]}],
        [narrative, {**table, "query": "other"}],
    ]:
        with pytest.raises(ValueError):
            probe.pair_queries(bad)


def test_actual_sqlalchemy_error_event_is_observed_and_listeners_are_removed():
    engine = create_engine("sqlite://")
    trace = RetrievalTrace()
    try:
        with (
            probe.observe_sql(SimpleNamespace(sync_engine=engine)),
            activate(trace),
            engine.connect() as conn,
            pytest.raises(OperationalError),
        ):
            conn.execute(text("SET TRANSACTION SNAPSHOT 'public-fixture'"))
        with activate(trace), engine.connect() as conn, pytest.raises(OperationalError):
            conn.execute(text("SET TRANSACTION SNAPSHOT 'public-fixture'"))
    finally:
        engine.dispose()
    assert len(trace.events) == 1
    assert trace.events[0]["stage"] == "snapshot_import"
    assert trace.events[0]["error_type"] == "OperationalError"


async def test_probe_keeps_failed_calls_in_each_round_and_disposes_engine(tmp_path, monkeypatch):
    disposed = []

    async def dispose():
        disposed.append(True)

    engine = SimpleNamespace(dispose=dispose)
    monkeypatch.setattr(probe, "observe_sql", lambda _engine: nullcontext())
    monkeypatch.setattr(probe, "async_sessionmaker", lambda *_args, **_kwargs: object())

    async def call(_sessions, item):
        return {
            **item,
            "status": "failed" if item["gold_id"] == "a" and item["space"] == "table" else "ok",
            "call_ms": 100,
            "inner_ms": 90,
            "session_exit_ms": 5,
            "sql_events": [],
            "ordered_rows_sha256": item["gold_id"] + item["space"],
        }

    monkeypatch.setattr(probe, "call", call)
    queries = [
        {"gold_id": gold, "space": space, "query": gold, "docs": [gold]}
        for gold in ["a", "b"]
        for space in ["narrative", "table"]
    ]
    # 预热保持成功；正式测量中的失败调用必须保留分母。
    count = 0

    async def measured_call(sessions, item):
        nonlocal count
        result = await call(sessions, item)
        count += 1
        if count % 8 in {1, 2, 3, 4}:
            result["status"] = "ok"
        return result

    monkeypatch.setattr(probe, "call", measured_call)
    result = await probe.probe(
        SimpleNamespace(async_engine=lambda **_kwargs: engine), tmp_path, queries
    )
    assert result["samples"] == 12 and result["failed"] == 3
    assert [r["calls"] for r in result["summary"]] == [2] * 6
    assert not result["formal_performance_replacement"] and disposed == [True]


@pytest.mark.parametrize("different", [False, True])
async def test_transaction_comparison_rotates_arms_checks_exact_results_and_closes_pools(
    tmp_path, monkeypatch, different
):
    disposed, calls = [], []

    def engine(arm):
        async def dispose():
            disposed.append(arm)

        return SimpleNamespace(arm=arm, dispose=dispose)

    monkeypatch.setattr(probe, "observe_sql", lambda _engine: nullcontext())
    monkeypatch.setattr(probe, "async_sessionmaker", lambda e, **_kwargs: e)

    async def call(sessions, item):
        calls.append((sessions.arm, item["gold_id"], item["space"]))
        return {
            **item,
            "status": "ok",
            "call_ms": 10,
            "inner_ms": 8,
            "session_exit_ms": 1,
            "sql_events": [],
            "ordered_rows_sha256": item["gold_id"]
            + item["space"]
            + ("changed" if different and sessions.arm == "driver" else ""),
        }

    monkeypatch.setattr(probe, "call", call)
    queries = [
        {"gold_id": gold, "space": space, "query": gold, "docs": [gold]}
        for gold in ["a", "b"]
        for space in ["narrative", "table"]
    ]
    ctx = SimpleNamespace(async_engine=lambda transaction_start: engine(transaction_start))
    if different:
        with pytest.raises(ValueError, match="ordered_result_changed"):
            await probe.probe(ctx, tmp_path, queries, comparison="transaction")
    else:
        result = await probe.probe(ctx, tmp_path, queries, comparison="transaction")
        assert result["samples"] == 24 and result["compared_queries"] == 4
        assert result["failed"] == 0 and len(result["summary"]) == 12
        assert [x[0] for x in calls[8:16]] == ["separate"] * 2 + ["driver"] * 4 + ["separate"] * 2
        assert [x[0] for x in calls[24:32]] == ["driver"] * 2 + ["separate"] * 4 + ["driver"] * 2
    assert disposed == ["separate", "driver"]


@pytest.mark.parametrize("fail", [False, True])
async def test_call_uses_actual_module_contract_and_keeps_session_exit_and_failures(
    monkeypatch, fail
):
    session = object()
    closed = []

    class SessionContext:
        async def __aenter__(self):
            return session

        async def __aexit__(self, *_args):
            closed.append(True)

    async def retrieve(actual_session, query, *, allowed_doc_ids, space):
        assert actual_session is session and query == "public query"
        assert allowed_doc_ids == frozenset([UUID(int=1)]) and space.value == "table"
        assert probe.SPACE.get() == "table" and probe.CURRENT.get() is not None
        if fail:
            raise RuntimeError("fixture-secret")
        return SimpleNamespace(
            returned=1,
            candidates=[SimpleNamespace(chunk_id=UUID(int=2), text="original", score=0.5)],
        )

    monkeypatch.setattr(probe, "retrieve_lexical_channel", retrieve)
    row = await probe.call(
        SessionContext,
        {"space": "table", "query": "public query", "docs": [str(UUID(int=1))], "gold_id": "a"},
    )
    assert closed == [True] and probe.SPACE.get() is None and probe.CURRENT.get() is None
    assert row["call_ms"] >= 0
    if fail:
        assert row["status"] == "failed" and row["error_type"] == "RuntimeError"
        assert "fixture-secret" not in str(row)
    else:
        assert row["status"] == "ok" and row["returned"] == 1
        assert row["call_ms"] >= row["inner_ms"] and row["session_exit_ms"] >= 0


async def test_restore_call_records_verified_modes_without_changing_the_timer(monkeypatch):
    class SessionContext:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            pass

    async def retrieve(_session, _query, *, allowed_doc_ids, space):
        assert allowed_doc_ids == frozenset([UUID(int=1)]) and space.value == "narrative"
        return probe.RestoreResult((), 0, "force_generic_plan", "force_generic_plan")

    monkeypatch.setattr(probe, "retrieve_restoring", retrieve)
    row = await probe.call(
        SessionContext,
        {"space": "narrative", "query": "public", "docs": [str(UUID(int=1))]},
        retrieve_fn=probe.retrieve_restoring,
    )
    assert row["status"] == "ok"
    assert row["previous_mode"] == row["restored_mode"] == "force_generic_plan"
    assert row["call_ms"] >= row["inner_ms"] and row["session_exit_ms"] >= 0


@pytest.mark.parametrize("comparison", ["native_once", "native_scope", "server", "table_filter"])
@pytest.mark.parametrize("different", [False, True])
async def test_native_comparison_uses_actual_callable_rotates_and_rejects_changed_results(
    tmp_path, monkeypatch, different, comparison
):
    disposed, engine_modes, calls = [], [], []
    engines = []
    for arm in ["production", comparison]:

        async def dispose(arm=arm):
            disposed.append(arm)

        engines.append(SimpleNamespace(arm=arm, dispose=dispose))

    def engine(*, transaction_start):
        engine_modes.append(transaction_start)
        return engines[len(engine_modes) - 1]

    monkeypatch.setattr(probe, "observe_sql", lambda _engine: nullcontext())
    monkeypatch.setattr(probe, "async_sessionmaker", lambda e, **_kwargs: e)

    expected_fn = {
        "native_once": probe.retrieve_native_once,
        "native_scope": probe.retrieve_scoped_native_once,
        "server": probe.retrieve_server_timed,
        "table_filter": probe.retrieve_table_absorbed,
    }[comparison]

    async def call(sessions, item, *, retrieve_fn=None):
        assert retrieve_fn is (
            expected_fn
            if sessions.arm == comparison
            else probe.retrieve_restoring
            if comparison == "table_filter"
            else None
        )
        calls.append(sessions.arm)
        return {
            **item,
            "status": "ok",
            "call_ms": 10,
            "inner_ms": 8,
            "session_exit_ms": 1,
            "sql_events": [],
            "ordered_rows_sha256": item["gold_id"]
            + item["space"]
            + ("changed" if different and sessions.arm == comparison else ""),
        }

    monkeypatch.setattr(probe, "call", call)
    queries = [
        {"gold_id": gold, "space": space, "query": gold, "docs": [gold]}
        for gold in ["a", "b"]
        for space in ["narrative", "table"]
    ]
    ctx = SimpleNamespace(async_engine=engine)
    if different:
        with pytest.raises(ValueError, match="ordered_result_changed"):
            await probe.probe(ctx, tmp_path, queries, comparison=comparison)
    else:
        result = await probe.probe(ctx, tmp_path, queries, comparison=comparison)
        assert result["samples"] == 24 and result["compared_queries"] == 4
        assert len(result["summary"]) == 12 and result["failed"] == 0
        assert calls[8:16] == ["production"] * 2 + [comparison] * 4 + ["production"] * 2
        assert calls[24:32] == [comparison] * 2 + ["production"] * 4 + [comparison] * 2
    assert engine_modes == ["separate", "separate"] and disposed == ["production", comparison]


async def test_unknown_comparison_cannot_create_a_database_pool(tmp_path):
    def create(**_kwargs):
        raise AssertionError("unexpected database access")

    queries = [
        {"gold_id": "a", "space": space, "query": "a", "docs": ["a"]}
        for space in ["narrative", "table"]
    ]
    with pytest.raises(ValueError, match="comparison_unknown"):
        await probe.probe(
            SimpleNamespace(async_engine=create), tmp_path, queries, comparison="invalid"
        )
