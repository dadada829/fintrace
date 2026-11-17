"""准备领域迁移须与 ORM 命名约定保持一致。"""

from __future__ import annotations

import importlib.util
import re
from io import StringIO
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations

from app.db.models.preparation import (
    Preparation,
    PreparationEvent,
    PreparationLaunch,
    PreparationRevision,
)


def test_migration_constraint_names_match_orm_metadata() -> None:
    migration_path = Path(__file__).resolve().parents[1] / "migrations/versions"
    migration_path /= "20261116_1200_preparations.py"
    spec = importlib.util.spec_from_file_location("preparation_migration", migration_path)
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    output = StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql",
        opts={"as_sql": True, "output_buffer": output},
    )
    with Operations.context(context):
        migration.upgrade()

    compiled_names = set(re.findall(r"CONSTRAINT ([a-zA-Z0-9_]+)", output.getvalue()))
    models = (Preparation, PreparationRevision, PreparationEvent, PreparationLaunch)
    expected_names = {
        constraint.name
        for model in models
        for constraint in model.__table__.constraints
        if constraint.name is not None
    }
    assert expected_names <= compiled_names
    assert all(len(name) <= 63 for name in expected_names)
