"""附加服务器时钟保留生产结果、恢复凭据与失败，不能替换完整计时。"""

import math
import sys
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from sqlalchemy import create_engine, literal, select, text
from sqlalchemy.dialects.postgresql.asyncpg import dialect
from sqlalchemy.exc import DBAPIError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import p3_lexical_server_probe as probe
from scripts.p3_lexical_session_probe import stage_metrics
from scripts.p3_retrieval_trace import RetrievalTrace, activate

from app.rag.lexical import _build_restoring_stmt


def production_stmt():
    return _build_restoring_stmt(
        allowed_doc_ids=[UUID(int=1)], space=probe.EvidenceSpace.NARRATIVE, limit=40
    )


def test_clock_is_outside_materialized_production_topk_and_uses_strict_order():
    compiled = probe.server_timed_statement(production_stmt()).compile(dialect=dialect())
    sql = str(compiled)
    assert "server_observed_rows AS MATERIALIZED" in sql
    assert "clock_timestamp() - statement_timestamp()" in sql
    assert "LEFT OUTER JOIN LATERAL" in sql and "LIMIT" in sql
    assert "ORDER BY server_observed_rows.score DESC, server_observed_rows.chunk_id ASC" in sql
    doc_param = compiled.positiontup.index("docs") + 1
    type_param = compiled.positiontup.index("types") + 1
    assert f"chunks.doc_id = ANY(CAST(${doc_param} AS uuid[]))" in sql
    assert f"chunks.chunk_type = ANY(CAST(${type_param} AS varchar[]))" in sql
    assert compiled.params["docs"] == [UUID(int=1)]
    assert compiled.params["types"] == list(probe.EvidenceSpace.NARRATIVE.chunk_types)
    assert "set_config" in sql and "restored_mode" in sql
    with pytest.raises(ValueError, match="requires_restoring"):
        probe.server_timed_statement(select(literal(1)))


@pytest.mark.parametrize("empty", [False, True])
async def test_actual_sqlalchemy_frozen_result_preserves_fields_and_remains_readable(empty):
    engine = create_engine("sqlite://")
    try:
        with engine.connect() as conn:
            raw = conn.execute(
                select(
                    literal(None if empty else "id").label("chunk_id"),
                    literal(None if empty else "original").label("text"),
                    literal(None if empty else 0.25).label("score"),
                    literal("force_generic_plan").label("restored_mode"),
                    literal(3.5).label("server_observed_ms"),
                )
            )
            calls = []

            async def execute(stmt, params):
                calls.append((stmt, params))
                return raw

            trace = RetrievalTrace()
            event = {"stage": "server_retrieve_sql", "elapsed_ms": 9, "error_type": None}
            trace.events.append(event)
            with activate(trace):
                result = await probe.ServerTimedSession(SimpleNamespace(execute=execute)).execute(
                    production_stmt(), {"previous_mode": "force_generic_plan"}
                )
            rows = result.all()
            assert len(rows) == 1 and rows[0].restored_mode == "force_generic_plan"
            assert rows[0].chunk_id == (None if empty else "id")
            assert rows[0].text == (None if empty else "original")
            assert rows[0].score == (None if empty else 0.25)
            assert len(calls) == 1 and calls[0][1] == {"previous_mode": "force_generic_plan"}
            assert event["server_observed_ms"] == 3.5 and event["server_observed_rows"] == 1
    finally:
        engine.dispose()


@pytest.mark.parametrize("duration", [-1, math.inf, math.nan])
async def test_invalid_clocks_fail_explicitly_without_additional_sql(duration):
    calls = []

    async def execute(stmt, params):
        calls.append(stmt)
        row = SimpleNamespace(server_observed_ms=duration)
        return SimpleNamespace(freeze=lambda: lambda: SimpleNamespace(all=lambda: [row]))

    with pytest.raises(ValueError, match="clock_moved_backwards"):
        await probe.ServerTimedSession(SimpleNamespace(execute=execute)).execute(production_stmt())
    assert len(calls) == 1


async def test_nonselect_and_database_errors_are_forwarded_without_cleanup_sql():
    calls = []
    error = DBAPIError("fixture", {}, ValueError("fixture-secret"))

    async def execute(stmt, params):
        calls.append((stmt, params))
        raise error

    session = probe.ServerTimedSession(SimpleNamespace(execute=execute))
    statement = text("SELECT current_setting('plan_cache_mode')")
    with pytest.raises(DBAPIError) as caught:
        await session.execute(statement, {"query": "bound"})
    assert caught.value is error and calls == [(statement, {"query": "bound"})]


def test_remainder_quantile_is_computed_per_call_and_never_named_network_time():
    rows = [
        {"sql_events": [{"stage": "server", "elapsed_ms": total, "server_observed_ms": server}]}
        for total, server in [(100, 90), (110, 1), (120, 100)]
    ]
    metrics = stage_metrics(rows, "server")
    assert metrics["calls"] == metrics["server_observed_calls"] == 3
    assert metrics["p95_ms"] == 120 and metrics["server_observed_p95_ms"] == 100
    assert metrics["unobserved_remainder_p95_ms"] == 109


async def test_entry_calls_real_production_contract_with_only_a_session_adapter(monkeypatch):
    session, result = object(), object()

    async def retrieve(actual, query, **kwargs):
        assert isinstance(actual, probe.ServerTimedSession) and actual.session is session
        assert query == "public"
        assert kwargs == {
            "allowed_doc_ids": [UUID(int=1)],
            "space": probe.EvidenceSpace.TABLE,
            "limit": 7,
        }
        return result

    monkeypatch.setattr(probe, "retrieve_lexical_channel", retrieve)
    assert (
        await probe.retrieve_server_timed(
            session,
            "public",
            allowed_doc_ids=[UUID(int=1)],
            space=probe.EvidenceSpace.TABLE,
            limit=7,
        )
        is result
    )
