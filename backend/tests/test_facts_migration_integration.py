"""在事务内临时 schema 验证迁移双向执行，结束 rollback，不降级开发库。"""

import importlib.util
import uuid
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text

from app.config.settings import EnvSettings

pytestmark = pytest.mark.integration


def test_partial_unique_upgrade_and_downgrade_in_isolated_schema():
    path = (
        Path(__file__).parents[1]
        / "migrations/versions/20260923_2030_a3f1c0de5b27_p2_f03_facts_partial_unique.py"
    )
    spec = importlib.util.spec_from_file_location("facts_partial_unique", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    schema = "p2_migration_" + uuid.uuid4().hex
    engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    try:
        with engine.connect() as connection, connection.begin() as transaction:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
            connection.execute(
                text("""
                CREATE TABLE facts (
                    entity_id uuid, metric_code text, period_end date, scope text,
                    unit text, scale integer, superseded_by uuid,
                    CONSTRAINT uq_facts_identity UNIQUE
                    (entity_id, metric_code, period_end, scope, unit, scale)
                )
            """)
            )
            with Operations.context(MigrationContext.configure(connection)):
                module.upgrade()
                definition = connection.execute(
                    text("""
                    SELECT indexdef FROM pg_indexes
                    WHERE schemaname = :schema AND indexname = 'uq_facts_identity'
                """),
                    {"schema": schema},
                ).scalar_one()
                assert "WHERE (superseded_by IS NULL)" in definition
                module.downgrade()
                assert (
                    connection.execute(
                        text("""
                    SELECT count(*) FROM pg_constraint c JOIN pg_namespace n ON c.connamespace=n.oid
                    WHERE n.nspname=:schema AND c.conname='uq_facts_identity' AND c.contype='u'
                """),
                        {"schema": schema},
                    ).scalar_one()
                    == 1
                )
            transaction.rollback()
    finally:
        engine.dispose()
