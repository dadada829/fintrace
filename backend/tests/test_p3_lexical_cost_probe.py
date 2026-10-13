"""词法成本对照的参数边界、失败计时和真实公开输入覆盖。"""

from __future__ import annotations

import asyncio
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.dialects import postgresql

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import p3_lexical_cost_probe as probe

ITEM = {"query": "profit ' | ! 2025", "space": "table", "docs": [str(UUID(int=1))]}


@pytest.mark.parametrize("arm", ["bound_auto", "bound_custom"])
async def test_database_generated_tsquery_is_bound_without_interpolation(arm):
    calls = []
    generated = "'profit' | '2025'"

    async def execute(stmt, params):
        calls.append((str(stmt), params))
        return SimpleNamespace(scalar_one=lambda: generated)

    stmt, params = await probe.experimental_statement(SimpleNamespace(execute=execute), ITEM, arm)
    compiled = stmt.params(**params).compile(dialect=postgresql.dialect())
    assert len(calls) == 1
    assert calls[0][1] == {"query": ITEM["query"]}
    assert "plainto_tsquery('public.jiebacfg'" in calls[0][0]
    assert "fts.ft_norm_numbers_v1(:query)" in calls[0][0]
    assert "profit" not in str(compiled)
    assert "plainto_tsquery" not in str(compiled)
    assert params == {"prepared_tsquery": generated}
    assert "CAST(%(prepared_tsquery)s AS tsquery)" in str(compiled)
    assert compiled.params["doc_id_1"] == [UUID(int=1)]
    assert "chunks.chunk_id ASC" in str(compiled)
    assert compiled.params["param_1"] == 30


async def test_scalar_variant_keeps_query_parameter_and_both_scoped_filters():
    stmt, params = await probe.experimental_statement(None, ITEM, "scalar_auto")
    compiled = stmt.params(**params).compile(dialect=postgresql.dialect())
    assert params == {"query": ITEM["query"]}
    assert "@@ (SELECT" in str(compiled)
    assert "chunks.doc_id IN" in str(compiled)
    assert "chunks.chunk_type IN" in str(compiled)
    assert "profit" not in str(compiled)


@pytest.mark.parametrize("error", [RuntimeError("query failed"), asyncio.CancelledError()])
async def test_failed_or_cancelled_stage_is_timed_and_original_error_propagates(error):
    async def execute(*args):
        raise error

    session = probe.TimedSession(SimpleNamespace(execute=execute))
    with pytest.raises(type(error)) as caught:
        await session.execute(text("SELECT 1"))
    assert caught.value is error
    assert len(session.stages) == 1
    assert session.stages[0]["elapsed_ms"] >= 0


def test_schedule_covers_each_input_eight_repetitions_and_full_mixed_set():
    queries = [
        {"space": space, "historical_ms": index, "gold_id": str(index)}
        for space in ("narrative", "table")
        for index in range(42)
    ]
    repeated, mixed = probe.schedules(queries)
    assert repeated[0] == "repeated" and len(repeated[1]) == 96
    assert mixed == ("mixed", queries)
    assert repeated[1][0]["gold_id"] == "41"
    assert repeated[1][:8] == [queries[41]] * 8


@pytest.mark.parametrize("query", ["", "!? "])
async def test_empty_query_cannot_enter_experimental_sql(query):
    with pytest.raises(ValueError, match="diagnostic_requires_nonempty_query"):
        await probe.experimental_statement(None, {**ITEM, "query": query}, "bound_auto")


async def test_unknown_arm_rejected_before_execution():
    with pytest.raises(ValueError, match="unknown_experiment_arm"):
        await probe.experimental_statement(None, ITEM, "unregistered")


def test_actual_source_archive_uses_code_whitelist_and_preserves_hashes(tmp_path):
    index = probe.archive_source(tmp_path)
    paths = {row["path"] for row in index}
    assert "backend/config.yaml" in paths
    assert "scripts/p3_lexical_cost_probe.py" in paths
    assert "backend/app/rag/lexical.py" in paths
    assert all(
        ".env" not in name and "/var/" not in name and "/.ssh/" not in name for name in paths
    )
    with zipfile.ZipFile(tmp_path / "source.zip") as archive:
        assert set(archive.namelist()) == paths
        for row in index:
            assert probe.content_sha256(archive.read(row["path"])) == row["sha256"]
    with pytest.raises(FileExistsError):
        probe.archive_source(tmp_path)


@pytest.mark.parametrize("arm", ["late_custom", "bound_late_custom"])
async def test_late_text_is_joined_only_after_original_scoped_rank_limit(arm):
    calls = []

    async def execute(stmt, params):
        calls.append(params)
        return SimpleNamespace(scalar_one=lambda: "'profit' | '2025'")

    stmt, params = await probe.experimental_statement(SimpleNamespace(execute=execute), ITEM, arm)
    compiled = stmt.params(**params).compile(dialect=postgresql.dialect())
    sql = str(compiled)
    inner = sql.split("FROM (SELECT", 1)[1].split(") AS ranked", 1)[0]
    assert "chunks.text" not in inner
    assert "chunks.doc_id IN" in inner and "chunks.chunk_type IN" in inner
    assert "ts_rank" in inner and "ORDER BY score DESC, chunks.chunk_id ASC" in inner
    assert "LIMIT" in inner and compiled.params["param_1"] == 30
    assert "JOIN chunks ON chunks.chunk_id = ranked.chunk_id" in sql
    assert sql.endswith("ORDER BY ranked.score DESC, ranked.chunk_id ASC")
    assert len(calls) == (1 if arm == "bound_late_custom" else 0)


async def test_late_text_variant_restores_original_mode_when_rows_fail():
    calls = []

    def fail_rows():
        raise RuntimeError("cannot adapt rows")

    async def execute(stmt, params=None):
        calls.append((str(stmt), params))
        if "current_setting" in str(stmt):
            return SimpleNamespace(scalar_one=lambda: "force_generic_plan")
        if "set_config" in str(stmt):
            return SimpleNamespace()
        return SimpleNamespace(all=fail_rows)

    session = probe.TimedSession(SimpleNamespace(execute=execute))
    with pytest.raises(RuntimeError, match="cannot adapt rows"):
        await probe.query_rows(session, ITEM, "late_custom")
    assert calls[-1][1] == {"previous_mode": "force_generic_plan"}
    assert [row["stage"] for row in session.stages] == [
        "enter_custom",
        "retrieve_sql",
        "restore_plan",
    ]
