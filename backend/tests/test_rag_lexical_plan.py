"""词法计划退化的回归：重复预备查询、设置恢复和失败传播（不连库）。"""

from __future__ import annotations

import asyncio
import uuid
from types import SimpleNamespace

import pytest
from sqlalchemy import Select
from sqlalchemy.exc import DBAPIError

from app.rag.lexical import retrieve_lexical_channel
from app.rag.vector import EvidenceSpace
from tests.test_rag_lexical import tsquery_binary

DOC = uuid.UUID(int=1)
CHUNK = uuid.UUID(int=2)


class PlanSession:
    """模拟已复现的第六次转 generic，记录每次查询实际见到的设置。"""

    def __init__(
        self,
        mode="auto",
        error=None,
        restore_error=None,
        prepared="'regulatory' & '2025' | 'regulatory'",
        binary=tsquery_binary("regulatory", "2025", "regulatory"),
    ):
        self.prepared = prepared
        self.binary = binary
        self.mode = mode
        self.error = error
        self.restore_error = restore_error
        self.calls = []
        self.plans = []
        self.previous_modes = []
        self.rows = [SimpleNamespace(chunk_id=CHUNK, text="actual source", score=0.25)]

    async def execute(self, stmt, params=None):
        self.calls.append((stmt, params))
        if isinstance(stmt, Select):
            custom = self.mode == "force_custom_plan" or (
                self.mode == "auto" and len(self.plans) < 5
            )
            self.plans.append("custom" if custom else "generic")
            if self.error is not None:
                raise self.error
            assert params["previous_mode"] == self.previous_modes[-1]
            parameters = {k: v for k, v in params.items() if k != "previous_mode"}
            assert parameters == {
                "prepared_tsquery": "'regulatory'",
                "terms": ["2025", "regulatory"],
            }
            if self.restore_error is not None:
                raise self.restore_error
            self.mode = params["previous_mode"]
            for row in self.rows:
                row.restored_mode = self.mode
            return SimpleNamespace(all=lambda: self.rows)
        sql = str(stmt)
        assert "set_config('plan_cache_mode'" in sql
        assert ", true)" in sql  # 只能事务局部设置，不能污染池内连接。
        if "current_setting" in sql:
            assert "MATERIALIZED" in sql and "current_setting('plan_cache_mode')" in sql
            previous = self.mode
            self.previous_modes.append(previous)
            self.mode = "force_custom_plan"
            if params is None:
                return SimpleNamespace(scalar_one=lambda: previous)
            assert params == {"query": "regulatory jurisdictions 2025"}
            assert "CAST(" in sql and "plainto_tsquery" in sql
            return SimpleNamespace(
                one=lambda: (previous, "force_custom_plan", self.prepared, self.binary)
            )
        if self.restore_error is not None:
            raise self.restore_error
        self.mode = params["previous_mode"]
        return SimpleNamespace()


async def retrieve(session, space=EvidenceSpace.NARRATIVE):
    return await retrieve_lexical_channel(
        session,
        "regulatory jurisdictions 2025",
        allowed_doc_ids={DOC},
        space=space,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["auto", "force_generic_plan", "force_custom_plan"])
@pytest.mark.parametrize("space", list(EvidenceSpace))
async def test_eight_repetitions_never_switch_to_generic_and_restore_caller_setting(mode, space):
    session = PlanSession(mode)
    results = [await retrieve(session, space) for _ in range(8)]
    assert session.plans == ["custom"] * 8
    assert session.previous_modes == [mode] * 8
    assert session.mode == mode
    assert all(result == results[0] for result in results)
    assert results[0].candidates[0].chunk_id == CHUNK
    assert results[0].candidates[0].score == 0.25


@pytest.mark.asyncio
@pytest.mark.parametrize("space", list(EvidenceSpace))
async def test_python_error_restores_setting_and_preserves_error(space):
    error = RuntimeError("row adaptation failed")
    session = PlanSession(error=error)
    with pytest.raises(RuntimeError) as caught:
        await retrieve(session, space)
    assert caught.value is error
    assert session.mode == "auto"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error", [DBAPIError("query", {}, ValueError("SQL error")), asyncio.CancelledError()]
)
@pytest.mark.parametrize("space", list(EvidenceSpace))
async def test_database_failure_or_cancel_does_not_issue_sql_in_broken_transaction(error, space):
    session = PlanSession(error=error)
    with pytest.raises(type(error)) as caught:
        await retrieve(session, space)
    assert caught.value is error
    assert len(session.calls) == 2  # 由调用方事务结束/驱动断连恢复 LOCAL 设置。


