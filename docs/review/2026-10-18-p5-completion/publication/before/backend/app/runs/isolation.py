"""P4 检索只读环境的身份、权限及全 schema/表内容指纹。"""

from __future__ import annotations

import hashlib
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Text, column, func, select, table, text

from app.runs.repository import Factory
from app.runs.usage import receipt_json


class EnvironmentMismatchError(ValueError):
    """目标与登记环境、权限或冻结内容不一致；不得回落到其他连接。"""


class EnvironmentBinding(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    purpose: Literal["p4-retrieval-readonly", "p3-protected-audit"] = "p4-retrieval-readonly"
    host: str = Field(min_length=1)
    port: int = Field(ge=1, le=65535)
    database: str = Field(min_length=1)
    role: str = Field(min_length=1)
    schema_name: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")
    search_path: list[str] = Field(min_length=1)
    forbidden_databases: list[str] = Field(min_length=1)
    schema_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    tables: dict[str, str] = Field(min_length=1)
    migration_revisions: list[str] = Field(min_length=1)
    max_rows_per_table: int = Field(default=100000, ge=1, le=1000000)

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(receipt_json(self.model_dump(mode="json")).encode()).hexdigest()


_SCHEMA_QUERIES = (
    "SELECT c.relname,c.relkind::text,c.relrowsecurity FROM pg_class c JOIN pg_namespace n "
    "ON n.oid=c.relnamespace WHERE n.nspname=:schema ORDER BY c.relname,c.relkind",
    "SELECT c.relname,a.attnum,a.attname,format_type(a.atttypid,a.atttypmod),"
    "a.attnotnull,a.attidentity::text,a.attgenerated::text,pg_get_expr(d.adbin,d.adrelid) "
    "FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid "
    "JOIN pg_namespace n ON n.oid=c.relnamespace LEFT JOIN pg_attrdef d "
    "ON d.adrelid=c.oid AND d.adnum=a.attnum WHERE n.nspname=:schema "
    "AND a.attnum>0 AND NOT a.attisdropped ORDER BY c.relname,a.attnum",
    "SELECT tablename,indexname,indexdef FROM pg_indexes WHERE schemaname=:schema "
    "ORDER BY tablename,indexname",
    "SELECT c.relname,k.conname,pg_get_constraintdef(k.oid) FROM pg_constraint k "
    "JOIN pg_class c ON c.oid=k.conrelid JOIN pg_namespace n ON n.oid=c.relnamespace "
    "WHERE n.nspname=:schema ORDER BY c.relname,k.conname",
    "SELECT p.proname,pg_get_functiondef(p.oid) FROM pg_proc p JOIN pg_namespace n "
    "ON n.oid=p.pronamespace WHERE n.nspname=:schema AND p.prokind IN ('f','p') "
    "ORDER BY p.proname,p.oid::regprocedure::text",
    "SELECT t.typname,e.enumsortorder,e.enumlabel FROM pg_type t JOIN pg_namespace n "
    "ON n.oid=t.typnamespace JOIN pg_enum e ON e.enumtypid=t.oid WHERE n.nspname=:schema "
    "ORDER BY t.typname,e.enumsortorder",
    "SELECT c.relname,t.tgname,pg_get_triggerdef(t.oid) FROM pg_trigger t "
    "JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace "
    "WHERE n.nspname=:schema AND NOT t.tgisinternal ORDER BY c.relname,t.tgname",
    "SELECT c.relname,pg_get_viewdef(c.oid) FROM pg_class c JOIN pg_namespace n "
    "ON n.oid=c.relnamespace WHERE n.nspname=:schema AND c.relkind IN ('v','m') "
    "ORDER BY c.relname",
)


async def snapshot_environment(
    factory: Factory,
    *,
    schema_name: str,
    forbidden_databases: list[str],
    max_rows_per_table: int = 100000,
    enforce_read_only: bool = True,
    audit_only: bool = False,
) -> dict[str, Any]:
    """只读检查；依目录发现全部表，不依赖硬编码表数量或端口猜测。"""
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", schema_name):
        raise EnvironmentMismatchError("非法 schema 名")
    async with factory() as session:
        # 同一快照，避免逐表检查在不同提交点上拼接。没有 DDL/DML。
        await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        row = (
            await session.execute(
                text(
                    "SELECT current_database(),current_user,current_schema(),"
                    "current_schemas(false),"
                    "current_setting('default_transaction_read_only')"
                )
            )
        ).one()
        database, role, current_schema, search_path, default_read_only = row
        if not audit_only and (
            database in forbidden_databases
            or re.search(r"(^|_)(eval|evaluation|holdout|frozen|freeze|gold)(_|$)", database, re.I)
        ):
            raise EnvironmentMismatchError("禁止连接 P3 评测/冻结数据库")
        if current_schema != schema_name:
            raise EnvironmentMismatchError("实际 current_schema 与登记不一致")
        if enforce_read_only:
            privileged = await session.scalar(
                text(
                    "SELECT rolsuper OR rolcreatedb OR rolcreaterole "
                    "OR rolreplication OR rolbypassrls "
                    "FROM pg_roles WHERE rolname=current_user"
                )
            )
            create_schema = await session.scalar(
                text("SELECT has_schema_privilege(current_user,:schema,'CREATE')"),
                {"schema": schema_name},
            )
            create_database_objects = await session.scalar(
                text("SELECT has_database_privilege(current_user,current_database(),'CREATE')")
            )
            if privileged or create_schema or create_database_objects or default_read_only != "on":
                raise EnvironmentMismatchError("检索连接必须使用受限只读角色与只读默认事务")
        definitions = []
        for sql in _SCHEMA_QUERIES:
            rows = (await session.execute(text(sql), {"schema": schema_name})).all()
            definitions.append([list(item) for item in rows])
        tables = (
            await session.execute(
                text(
                    "SELECT c.relname,c.oid,c.relrowsecurity FROM pg_class c JOIN pg_namespace n "
                    "ON n.oid=c.relnamespace WHERE n.nspname=:schema "
                    "AND c.relkind IN ('r','p','m') "
                    "ORDER BY c.relname"
                ),
                {"schema": schema_name},
            )
        ).all()
        contents = {}
        connection = await session.connection()
        for name, oid, rls in tables:
            if rls:
                raise EnvironmentMismatchError("RLS 表无法作为全表内容指纹证明")
            if enforce_read_only:
                write_access = await session.scalar(
                    text(
                        "SELECT has_table_privilege(current_user,CAST(:oid AS oid),"
                        "'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER')"
                    ),
                    {"oid": oid},
                )
                if write_access:
                    raise EnvironmentMismatchError("检索角色仍有表写权限")
            relation = table(name, schema=schema_name).alias("t")
            statement = select(func.to_jsonb(relation.table_valued()).cast(Text)).limit(
                max_rows_per_table + 1
            )
            content_rows = (await session.execute(statement)).scalars().all()
            if len(content_rows) > max_rows_per_table:
                raise EnvironmentMismatchError("表规模超过冻结指纹扫描上限")
            hashes = sorted(hashlib.sha256(value.encode()).hexdigest() for value in content_rows)
            contents[name] = hashlib.sha256(
                ("\n".join(hashes) + f"\nrows={len(hashes)}").encode()
            ).hexdigest()
        revisions = []
        if "alembic_version" in contents:
            versions = table("alembic_version", column("version_num", Text), schema=schema_name)
            revisions = list(
                (
                    await session.execute(
                        select(versions.c.version_num).order_by(versions.c.version_num)
                    )
                ).scalars()
            )
        return {
            "host": connection.engine.url.host,
            "port": connection.engine.url.port or 5432,
            "database": database,
            "role": role,
            "schema_name": schema_name,
            "search_path": list(search_path),
            "schema_sha256": hashlib.sha256(receipt_json(definitions).encode()).hexdigest(),
            "tables": contents,
            "migration_revisions": revisions,
        }


async def verify_environment(factory: Factory, expected: EnvironmentBinding) -> dict[str, Any]:
    actual = await snapshot_environment(
        factory,
        schema_name=expected.schema_name,
        forbidden_databases=expected.forbidden_databases,
        max_rows_per_table=expected.max_rows_per_table,
        audit_only=expected.purpose == "p3-protected-audit",
    )
    for name in (
        "host",
        "port",
        "database",
        "role",
        "schema_name",
        "search_path",
        "schema_sha256",
        "tables",
        "migration_revisions",
    ):
        if actual[name] != getattr(expected, name):
            raise EnvironmentMismatchError(f"检索环境冻结项变化：{name}")
    return actual
