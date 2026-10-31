"""中断初始化必须复用已核对的计划，拒绝覆盖已有数据库或跨主机续做。"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import pdf_text_recovery_database as database


@pytest.mark.parametrize(
    "change", [{"database": "postgres"}, {"host": "different.invalid"}, {"port": 1111}]
)
def test_invalid_resume_plan_never_connects(tmp_path, monkeypatch, change):
    plan = {"database": "fintrace_pdf_123456abcdef", "host": "fixture.invalid", "port": 5432}
    plan.update(change)
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    monkeypatch.setattr(database, "PRIVATE", tmp_path)
    monkeypatch.setattr(
        database,
        "EnvSettings",
        lambda **kwargs: SimpleNamespace(
            database_url="postgresql+asyncpg://fixture:fixture@fixture.invalid:5432/postgres"
        ),
    )
    connection = Mock()
    monkeypatch.setattr(database.psycopg, "connect", connection)
    with pytest.raises((ValueError, RuntimeError)):
        database.prepare(tmp_path, resume_missing_plan=True)
    connection.assert_not_called()


def test_existing_planned_database_is_not_recreated(tmp_path, monkeypatch):
    plan = {"database": "fintrace_pdf_123456abcdef", "host": "fixture.invalid", "port": 5432}
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    monkeypatch.setattr(database, "PRIVATE", tmp_path)
    monkeypatch.setattr(
        database,
        "EnvSettings",
        lambda **kwargs: SimpleNamespace(
            database_url="postgresql+asyncpg://fixture:fixture@fixture.invalid:5432/postgres"
        ),
    )
    conn = Mock()
    conn.execute.return_value.fetchone.return_value = (1,)
    context = Mock()
    context.__enter__ = Mock(return_value=conn)
    context.__exit__ = Mock(return_value=False)
    monkeypatch.setattr(database.psycopg, "connect", Mock(return_value=context))
    with pytest.raises(RuntimeError, match="已存在"):
        database.prepare(tmp_path, resume_missing_plan=True)
    assert conn.execute.call_count == 1
    assert conn.execute.call_args.args == (
        "SELECT 1 FROM pg_database WHERE datname=%s",
        (plan["database"],),
    )
