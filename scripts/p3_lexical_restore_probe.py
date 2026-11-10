"""查询与 LOCAL 设置恢复合并的只读原型；仅实验使用，不改变生产默认。"""

from __future__ import annotations

import asyncio
from collections.abc import Collection
from dataclasses import dataclass
from typing import Any, cast
from uuid import UUID

from sqlalchemy import Select, bindparam, func, select, text, true
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.observability.logging import get_logger
from app.rag.lexical import (
    _ENTER_CUSTOM_PLAN,
    _RESTORE_PLAN,
    LexicalCandidate,
    LexicalChannelResult,
    _custom_lexical_plan,
    build_candidate_tsquery,
    channel_name,
    default_limit_for,
)
from app.rag.lexical_filter import absorbed_or_filter
from app.rag.lexical_score import unique_or_score_query
from app.rag.vector import EvidenceSpace
from scripts.p3_ts_rank import build_lexical_stmt
from scripts.p3_ts_rank import retrieve_ts_rank as retrieve_lexical_channel

logger = get_logger(__name__)


class TableFilterSession:
    """只改 Table 的等价过滤绑定，生产恢复、独立评分和事务仍由原函数负责。"""

    def __init__(self, session: Any, space: EvidenceSpace) -> None:
        self.session, self.space = session, space

    async def execute(self, stmt: Any, parameters: Any = None) -> Any:
        if self.space is EvidenceSpace.TABLE and isinstance(stmt, Select):
            if not isinstance(parameters, dict) or "prepared_tsquery" not in parameters:
                raise ValueError("table_filter_probe_binding_missing")
            if not isinstance(parameters["prepared_tsquery"], str):
                raise TypeError("table_filter_probe_requires_native_text_query")
            parameters = {
                **parameters,
                "prepared_tsquery": absorbed_or_filter(parameters["prepared_tsquery"]),
            }
        return await self.session.execute(stmt, parameters)


async def retrieve_table_absorbed(
    session: Any,
    query: str,
    *,
    allowed_doc_ids: Collection[UUID],
    space: EvidenceSpace,
    limit: int | None = None,
) -> LexicalChannelResult:
    return await retrieve_lexical_channel(
        cast(AsyncSession, TableFilterSession(session, space)),
        query,
        allowed_doc_ids=allowed_doc_ids,
        space=space,
        limit=limit,
    )


@dataclass(frozen=True)
class RestoreResult:
    candidates: tuple[LexicalCandidate, ...]
    returned: int
    previous_mode: str | None
    restored_mode: str | None


async def retrieve_separate_reference(
    session: Any,
    query: str,
    *,
    allowed_doc_ids: Collection[UUID],
    space: EvidenceSpace,
    limit: int | None = None,
) -> RestoreResult:
    """保留接入前的三往返控制臂，避免生产升级后两臂变成同一算法。"""
    if limit is None:
        limit = default_limit_for(space)
    if type(limit) is not int or limit < 1:
        raise ValueError("limit 必须是正整数")
    _, _, tsq = build_candidate_tsquery(query)
    if tsq is None:
        result = await retrieve_lexical_channel(
            session, query, allowed_doc_ids=allowed_doc_ids, space=space, limit=limit
        )
        return RestoreResult(result.candidates, result.returned, None, None)
    stmt = build_lexical_stmt(
        allowed_doc_ids=frozenset(allowed_doc_ids),
        space=space,
        limit=limit,
        tsq="CAST(:prepared_tsquery AS tsquery)",
        score_tsq="CAST(:score_tsquery AS tsquery)",
    )
    async with _custom_lexical_plan(session, candidate_tsq=tsq, query=query) as original:
        if not isinstance(original, str):
            raise TypeError("database candidate_tsquery must be text")
        filtered = absorbed_or_filter(original) if space is EvidenceSpace.NARRATIVE else original
        rows = (
            await session.execute(
                stmt,
                {
                    "prepared_tsquery": filtered,
                    "score_tsquery": unique_or_score_query(original).value,
                },
            )
        ).all()
    candidates = tuple(
        LexicalCandidate(r.chunk_id, r.text, float(r.score), channel_name(space)) for r in rows
    )
    return RestoreResult(candidates, len(candidates), None, None)


def restoring_statement(docs: Collection[UUID], space: EvidenceSpace, limit: int) -> Select:
    # 左侧始终产生一行，即使候选为空也必须执行恢复；空候选行由调用方丢弃。
    restore = (
        select(
            func.set_config("plan_cache_mode", bindparam("previous_mode"), True).label(
                "restored_mode"
            )
        )
        .cte("restored")
        .prefix_with("MATERIALIZED")
    )
    ranking = build_lexical_stmt(
        allowed_doc_ids=docs,
        space=space,
        limit=limit,
        tsq="CAST(:prepared_tsquery AS tsquery)",
        score_tsq="CAST(:score_tsquery AS tsquery)",
    ).lateral("ranked")
    return (
        select(ranking.c.chunk_id, ranking.c.text, ranking.c.score, restore.c.restored_mode)
        .select_from(restore.outerjoin(ranking, true()))
        .order_by(ranking.c.score.desc(), ranking.c.chunk_id.asc())
    )


async def retrieve_restoring(
    session: Any,
    query: str,
    *,
    allowed_doc_ids: Collection[UUID],
    space: EvidenceSpace,
    limit: int | None = None,
) -> RestoreResult:
    if limit is None:
        limit = default_limit_for(space)
    if type(limit) is not int or limit < 1:
        raise ValueError("limit 必须是正整数")
    _, _, tsq = build_candidate_tsquery(query)
    if tsq is None:
        result = await retrieve_lexical_channel(
            session, query, allowed_doc_ids=allowed_doc_ids, space=space, limit=limit
        )
        return RestoreResult(result.candidates, result.returned, None, None)
    docs = frozenset(allowed_doc_ids)
    stmt = restoring_statement(docs, space, limit)
    enter = text(
        _ENTER_CUSTOM_PLAN.text.replace(
            " FROM previous",
            f", CAST({tsq} AS text) AS candidate_tsquery FROM previous",
        )
    )
    previous, _mode, original = (await session.execute(enter, {"query": query})).one()
    restored = False
    try:
        if not isinstance(original, str):
            raise TypeError("database candidate_tsquery must be text")
        filtered = absorbed_or_filter(original) if space is EvidenceSpace.NARRATIVE else original
        rows = (
            await session.execute(
                stmt,
                {
                    "previous_mode": previous,
                    "prepared_tsquery": filtered,
                    "score_tsquery": unique_or_score_query(original).value,
                },
            )
        ).all()
        if not rows or any(r.restored_mode != previous for r in rows):
            raise ValueError("query_restore_mode_not_verified")
        restored = True
        candidates = tuple(
            LexicalCandidate(r.chunk_id, r.text, float(r.score), channel_name(space))
            for r in rows
            if r.chunk_id is not None
        )
    except (DBAPIError, asyncio.CancelledError):
        raise
    except BaseException:
        if not restored:
            try:
                await session.execute(_RESTORE_PLAN, {"previous_mode": previous})
            except Exception:
                logger.warning("lexical_restore_probe_cleanup_failed", exc_info=True)
        raise
    return RestoreResult(candidates, len(candidates), previous, previous)
