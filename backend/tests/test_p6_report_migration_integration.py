"""仅在 p6_factory 自有随机 schema 内验证冻结迁移的升级/空库降级。"""

import importlib.util
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text

pytestmark = pytest.mark.integration


async def test_report_migration_roundtrip_on_owned_schema(p6_factory):
    path = Path(__file__).parents[1] / "migrations/versions/20261022_1200_report_export.py"
    spec = importlib.util.spec_from_file_location("report_export_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    async with p6_factory() as session:
        connection = await session.connection()

        def migrate(conn):
            schema = conn.scalar(text("SELECT current_schema()"))
            assert schema.startswith("p6_test_") and schema != "public"
            tables = (
                "report_call_bindings",
                "report_signoffs",
                "report_grants",
                "report_authorities",
            )
            conn.execute(
                text(
                    "ALTER TABLE report_authorities DROP CONSTRAINT fk_report_authorities_decision"
                )
            )
            for table in tables:
                conn.execute(text(f'DROP TABLE "{table}"'))
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade()
                for table in tables:
                    assert inspect(conn).has_table(table, schema=schema)
                module.downgrade()
                assert all(not inspect(conn).has_table(t, schema=schema) for t in tables)
                module.upgrade()
            assert len(inspect(conn).get_foreign_keys("report_call_bindings", schema=schema)) == 3

        await connection.run_sync(migrate)
        await session.commit()
