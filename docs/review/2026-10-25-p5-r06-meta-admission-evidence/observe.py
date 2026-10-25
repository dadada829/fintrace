"""使用本批独立 reader 观察在途作业和实际行数；不写入数据库。"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import checked_url, database_network_only, encoded, plan, verify_runtime
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


async def observe():
    engine = create_async_engine(
        checked_url("reader"),
        connect_args={"server_settings": {"default_transaction_read_only": "on"}},
    )
    try:
        with database_network_only():
            async with engine.connect() as connection:
                identity = (
                    await connection.execute(
                        text(
                            "SELECT current_database(),current_user,"
                            "current_setting('transaction_read_only')"
                        )
                    )
                ).one()
                if tuple(identity) != (plan()["database"], plan()["reader_role"], "on"):
                    raise ValueError("实际观察角色不属于本批独立 reader")
                jobs = (
                    (
                        await connection.execute(
                            text("SELECT filename,status,stage,embed_requested FROM ingest_jobs")
                        )
                    )
                    .mappings()
                    .all()
                )
                counts = (
                    (
                        await connection.execute(
                            text(
                                "SELECT (SELECT count(*) FROM documents) AS documents,"
                                "(SELECT count(*) FROM facts) AS facts,"
                                "(SELECT count(*) FROM chunk_embeddings) AS chunk_embeddings"
                            )
                        )
                    )
                    .mappings()
                    .one()
                )
                sys.stdout.write(encoded({"jobs": [dict(j) for j in jobs], **counts}).decode())
    finally:
        await engine.dispose()


if __name__ == "__main__":
    verify_runtime()
    asyncio.run(observe())
