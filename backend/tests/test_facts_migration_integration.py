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


def test_p2_new_migrations_roundtrip_and_period_identity_in_isolated_schema():
    paths = [
        "20260928_2230_b7d2a023f941_fact_authority.py",
        "20260928_2330_c8e3b034a052_fact_period_identity.py",
        "20260928_2340_d9f4c045b163_xbrl_period_identity.py",
    ]
    modules = []
    for index, filename in enumerate(paths):
        path = Path(__file__).parents[1] / "migrations/versions" / filename
        spec = importlib.util.spec_from_file_location(f"p2_new_{index}", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        modules.append(module)
    engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    schema = "p2_migration_" + uuid.uuid4().hex
    try:
        with engine.connect() as connection, connection.begin() as transaction:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
            connection.execute(
                text("""
            CREATE TABLE facts (
                entity_id uuid, metric_code text, period_end date, scope text, unit text,
                scale integer, period_type text, period_start date, currency text,
                superseded_by uuid
            );
            CREATE UNIQUE INDEX uq_facts_identity ON facts (
                entity_id, metric_code, period_end, scope, unit, scale
            )
            WHERE superseded_by IS NULL;
            CREATE TABLE xbrl_facts (entity_id uuid, concept text, period_end date,
                period_start date, unit text, scale integer, currency text,
                CONSTRAINT uq_xbrl_facts_identity UNIQUE(
                    entity_id, concept, period_end, unit, scale
                ));
            """)
            )
            with Operations.context(MigrationContext.configure(connection)):
                for module in modules:
                    module.upgrade()
                definition = connection.execute(
                    text(
                        "SELECT indexdef FROM pg_indexes "
                        "WHERE schemaname=:schema AND indexname='uq_facts_identity'"
                    ),
                    {"schema": schema},
                ).scalar_one()
                assert (
                    "NULLS NOT DISTINCT" in definition
                    and "period_start" in definition
                    and "currency" in definition
                )
                for module in reversed(modules):
                    module.downgrade()
                columns = (
                    connection.execute(
                        text(
                            "SELECT column_name FROM information_schema.columns "
                            "WHERE table_schema=:schema AND table_name='facts'"
                        ),
                        {"schema": schema},
                    )
                    .scalars()
                    .all()
                )
                assert "source_authority" not in columns
            transaction.rollback()
    finally:
        engine.dispose()
