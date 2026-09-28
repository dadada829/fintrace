"""开发库历史来源回填：默认只读；--apply 显式写入，--rollback 实测回滚。"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config.settings import EnvSettings  # noqa: E402
from app.db.session import dispose_engine, get_session_factory, init_engine  # noqa: E402
from app.facts.backfill import backfill_source_chunks, inspect_source_chunks  # noqa: E402


async def main() -> None:
    init_engine(EnvSettings().database_url)
    try:
        async with get_session_factory()() as session:
            print("回填前 (全部事实, NULL 来源):", await inspect_source_chunks(session))
            if "--apply" in sys.argv or "--rollback" in sys.argv:
                report = await backfill_source_chunks(session)
                await session.flush()
                print("回填:", report)
                print("回填后 (全部事实, NULL 来源):", await inspect_source_chunks(session))
                if "--apply" in sys.argv:
                    await session.commit()
                else:
                    await session.rollback()
                    print("实测结束已 rollback")
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
