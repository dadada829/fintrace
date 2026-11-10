"""Offline ts_rank control for historical experiments."""

import asyncio
import uuid
from collections.abc import Collection, Sequence
from typing import Any

from sqlalchemy import Float, Select, bindparam, func, select, text, true
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunks import Chunk
from app.observability.logging import get_logger
from app.rag.lexical import (
    _ENTER_CUSTOM_PLAN,
    _RESTORE_PLAN,
    LEXICAL_RULE_VERSION,
    LexicalCandidate,
    LexicalChannelResult,
    build_candidate_tsquery,
    channel_name,
    default_limit_for,
)
from app.rag.lexical_filter import absorbed_or_filter
from app.rag.lexical_score import unique_or_score_query
from app.rag.vector import EvidenceSpace

_logger = get_logger(__name__)


def build_lexical_stmt(
    *,
    allowed_doc_ids: Collection[uuid.UUID],
    space: EvidenceSpace,
    limit: int,
    tsq: str,
    score_tsq: str | None = None,
) -> Select:
    """词法查询语句（纯函数：拆出来为了能编译断言，见 tests/test_rag_lexical.py）。

    tsq/score_tsq 只接受模块生成的 SQL 骨架；所有查询值参数化绑定。
    score_tsq 可指定等分值的评分输入，不能替换候选过滤 tsq。
    """
    if not allowed_doc_ids:
        raise ValueError("allowed_doc_ids 为空：空集合不是全库（方案 F-01）")
    if not space.chunk_types:
        raise ValueError("证据空间为空：空集合不过滤任何空间")
    # text() 片段里的 :query 会被 SQLAlchemy 解析成绑定参数（literal_column
    # 不会——它按字面量渲染，绑定点会漏成裸 :query 造成 SQL 语法错误）。
    # 裸 text("... AS score") 虽能生成 SQL，但不登记 ORM 结果列；非空命中时
    # AsyncSession 的 row.score 会 AttributeError。显式类型与 label 保留列映射，
    # tsquery 中的 :query 仍由 text() 注册绑定，排序/分支规则不变。
    score = func.ts_rank(
        Chunk.content_tsv, text(score_tsq if score_tsq is not None else tsq), type_=Float()
    ).label("score")
    return (
        select(Chunk.chunk_id, Chunk.text, score)
        .where(
            Chunk.doc_id.in_(list(allowed_doc_ids)),
            Chunk.chunk_type.in_(list(space.chunk_types)),
            text(f"chunks.content_tsv @@ {tsq}"),
        )
        .order_by(score.desc(), Chunk.chunk_id.asc())
        .limit(limit)
    )


def _build_restoring_stmt(
    *, allowed_doc_ids: Collection[uuid.UUID], space: EvidenceSpace, limit: int
) -> Select:
    """恢复与查询共用一次往返；零命中仍返回一行恢复凭据。"""
    restored = (
        select(
            func.set_config("plan_cache_mode", bindparam("previous_mode"), True).label(
                "restored_mode"
            )
        )
        .cte("restored")
        .prefix_with("MATERIALIZED")
    )
    ranked = build_lexical_stmt(
        allowed_doc_ids=allowed_doc_ids,
        space=space,
        limit=limit,
        tsq="CAST(:prepared_tsquery AS tsquery)",
        score_tsq="CAST(:score_tsquery AS tsquery)",
    ).lateral("ranked")
    return (
        select(ranked.c.chunk_id, ranked.c.text, ranked.c.score, restored.c.restored_mode)
        .select_from(restored.outerjoin(ranked, true()))
        .order_by(ranked.c.score.desc(), ranked.c.chunk_id.asc())
    )


async def _retrieve_restored_rows(
    session: AsyncSession, stmt: Select, *, tsq: str, query: str
) -> Sequence[Any]:
    enter = text(
        _ENTER_CUSTOM_PLAN.text.replace(
            " FROM previous", f", CAST({tsq} AS text) AS candidate_tsquery FROM previous"
        )
    )
    previous, _mode, original = (await session.execute(enter, {"query": query})).one()
    try:
        if not isinstance(original, str):
            raise TypeError("database candidate_tsquery must be text")
        # 两空间仅做集合等价过滤吸收；评分始终从原查询独立构造，保留数字词项。
        filtered = absorbed_or_filter(original)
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
        if not rows or any(row.restored_mode != previous for row in rows):
            raise ValueError("lexical_plan_restore_not_verified")
    except (DBAPIError, asyncio.CancelledError):
        # 失败事务/取消连接交给调用方结束；不能向坏事务追加 SQL。
        raise
    except BaseException:
        try:
            await session.execute(_RESTORE_PLAN, {"previous_mode": previous})
        except Exception:
            _logger.warning("lexical_plan_restore_failed", exc_info=True)
        raise
    # 恢复凭据已验证，之后 Python 转换失败也不会遗留 force_custom_plan。
    return rows


async def retrieve_ts_rank(
    session: AsyncSession,
    query: str,
    *,
    allowed_doc_ids: Collection[uuid.UUID],
    space: EvidenceSpace,
    limit: int | None = None,
) -> LexicalChannelResult:
    """一路词法召回（Narrative 或 Table 空间）。

    `limit` 不给时按空间取默认值：以前这里写死 40，table 空间被多召了 10 条，
    与四路编排的 `requested` 不一致，缺额诊断跟着失真。
    """
    if limit is None:
        limit = default_limit_for(space)
    if type(limit) is not int or limit < 1:
        raise ValueError("limit 必须是正整数")
    has_jieba, has_numeric, tsq = build_candidate_tsquery(query)
    if tsq is None:
        return LexicalChannelResult(
            channel=channel_name(space),
            space=space,
            candidates=(),
            requested=limit,
            returned=0,
            rule_version=LEXICAL_RULE_VERSION,
            scoring_source="lexical_ts_rank",
            jieba_branch=False,
            numeric_branch=False,
            shortfall_reason=None,
        )
    # 范围检查在 LOCAL 设置前完成；冻结调用方可变集合。
    docs = frozenset(allowed_doc_ids)
    stmt = _build_restoring_stmt(
        allowed_doc_ids=docs,
        space=space,
        limit=limit,
    )
    rows = await _retrieve_restored_rows(session, stmt, tsq=tsq, query=query)
    candidates = tuple(
        LexicalCandidate(
            chunk_id=row.chunk_id,
            text=row.text,
            score=float(row.score),
            channel=channel_name(space),
        )
        for row in rows
        if row.chunk_id is not None  # LEFT JOIN 的零命中恢复凭据不属于候选。
    )
    return LexicalChannelResult(
        channel=channel_name(space),
        space=space,
        candidates=candidates,
        requested=limit,
        returned=len(candidates),
        rule_version=LEXICAL_RULE_VERSION,
        scoring_source="lexical_ts_rank",
        jieba_branch=has_jieba,
        numeric_branch=has_numeric,
        shortfall_reason="lexical_corpus_exhausted" if len(candidates) < limit else None,
    )
