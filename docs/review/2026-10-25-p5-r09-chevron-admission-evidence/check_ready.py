"""只读验证新批次库为空、受限角色及独立 reader；不得用于摄取。"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import (
    BASE,
    checked_url,
    database_network_only,
    encoded,
    plan,
    verify_runtime,
    write_new,
)
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


async def inspect():
    environment = plan()
    engine = create_async_engine(
        checked_url("reader"),
        connect_args={"server_settings": {"default_transaction_read_only": "on"}},
    )
    try:
        with database_network_only():
            async with engine.connect() as connection:
                actual = (
                    await connection.execute(
                        text(
                            "SELECT current_database(),current_user,"
                            "current_setting('transaction_read_only')"
                        )
                    )
                ).one()
                if tuple(actual) != (environment["database"], environment["reader_role"], "on"):
                    raise ValueError("新库实际 reader 身份不符")
                roles = (
                    await connection.execute(
                        text(
                            "SELECT rolname,rolsuper,rolcreatedb,rolcreaterole,rolreplication "
                            "FROM pg_roles WHERE rolname IN (:writer,:reader) ORDER BY rolname"
                        ),
                        {
                            "writer": environment["writer_role"],
                            "reader": environment["reader_role"],
                        },
                    )
                ).all()
                if len(roles) != 2 or any(any(row[1:]) for row in roles):
                    raise ValueError("角色具有超出范围的维护能力")
                counts = dict(
                    (
                        await connection.execute(
                            text(
                                "SELECT 'jobs',count(*) FROM ingest_jobs UNION ALL "
                                "SELECT 'documents',count(*) FROM documents UNION ALL "
                                "SELECT 'facts',count(*) FROM facts UNION ALL "
                                "SELECT 'entities',count(*) FROM entities UNION ALL "
                                "SELECT 'chunk_embeddings',count(*) FROM chunk_embeddings"
                            )
                        )
                    ).all()
                )
                if any(counts.values()):
                    raise ValueError("新库已有业务数据，不能当成空库验收")
                forbidden = await connection.scalar(
                    text(
                        "SELECT has_table_privilege(current_user,'facts','INSERT') OR "
                        "has_schema_privilege(:writer,'public','CREATE')"
                    ),
                    {"writer": environment["writer_role"]},
                )
                if forbidden:
                    raise ValueError("reader 写入或 writer 建表权限越界")
                result = {
                    "database": environment["database"],
                    "reader_role": environment["reader_role"],
                    "writer_role": environment["writer_role"],
                    "transaction_read_only": "on",
                    "roles_without_maintenance_privileges": len(roles),
                    "reader_has_insert": False,
                    "writer_has_schema_create": False,
                    "initial_counts": counts,
                    "runtime_verified": True,
                    "actual_engineering_ingestion_started": False,
                }
                write_new(BASE / "database-ready.json", encoded(result))
                sys.stdout.write(encoded(result).decode())
    finally:
        await engine.dispose()


if __name__ == "__main__":
    verify_runtime()
    asyncio.run(inspect())
