"""生产词法的附加服务器计时诊断；不改默认、不替代完整 50ms 验收。"""

from __future__ import annotations

import math
import uuid
from collections.abc import Collection
from typing import Any, cast

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.lexical import LexicalChannelResult, retrieve_lexical_channel
from app.rag.vector import EvidenceSpace
from scripts.p3_retrieval_trace import CURRENT


def server_timed_statement(stmt: Select) -> Select:
    """原 Top-K 与恢复凭据先物化，时钟在最后一层读取，保持严格有序。"""
    if list(stmt.selected_columns.keys()) != ["chunk_id", "text", "score", "restored_mode"]:
        raise ValueError("server_probe_requires_restoring_production_statement")
    retrieved = stmt.cte("server_observed_rows").prefix_with("MATERIALIZED")
    # statement_timestamp 是最后命令到达服务器的时间，不能当作纯 CPU 时间。
    elapsed = (
        func.extract("epoch", func.clock_timestamp() - func.statement_timestamp()) * 1000
    ).label("server_observed_ms")
    return select(*retrieved.c, elapsed).order_by(
        retrieved.c.score.desc(), retrieved.c.chunk_id.asc()
    )


class ServerTimedSession:
    """只包裹生产恢复/检索 Select，原结果与数据库异常照常交付。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def execute(self, stmt: Any, parameters: Any = None) -> Any:
        if not isinstance(stmt, Select):
            return await self.session.execute(stmt, parameters)
        wrapped = server_timed_statement(stmt)
        result = await self.session.execute(wrapped, parameters)
        frozen = result.freeze()
        rows = frozen().all()
        if not rows:
            raise ValueError("server_probe_restoring_sentinel_missing")
        durations = [float(row.server_observed_ms) for row in rows]
        if any(not math.isfinite(duration) or duration < 0 for duration in durations):
            raise ValueError("server_probe_clock_moved_backwards")
        trace = CURRENT.get()
        if trace is not None:
            matching = [e for e in trace.events if e["stage"] == "server_retrieve_sql"]
            if len(matching) != 1:
                raise ValueError("server_probe_sql_observation_missing")
            matching[0]["server_observed_ms"] = max(durations)
            matching[0]["server_observed_rows"] = len(rows)
        # FrozenResult 保留列名/类型并可复读，不消耗生产调用即将读取的结果。
        return frozen()


async def retrieve_server_timed(
    session: AsyncSession,
    query: str,
    *,
    allowed_doc_ids: Collection[uuid.UUID],
    space: EvidenceSpace,
    limit: int | None = None,
) -> LexicalChannelResult:
    return await retrieve_lexical_channel(
        cast(AsyncSession, ServerTimedSession(session)),
        query,
        allowed_doc_ids=allowed_doc_ids,
        space=space,
        limit=limit,
    )
