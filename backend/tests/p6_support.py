"""P6 测试夹具：随机 schema、真实审计函数、主体与治理 app。"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import pytest_asyncio
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config.manager import ConfigManager
from app.config.models import ConfigFile, GovernanceSection, P7Section, RunsSection
from app.config.settings import EnvSettings
from app.db import models  # noqa: F401
from app.db.base import Base
from app.gating.identity import upsert_principal
from app.gating.sql import AUDIT_DDL, AUDIT_EXTENSION_DDL
from app.main import create_app

P6_TOKEN = "p6-fixture-operator-token-0123456789abcdef"
P6_PERMISSIONS = [
    "view",
    "submit_intent",
    "decide_approval",
    "approve_destructive",
    "verify_audit",
    "reconcile_decide",
]


async def install_audit_schema(engine) -> None:
    async with engine.begin() as connection:
        await connection.execute(text(AUDIT_EXTENSION_DDL))
        await connection.run_sync(lambda conn: Base.metadata.create_all(conn, checkfirst=False))
        for statement in AUDIT_DDL:
            await connection.execute(text(statement))


@pytest_asyncio.fixture
async def p6_factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    url = EnvSettings().database_url
    schema = "p6_test_" + uuid.uuid4().hex
    admin = create_engine(url.replace("+asyncpg", "+psycopg"))
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_async_engine(
        url, connect_args={"server_settings": {"search_path": f"{schema},public"}}
    )
    try:
        await install_audit_schema(engine)
        yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    finally:
        await engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


async def seed_principal(
    factory: async_sessionmaker[AsyncSession],
    *,
    token: str = P6_TOKEN,
    permissions: list[str] | None = None,
    principal_id: str = "local-operator",
    enabled: bool = True,
):
    async with factory() as session:
        principal = await upsert_principal(
            session,
            principal_id=principal_id,
            display_name="P6 Fixture Operator",
            token=token,
            permissions=permissions if permissions is not None else P6_PERMISSIONS,
            enabled=enabled,
        )
        await session.commit()
        return principal


def make_p6_config(
    tmp_path: Path,
    *,
    inline_worker: bool = True,
    governance: dict | None = None,
    runs: dict | None = None,
    p7: dict | None = None,
) -> ConfigFile:
    governance_payload = {
        "enabled": True,
        "mcp_call_timeout_s": 15.0,
        "audit_anchor_dir": str(tmp_path / "anchor"),
        "audit_public_key_file": str(tmp_path / "anchor" / "public_key.json"),
    }
    if governance:
        governance_payload.update(governance)
    runs_payload = {
        "inline_worker": inline_worker,
        "scanner_poll_s": 0.05,
        "lease_ttl_s": 60,
        "heartbeat_interval_s": 20.0,
        "fake_provider_dir": str(tmp_path / "provider"),
    }
    if runs:
        runs_payload.update(runs)
    p7_payload = {"enabled": False}
    if p7:
        p7_payload.update(p7)
    return ConfigFile(
        governance=GovernanceSection.model_validate(governance_payload),
        runs=RunsSection.model_validate(runs_payload),
        p7=P7Section.model_validate(p7_payload),
    )


def make_p6_app(
    factory: async_sessionmaker[AsyncSession],
    config_file: ConfigFile,
    *,
    env: EnvSettings | None = None,
):
    effective = env or EnvSettings()
    return create_app(
        effective,
        config=ConfigManager(effective, file_config=config_file),
        configure_logging=False,
        load_db_overrides=False,
        ingest_session_factory=factory,
        runs_session_factory=factory,
    )
