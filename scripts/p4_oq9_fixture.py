"""OQ9 零付费验收夹具：独立写/读 schema 与随机受限只读角色，退出时清理。"""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db.models import Base, Document
from app.ingest.models import SourceKind
from app.runs.isolation import EnvironmentBinding, snapshot_environment
from app.runs.repository import Factory


@dataclass
class OQ9Fixture:
    writer: Factory
    reader: Factory
    binding: EnvironmentBinding
    doc_id: uuid.UUID
    admin: Engine
    read_schema: str
    write_schema: str
    role: str

    def admin_sql(self, statement: sql.Composable) -> None:
        with self.admin.begin() as connection:
            connection.exec_driver_sql(statement.as_string())


@asynccontextmanager
async def oq9_fixture() -> AsyncIterator[OQ9Fixture]:
    token = uuid.uuid4().hex
    read_schema = "p4_oq9_read_" + token
    write_schema = "p4_oq9_write_" + token
    role = "p4_oq9_ro_" + token
    password = uuid.uuid4().hex
    url = make_url(EnvSettings().database_url)
    admin = create_engine(
        url.set(drivername="postgresql+psycopg"), connect_args={"connect_timeout": 5}
    )
    engines: list[AsyncEngine] = []
    role_created = False
    schemas_created: list[str] = []
    try:
        with admin.begin() as connection:
            for name in (read_schema, write_schema):
                connection.exec_driver_sql(
                    sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)).as_string()
                )
                schemas_created.append(name)
            connection.exec_driver_sql(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}")
                .format(sql.Identifier(role), sql.Literal(password))
                .as_string()
            )
            role_created = True
        write_engine = create_async_engine(
            url, connect_args={"server_settings": {"search_path": f"{write_schema},public"}}
        )
        seed_engine = create_async_engine(
            url, connect_args={"server_settings": {"search_path": f"{read_schema},public"}}
        )
        engines.extend((write_engine, seed_engine))
        for engine in engines:
            async with engine.begin() as connection:
                await connection.run_sync(
                    lambda conn: Base.metadata.create_all(conn, checkfirst=False)
                )
        doc_id = uuid.uuid4()
        seed = async_sessionmaker(seed_engine, expire_on_commit=False)
        async with seed() as session:
            session.add(
                Document(
                    doc_id=doc_id,
                    file_hash=hashlib.sha256(token.encode()).hexdigest(),
                    filename="oq9-protocol-fixture.html",
                    source_kind=SourceKind.HTML_FILING,
                )
            )
            await session.execute(
                text("CREATE TABLE alembic_version (version_num text PRIMARY KEY)")
            )
            await session.execute(text("INSERT INTO alembic_version VALUES ('oq9-fixture-v1')"))
            await session.commit()
        with admin.begin() as connection:
            for statement in (
                sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(
                    sql.Identifier(read_schema), sql.Identifier(role)
                ),
                sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(
                    sql.Identifier(read_schema), sql.Identifier(role)
                ),
                sql.SQL("ALTER ROLE {} SET default_transaction_read_only='on'").format(
                    sql.Identifier(role)
                ),
            ):
                connection.exec_driver_sql(statement.as_string())
        reader_url = url.set(username=role, password=password)
        read_engine = create_async_engine(
            reader_url,
            connect_args={
                "server_settings": {
                    "search_path": f"{read_schema},public",
                    "default_transaction_read_only": "on",
                }
            },
        )
        engines.append(read_engine)
        reader = async_sessionmaker(read_engine, expire_on_commit=False, autoflush=False)
        snapshot: dict[str, Any] = await snapshot_environment(
            reader, schema_name=read_schema, forbidden_databases=["p3_eval_forbidden"]
        )
        binding = EnvironmentBinding.model_validate(
            {**snapshot, "forbidden_databases": ["p3_eval_forbidden"]}
        )
        yield OQ9Fixture(
            async_sessionmaker(write_engine, expire_on_commit=False, autoflush=False),
            reader,
            binding,
            doc_id,
            admin,
            read_schema,
            write_schema,
            role,
        )
    finally:
        for engine in reversed(engines):
            await engine.dispose()

        def drop() -> None:
            with admin.begin() as connection:
                connection.exec_driver_sql("SET LOCAL lock_timeout='5s'")
                for name in reversed(schemas_created):
                    if not name.startswith(("p4_oq9_read_", "p4_oq9_write_")) or not name.endswith(
                        token
                    ):
                        raise ValueError("拒绝清理非本夹具 schema")
                    connection.exec_driver_sql(
                        sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name)).as_string()
                    )
                if role_created:
                    connection.exec_driver_sql(
                        sql.SQL("DROP ROLE {}").format(sql.Identifier(role)).as_string()
                    )

        try:
            await asyncio.to_thread(drop)
        finally:
            admin.dispose()
