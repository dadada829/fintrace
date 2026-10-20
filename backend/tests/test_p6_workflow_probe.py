"""独立进程探针必须在连接数据库之前拒绝非自有 schema。"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from scripts import p6_workflow_probe as probe


@pytest.mark.parametrize(
    "schema",
    ["public", "p6_test_abc", "p6_test_" + "a" * 32 + ",public", "p5_test_" + "b" * 32],
)
async def test_probe_rejects_other_schema_without_opening_database(monkeypatch, schema):
    def forbidden(*args, **kwargs):
        raise AssertionError("无权访问的 schema 不得创建数据库连接")

    monkeypatch.setattr(probe, "create_async_engine", forbidden)
    with pytest.raises(ValueError, match="仅接受 P6 随机测试 schema"):
        await probe.execute(SimpleNamespace(schema=schema))


@pytest.mark.parametrize("missing", ["schema", "tables"])
async def test_incomplete_owned_schema_is_rejected_before_business_lookup(missing):
    schema = "p6_test_" + "c" * 32
    session = MagicMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    session.scalar = AsyncMock(return_value="public" if missing == "schema" else schema)
    session.execute = AsyncMock(return_value=MagicMock())
    session.execute.return_value.scalars.return_value = []
    with pytest.raises(ValueError, match="schema"):
        await probe.require_owned_schema(lambda: session, schema)
    assert session.execute.await_count == (0 if missing == "schema" else 1)
