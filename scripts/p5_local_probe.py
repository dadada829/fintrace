"""WP03 真实 PG 接线试验：只在随机自有 schema 建原型表，绝不作为业务入口。"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db.models import Base
from app.diligence.contracts import SnapshotArtifact
from app.diligence.local import (
    LOCAL_VERSION,
    OPERATION,
    PreparedArtifact,
    execute_local_analysis,
    local_args,
)
from app.diligence.protocol import ResourcePolicy
from app.rules.equations import EquationPolicy
from app.runs import repository
from app.runs.crash_hook import crash


@dataclass(frozen=True)
class Probe:
    factory: repository.Factory
    schema: str


def _require_owned(schema: str) -> None:
    if not re.fullmatch(r"p5_local_probe_[0-9a-f]{32}", schema):
        raise ValueError("仅允许本试验随机自有 schema")


@asynccontextmanager
async def local_probe() -> AsyncIterator[Probe]:
    schema = "p5_local_probe_" + uuid4().hex
    _require_owned(schema)
    dsn = EnvSettings().database_url
    admin = create_engine(dsn.replace("+asyncpg", "+psycopg"))
    engine = create_async_engine(
        dsn, connect_args={"server_settings": {"search_path": f"{schema},public"}}
    )
    created = False
    try:
        with admin.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            created = True
        async with engine.begin() as connection:
            await connection.run_sync(lambda conn: Base.metadata.create_all(conn, checkfirst=False))
            await connection.execute(
                text(
                    "CREATE TABLE p5_local_result_probe ("
                    "step_id uuid PRIMARY KEY REFERENCES run_steps(step_id),"
                    "run_id uuid NOT NULL REFERENCES runs(run_id),"
                    "analysis_sha256 text NOT NULL CHECK (analysis_sha256 ~ '^[0-9a-f]{64}$'),"
                    "payload jsonb NOT NULL CHECK (jsonb_typeof(payload)='object'),"
                    "UNIQUE (run_id, analysis_sha256))"
                )
            )
            await connection.execute(
                text(
                    "CREATE FUNCTION p5_probe_immutable() RETURNS trigger LANGUAGE plpgsql AS $$ "
                    "BEGIN RAISE EXCEPTION 'immutable P5 prototype'; END $$"
                )
            )
            await connection.execute(
                text(
                    "CREATE TRIGGER p5_probe_no_mutation BEFORE UPDATE OR DELETE "
                    "ON p5_local_result_probe "
                    "FOR EACH ROW EXECUTE FUNCTION p5_probe_immutable()"
                )
            )
        yield Probe(async_sessionmaker(engine, expire_on_commit=False, autoflush=False), schema)
    finally:
        await engine.dispose()
        if created:
            _require_owned(schema)
            try:
                with admin.begin() as connection:
                    connection.execute(text("SET LOCAL lock_timeout='5s'"))
                    connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
            finally:
                admin.dispose()
        else:
            admin.dispose()


def inputs() -> tuple[SnapshotArtifact, EquationPolicy, ResourcePolicy]:
    return (
        SnapshotArtifact.model_validate_json(
            (ROOT / "backend/tests/fixtures/p5/aapl-2025-snapshot-v1.json").read_bytes()
        ),
        EquationPolicy.model_validate_json(
            (ROOT / "docs/evaluation/p5/equation-policy-v1.json").read_bytes()
        ),
        ResourcePolicy.model_validate_json(
            (ROOT / "docs/evaluation/p5/aapl-2025-resources.json").read_bytes()
        ),
    )


async def create_probe_run(factory: repository.Factory) -> UUID:
    snapshot, policy, resources = inputs()
    run = await repository.create_run(
        factory,
        kind="linear_audit",
        plan=[
            repository.PlanStep(
                logical_step_id="p5-offline-candidate",
                operation=OPERATION,
                canonical_args=local_args(snapshot, policy, resources),
            )
        ],
        budget_limits={"tokens": "0", "tool_calls": "0", "replans": "0"},
        execution_config={
            "action_registry_version": LOCAL_VERSION,
            "p5_local_version": LOCAL_VERSION,
        },
    )
    return run.run_id


async def persist_probe(session: AsyncSession, artifact: PreparedArtifact) -> None:
    await session.execute(
        text(
            "INSERT INTO p5_local_result_probe (run_id,step_id,analysis_sha256,payload) "
            "VALUES (:run,:step,:sha,CAST(:payload AS jsonb))"
        ),
        {
            "run": artifact.run_id,
            "step": artifact.step_id,
            "sha": artifact.analysis_sha256,
            "payload": artifact.payload_json,
        },
    )


async def child(args: argparse.Namespace) -> None:
    _require_owned(args.schema)
    engine = create_async_engine(
        EnvSettings().database_url,
        connect_args={"server_settings": {"search_path": f"{args.schema},public"}},
    )
    try:
        snapshot, policy, resources = inputs()
        result = await execute_local_analysis(
            async_sessionmaker(engine, expire_on_commit=False, autoflush=False),
            args.run_id,
            args.step_id,
            worker_instance=args.owner,
            fencing_token=args.fencing,
            snapshot=snapshot,
            policy=policy,
            resources=resources,
            expected_workflow_version=0,
            persist=persist_probe,
        )
        crash(
            "P5_local_after_commit_before_response",
            run_id=str(args.run_id),
            step_id=str(args.step_id),
        )
        print(json.dumps({"analysis_sha256": result.sha256, "model_send_attempts": 0}))
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", required=True)
    parser.add_argument("--run-id", type=UUID, required=True)
    parser.add_argument("--step-id", type=UUID, required=True)
    parser.add_argument("--owner", required=True)
    parser.add_argument("--fencing", type=int, required=True)
    asyncio.run(child(parser.parse_args()))


if __name__ == "__main__":
    main()