@pytest.mark.asyncio
@pytest.mark.parametrize("space", list(EvidenceSpace))
async def test_cleanup_error_does_not_hide_query_error_and_is_logged(caplog, space):
    error = RuntimeError("row adaptation failed")
    session = PlanSession(error=error, restore_error=RuntimeError("restore failed"))
    with pytest.raises(RuntimeError) as caught:
        await retrieve(session, space)
    assert caught.value is error
    assert "lexical_plan_restore_failed" in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize("space", list(EvidenceSpace))
async def test_restore_failure_after_success_is_not_reported_as_success(space):
    session = PlanSession(restore_error=RuntimeError("restore failed"))
    with pytest.raises(RuntimeError, match="restore failed"):
        await retrieve(session, space)


@pytest.mark.asyncio
@pytest.mark.parametrize("space", list(EvidenceSpace))
async def test_invalid_doc_scope_does_not_change_plan_setting(space):
    session = PlanSession()
    with pytest.raises(ValueError, match="allowed_doc_ids"):
        await retrieve_lexical_channel(session, "scope", allowed_doc_ids=set(), space=space)
    assert session.calls == []


@pytest.mark.asyncio
async def test_preparation_and_setting_share_one_roundtrip_and_use_equivalent_filter():
    session = PlanSession()
    await retrieve(session, EvidenceSpace.TABLE)
    assert len(session.calls) == 2
    sql = str(session.calls[1][0])
    assert "chunks.content_tsv @@ CAST(:prepared_tsquery AS tsquery)" in sql
    assert "ts_rank" not in sql and "fts.bm25_stats_v1" in sql
    assert "document.chunk_id = ANY (ARRAY(SELECT chunk_id FROM matched))" in sql
    assert "ORDER BY scores.score DESC NULLS FIRST, matched.chunk_id ASC" in sql
    assert session.calls[0][1] == {"query": "regulatory jurisdictions 2025"}
    assert session.calls[1][1] == {
        "previous_mode": "auto",
        "prepared_tsquery": "'regulatory'",
        "terms": ["2025", "regulatory"],
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("space", list(EvidenceSpace))
async def test_invalid_database_preparation_restores_setting_before_raising(space):
    session = PlanSession(prepared=None)
    with pytest.raises(TypeError, match="candidate_tsquery"):
        await retrieve(session, space)
    assert session.mode == "auto"
    assert len(session.calls) == 2 and session.plans == []


@pytest.mark.asyncio
@pytest.mark.parametrize("space", list(EvidenceSpace))
async def test_both_spaces_absorb_filter_but_retain_numeric_score_operand(space):
    session = PlanSession()
    await retrieve(session, space)
    assert len(session.calls) == 2
    assert session.calls[0][1] == {"query": "regulatory jurisdictions 2025"}
    assert session.calls[1][1] == {
        "previous_mode": "auto",
        "prepared_tsquery": "'regulatory'",
        "terms": ["2025", "regulatory"],
    }
    assert " || " in str(session.calls[0][0]) and "replace(plainto_tsquery" in str(
        session.calls[0][0]
    )
    assert "chunks.content_tsv @@ CAST(:prepared_tsquery AS tsquery)" in str(session.calls[1][0])


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["auto", "force_generic_plan", "force_custom_plan"])
async def test_table_preparation_restores_all_caller_modes(mode):
    session = PlanSession(mode)
    await retrieve(session, EvidenceSpace.TABLE)
    assert session.plans == ["custom"] and session.mode == mode


@pytest.mark.asyncio
async def test_unsupported_native_nodes_restore_setting_and_fail():
    session = PlanSession(binary=b"\0\0\0\1\x02\x01")
    with pytest.raises(ValueError, match="operator_not_registered"):
        await retrieve(session)
    assert len(session.calls) == 2 and session.plans == []
    assert session.mode == "auto"


@pytest.mark.asyncio
async def test_matched_chunk_without_statistics_fails_after_restoration():
    session = PlanSession()
    session.rows[0].score = None
    with pytest.raises(ValueError, match="bm25_stats_or_positions_unavailable"):
        await retrieve(session)
    assert len(session.calls) == 2 and session.mode == "auto"
