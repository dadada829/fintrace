"""提交回执异常不能覆盖数据库已有成功/待确认状态；运行中错误仍留痕。"""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.facts.production import FactProductionRuntime


class SessionContext:
    def __init__(self, session):
        self.session = session

    async def __aenter__(self):
        return self.session

    async def __aexit__(self, *args):
        return False


@pytest.mark.parametrize("status", ["succeeded", "awaiting_entity", "failed", "running"])
async def test_exception_only_marks_current_running_job_failed(monkeypatch, status):
    job_id, doc_id = uuid.uuid4(), uuid.uuid4()
    job = SimpleNamespace(status=status, owner_token=None)
    owner = SimpleNamespace(scalar=AsyncMock(return_value=True), execute=AsyncMock())
    session = SimpleNamespace(get=AsyncMock(return_value=job), commit=AsyncMock())
    factory = Mock(side_effect=[SessionContext(owner), SessionContext(session)])
    monkeypatch.setattr(
        "app.facts.production.get_job",
        AsyncMock(return_value=SimpleNamespace(doc_id=doc_id, status="pending")),
    )
    event = Mock()
    monkeypatch.setattr("app.facts.production._event", event)
    runtime = FactProductionRuntime(factory)

    async def lose_ack(_job_id, token):
        job.owner_token = token
        raise ConnectionError("injected_after_commit_or_during_execution")

    monkeypatch.setattr(runtime, "_execute", lose_ack)
    await runtime.run(job_id)
    if status == "running":
        assert job.status == "failed"
        session.commit.assert_awaited_once()
        event.assert_called_once()
    else:
        assert job.status == status
        session.commit.assert_not_awaited()
        event.assert_not_called()
    owner.execute.assert_awaited_once()
