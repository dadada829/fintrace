"""开发库历史来源回填：默认只读；--apply 显式写入，--rollback 实测回滚。"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from sqlalchemy import func, select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config.settings import EnvSettings
from app.db.models.chunks import Chunk
from app.db.models.facts import Fact, FactGap
from app.db.models.ingest import Document, Table, TableCell
from app.db.session import (
    dispose_engine,
    get_session_factory,
    init_engine,
)
from app.facts.backfill import (
    backfill_source_chunks,
    inspect_source_chunks,
)


async def _persisted_counts(session) -> dict[str, int]:
    """Read-only row counts used to confirm a rollback did not leave e2e data behind."""
    models = {
        "documents": Document,
        "tables": Table,
        "table_cells": TableCell,
        "chunks": Chunk,
        "facts": Fact,
        "fact_gaps": FactGap,
    }
    return {
        name: await session.scalar(select(func.count()).select_from(model)) or 0
        for name, model in models.items()
    }


async def main() -> None:
    init_engine(EnvSettings().database_url)
    try:
        async with get_session_factory()() as session:
            print("开发库持久化行数:", await _persisted_counts(session))
            print("回填前 (全部事实, NULL 来源):", await inspect_source_chunks(session))
            if "--apply" in sys.argv or "--rollback" in sys.argv:
                report = await backfill_source_chunks(session)
                await session.flush()
                print("回填:", report)
                print(
                    "回填后 (全部事实, NULL 来源):",
                    await inspect_source_chunks(session),
                )
                if "--apply" in sys.argv:
                    await session.commit()
                else:
                    await session.rollback()
                    print("实测结束已 rollback")
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
