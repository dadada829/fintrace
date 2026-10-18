"""仅在随机 schema 执行 P4-A→B 迁移往返，并对照当前 ORM；不运行 P3 迁移。"""

import importlib.util
import uuid
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text

from app.config.settings import EnvSettings
from app.db.models import Base

pytestmark = pytest.mark.integration
VERSIONS = Path(__file__).parents[1] / "migrations/versions"


def migration(name):
    spec = importlib.util.spec_from_file_location("p4_migration_" + name, VERSIONS / name)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_p4b_migration_roundtrip_and_schema_matches_orm():
    schema = "p4b_migration_" + uuid.uuid4().hex
    engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    kernel = migration("20261012_1120_p4_runs_kernel.py")
    finite = migration("20261013_1330_p4_ledger_finite.py")
    workflow = migration("20261016_1900_p4b_native_workflow.py")
    expected = {
        "runs",
        "run_steps",
        "run_events",
        "budget_ledger",
        "run_workflows",
        "run_plan_revisions",
        "run_states",
        "prompt_templates",
    }
    try:
        with engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            connection.execute(text(f'SET LOCAL search_path TO "{schema}",public'))
            context = MigrationContext.configure(
                connection, opts={"target_metadata": Base.metadata}
            )
            with Operations.context(context):
                kernel.upgrade()
                finite.upgrade()
                workflow.upgrade()
                assert set(inspect(connection).get_table_names(schema=schema)) == expected
                context = MigrationContext.configure(
                    connection,
                    opts={
                        "target_metadata": Base.metadata,
                        "include_object": lambda obj, name, kind, reflected, compare_to: (
                            kind != "table" or name in expected
                        ),
                    },
                )
                assert compare_metadata(context, Base.metadata) == []
                # 验证降级保护确实触发；保存点回滚夹具数据，不绕过不可变触发器删除历史。
                with connection.begin_nested() as savepoint:
                    connection.execute(
                        text(
                            "INSERT INTO prompt_templates "
                            "(template_id,version,content,content_sha256,variables,active) "
                            "VALUES ('custom-fixture',1,'fixture',:digest,'[]'::jsonb,false)"
                        ),
                        {"digest": "0" * 64},
                    )
                    with pytest.raises(RuntimeError, match="自定义模板"):
                        workflow.downgrade()
                    savepoint.rollback()
                with connection.begin_nested() as savepoint:
                    connection.execute(
                        text(
                            "INSERT INTO runs (run_id,kind,goal,execution_config,budget_limits) "
                            "VALUES (:run,'due_diligence','{}'::jsonb,"
                            '\'{"action_registry_version":"fixture"}\'::jsonb,'
                            '\'{"tokens":"0","tool_calls":"0","replans":"0"}\'::jsonb)'
                        ),
                        {"run": uuid.uuid4()},
                    )
                    with pytest.raises(RuntimeError, match="尽调运行数据"):
                        workflow.downgrade()
                    savepoint.rollback()
                workflow.downgrade()
                assert set(inspect(connection).get_table_names(schema=schema)) == expected - {
                    "run_workflows",
                    "run_plan_revisions",
                    "run_states",
                    "prompt_templates",
                }
                workflow.upgrade()
                assert set(inspect(connection).get_table_names(schema=schema)) == expected
    finally:
        with engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        engine.dispose()
