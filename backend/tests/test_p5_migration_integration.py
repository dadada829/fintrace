"""Frozen P5 migration roundtrip on an owned schema; refuses destructive downgrade."""

import importlib.util
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text

from app.config.settings import EnvSettings
from app.db.diligence_guards import TABLES
from app.db.models import Base

pytestmark = pytest.mark.integration


def test_frozen_migration_roundtrip_matches_current_business_models():
    path = Path(__file__).parents[1] / "migrations/versions/20261018_1200_p5_business.py"
    spec = importlib.util.spec_from_file_location("p5_migration", path)
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    schema = "p5_migration_" + uuid4().hex
    engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    try:
        with engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            connection.execute(text(f'SET LOCAL search_path TO "{schema}",public'))
            Base.metadata.create_all(
                connection,
                checkfirst=False,
                tables=[t for t in Base.metadata.sorted_tables if t.name not in TABLES],
            )
            ctx = MigrationContext.configure(connection)
            with Operations.context(ctx):
                migration.upgrade()
                ctx = MigrationContext.configure(
                    connection,
                    opts={
                        "target_metadata": Base.metadata,
                        "include_object": lambda obj, name, kind, reflected, compare_to: (
                            kind != "table" or name in TABLES
                        ),
                    },
                )
                assert compare_metadata(ctx, Base.metadata) == []
                with connection.begin_nested() as savepoint:
                    connection.execute(
                        text(
                            "INSERT INTO diligence_inputs (sha256,payload,byte_size,prepared_by) "
                            "VALUES (:sha,'{}',2,'downgrade-protection-test')"
                        ),
                        {"sha": "0" * 64},
                    )
                    with pytest.raises(RuntimeError, match="empty business storage"):
                        migration.downgrade()
                    savepoint.rollback()
                migration.downgrade()
                assert not set(TABLES) & set(inspect(connection).get_table_names(schema=schema))
                migration.upgrade()
                assert set(TABLES) <= set(inspect(connection).get_table_names(schema=schema))
    finally:
        with engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        engine.dispose()
