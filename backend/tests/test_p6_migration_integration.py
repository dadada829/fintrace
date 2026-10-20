"""P6 迁移与数据库级 append-only 审计约束（真实 PostgreSQL）。"""

from __future__ import annotations

import importlib.util
import uuid
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import InternalError, ProgrammingError

from app.config.settings import EnvSettings
from app.db.models import Base

pytestmark = pytest.mark.integration
VERSIONS = Path(__file__).parents[1] / "migrations/versions"
GOVERNANCE_TABLES = {
    "governance_principals",
    "governance_requests",
    "tool_calls",
    "approvals",
    "approval_grants",
    "run_denials",
    "governance_effects",
    "governance_resources",
    "governance_resource_pins",
    "governance_reconciliations",
    "audit_logs",
    "audit_heads",
    "audit_anchor_jobs",
}


def migration(name):
    spec = importlib.util.spec_from_file_location("p6_migration_" + name, VERSIONS / name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _upgrade_all(connection) -> None:
    context = MigrationContext.configure(connection, opts={"target_metadata": Base.metadata})
    with Operations.context(context):
        migration("20261012_1120_p4_runs_kernel.py").upgrade()
        migration("20261013_1330_p4_ledger_finite.py").upgrade()
        migration("20261016_1900_p4b_native_workflow.py").upgrade()
        migration("20261018_1200_p5_business.py").upgrade()
        migration("20261019_1200_p6_governance.py").upgrade()
        migration("20261019_1800_p6_audit_identity.py").upgrade()
        migration("20261020_1930_p6_workflow_tools.py").upgrade()


def test_p6_migration_matches_orm_and_guards_audit() -> None:
    schema = "p6_migration_" + uuid.uuid4().hex
    engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    expected = {
        "runs",
        "run_steps",
        "run_events",
        "budget_ledger",
        "run_workflows",
        "run_plan_revisions",
        "run_states",
        "prompt_templates",
        "diligence_inputs",
        "citations",
        "diligence_create_requests",
        "hypotheses",
        "diligence_artifacts",
        "evidence",
        "findings",
        "diligence_bindings",
        "diligence_publications",
        "evidence_citations",
        "finding_citations",
        *GOVERNANCE_TABLES,
    }
    try:
        with engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            connection.execute(text(f'SET LOCAL search_path TO "{schema}",public'))
            _upgrade_all(connection)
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

            # 直接 INSERT/UPDATE/DELETE 历史都被触发器拒绝；只能经追加函数。
            insert_sql = (
                "INSERT INTO audit_logs(chain_id,seq,event_type,payload,prev_hash,hash,"
                "canonicalization_version) VALUES ('governance',99,'forged','{}'::jsonb,"
                "repeat('0',64),repeat('0',64),'audit-canon-v1')"
            )
            with pytest.raises((InternalError, ProgrammingError)), connection.begin_nested():
                connection.execute(text(insert_sql))
            connection.execute(text("SELECT ft_audit_genesis('governance')"))
            row = connection.execute(
                text(
                    "SELECT out_seq, out_hash FROM ft_audit_append("
                    "'governance','probe',NULL,NULL,NULL,NULL,"
                    "CAST('{\"a\": 1}' AS jsonb),'audit-canon-v1')"
                )
            ).one()
            assert row[0] == 1
            payload = connection.execute(
                text("SELECT payload FROM audit_logs WHERE chain_id='governance' AND seq=1")
            ).scalar_one()
            assert payload["_audit_context"] == {
                "principal_id": None,
                "run_id": None,
                "call_id": None,
                "approval_id": None,
            }
            update_payload = (
                "UPDATE audit_logs SET payload = '{\"b\": 2}'::jsonb "
                "WHERE chain_id='governance' AND seq=1"
            )
            with pytest.raises((InternalError, ProgrammingError)), connection.begin_nested():
                connection.execute(text(update_payload))
            with pytest.raises((InternalError, ProgrammingError)), connection.begin_nested():
                connection.execute(
                    text("DELETE FROM audit_logs WHERE chain_id='governance' AND seq=1")
                )
            anchor_advance = (
                "UPDATE audit_heads SET anchored_seq = 1, anchored_hash = repeat('a',64) "
                "WHERE chain_id='governance'"
            )
            with pytest.raises((InternalError, ProgrammingError)), connection.begin_nested():
                connection.execute(text(anchor_advance))
            connection.execute(text("SELECT set_config('fintrace.anchor_internal','on',true)"))
            connection.execute(text(anchor_advance))

            # 有治理数据时降级必须拒绝；清空治理表后才允许往返。
            def migration_ops():
                context = MigrationContext.configure(
                    connection, opts={"target_metadata": Base.metadata}
                )
                return Operations.context(context)

            with (
                pytest.raises(RuntimeError, match="empty governance storage"),
                connection.begin_nested(),
                migration_ops(),
            ):
                migration("20261019_1200_p6_governance.py").downgrade()
            connection.execute(
                text("TRUNCATE " + ", ".join(sorted(GOVERNANCE_TABLES)) + " CASCADE")
            )
            with migration_ops():
                migration("20261020_1930_p6_workflow_tools.py").downgrade()
                migration("20261019_1800_p6_audit_identity.py").downgrade()
                migration("20261019_1200_p6_governance.py").downgrade()
            after = set(inspect(connection).get_table_names(schema=schema))
            assert not (GOVERNANCE_TABLES & after)
            assert "principal_id" not in {
                column["name"] for column in inspect(connection).get_columns("runs", schema=schema)
            }
            with migration_ops():
                migration("20261019_1200_p6_governance.py").upgrade()
                migration("20261019_1800_p6_audit_identity.py").upgrade()
                migration("20261020_1930_p6_workflow_tools.py").upgrade()
            assert set(inspect(connection).get_table_names(schema=schema)) >= GOVERNANCE_TABLES
    finally:
        with engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        engine.dispose()
