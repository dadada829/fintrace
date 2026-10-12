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

DOC = uuid.UUID(int=1)
CHUNK = uuid.UUID(int=2)


class PlanSession:
    """模拟已复现的第六次转 generic，记录每次查询实际见到的设置。"""

    def __init__(self, mode="auto", error=None, restore_error=None):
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
            assert params == {"query": "regulatory jurisdictions 2025"}
            return SimpleNamespace(all=lambda: self.rows)
        sql = str(stmt)
        assert "set_config('plan_cache_mode'" in sql
        assert ", true)" in sql  # 只能事务局部设置，不能污染池内连接。
        if params is None:
            assert "MATERIALIZED" in sql and "current_setting('plan_cache_mode')" in sql
            previous = self.mode
            self.previous_modes.append(previous)
            self.mode = "force_custom_plan"
            return SimpleNamespace(scalar_one=lambda: previous)
        if self.restore_error is not None:
            raise self.restore_error
        self.mode = params["previous_mode"]
        return SimpleNamespace()


async def retrieve(session):
    return await retrieve_lexical_channel(
        session,
        "regulatory jurisdictions 2025",
        allowed_doc_ids={DOC},
        space=EvidenceSpace.NARRATIVE,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["auto", "force_generic_plan", "force_custom_plan"])
async def test_eight_repetitions_never_switch_to_generic_and_restore_caller_setting(mode):
    session = PlanSession(mode)
    results = [await retrieve(session) for _ in range(8)]
    assert session.plans == ["custom"] * 8
    assert session.previous_modes == [mode] * 8
    assert session.mode == mode
    assert all(result == results[0] for result in results)
    assert results[0].candidates[0].chunk_id == CHUNK
    assert results[0].candidates[0].score == 0.25


@pytest.mark.asyncio
async def test_python_error_restores_setting_and_preserves_error():
    error = RuntimeError("row adaptation failed")
    session = PlanSession(error=error)
    with pytest.raises(RuntimeError) as caught:
        await retrieve(session)
    assert caught.value is error
    assert session.mode == "auto"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error", [DBAPIError("query", {}, ValueError("SQL error")), asyncio.CancelledError()]
)
async def test_database_failure_or_cancel_does_not_issue_sql_in_broken_transaction(error):
    session = PlanSession(error=error)
    with pytest.raises(type(error)) as caught:
        await retrieve(session)
    assert caught.value is error
    assert len(session.calls) == 2  # 由调用方事务结束/驱动断连恢复 LOCAL 设置。


@pytest.mark.asyncio
async def test_cleanup_error_does_not_hide_query_error_and_is_logged(caplog):
    error = RuntimeError("row adaptation failed")
    session = PlanSession(error=error, restore_error=RuntimeError("restore failed"))
    with pytest.raises(RuntimeError) as caught:
        await retrieve(session)
    assert caught.value is error
    assert "lexical_plan_restore_failed" in caplog.text


@pytest.mark.asyncio
async def test_restore_failure_after_success_is_not_reported_as_success():
    session = PlanSession(restore_error=RuntimeError("restore failed"))
    with pytest.raises(RuntimeError, match="restore failed"):
        await retrieve(session)


@pytest.mark.asyncio
async def test_invalid_doc_scope_does_not_change_plan_setting():
    session = PlanSession()
    with pytest.raises(ValueError, match="allowed_doc_ids"):
        await retrieve_lexical_channel(
            session, "scope", allowed_doc_ids=set(), space=EvidenceSpace.TABLE
        )
    assert session.calls == []
