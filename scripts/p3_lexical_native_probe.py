"""单语句原生词项/评分构造实验；生产默认不变，工程对照前必须只读核验。"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Collection

from sqlalchemy import CTE, Float, Select, func, select, text, true
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunks import Chunk
from app.rag.lexical import (
    JIEBA_CONFIG,
    LEXICAL_RULE_VERSION,
    NORM_FUNCTION,
    SIMPLE_CONFIG,
    LexicalCandidate,
    LexicalChannelResult,
    build_candidate_tsquery,
    channel_name,
    default_limit_for,
)
from app.rag.vector import EvidenceSpace
from scripts.p3_ts_rank import build_lexical_stmt


def native_query_cte(query: str) -> CTE:
    """物化 v3 原过滤和独立评分输入；用户值始终经 :query 绑定。"""
    has_text, has_digit, original = build_candidate_tsquery(query)
    if original is None:
        raise ValueError("native_query_requires_nonempty_input")
    arrays = []
    if has_text:
        arrays.append(f"tsvector_to_array(to_tsvector('{JIEBA_CONFIG}'::regconfig, :query))")
    if has_text and has_digit:
        arrays.append(
            f"tsvector_to_array(to_tsvector('{SIMPLE_CONFIG}'::regconfig, {NORM_FUNCTION}(:query)))"
        )
    # SQL quote_literal 的 E 前缀不是 tsquery 语法；保留其引号及转义内容。
    quoted = (
        "CASE WHEN left(quote_literal(term), 1) = 'E' "
        "THEN substring(quote_literal(term) from 2) ELSE quote_literal(term) END"
    )
    # 只拼固定 SQL 片段，词项值来自数据库。
    score = (
        "COALESCE((SELECT string_agg(quoted, ' | ' "  # noqa: S608
        'ORDER BY term COLLATE "C")::tsquery '
        f"FROM (SELECT DISTINCT term, {quoted} AS quoted "
        "FROM unnest(parsed.score_terms) AS terms(term)) AS unique_terms), ''::tsquery)"
    )
    # 纯数字保持严格 AND 评分；特殊语法保留原评分，不猜测其语义。
    checked = (
        "CASE WHEN CAST(parsed.original AS text) ~ '[:!<>]' "
        f"THEN parsed.original ELSE ({score}) END"
        if has_text
        else "parsed.original"
    )
    # original/arrays/checked 仅为本模块及 v3 构造器的 SQL 骨架，query 始终绑定。
    sql = (
        f"WITH parsed AS MATERIALIZED (SELECT ({original}) AS original, "  # noqa: S608
        f"({' || '.join(arrays) if arrays else 'ARRAY[]::text[]'}) AS score_terms) "
        f"SELECT parsed.original AS filter_tsquery, ({checked}) AS score_tsquery FROM parsed"
    )
    return (
        text(sql)
        .columns(filter_tsquery=TSQUERY(), score_tsquery=TSQUERY())
        .cte("native_query")
        .prefix_with("MATERIALIZED")
    )


def native_statement(
    query: str, *, allowed_doc_ids: Collection[uuid.UUID], space: EvidenceSpace, limit: int
) -> Select:
    native = native_query_cte(query)
    return build_lexical_stmt(
        allowed_doc_ids=allowed_doc_ids,
        space=space,
        limit=limit,
        tsq="native_query.filter_tsquery",
        score_tsq="native_query.score_tsquery",
    ).select_from(Chunk.__table__.join(native, true()))


async def retrieve_native_once(
    session: AsyncSession,
    query: str,
    *,
    allowed_doc_ids: Collection[uuid.UUID],
    space: EvidenceSpace,
    limit: int | None = None,
) -> LexicalChannelResult:
    return await _retrieve_native(
        session,
        query,
        allowed_doc_ids=allowed_doc_ids,
        space=space,
        limit=limit,
        statement_builder=native_statement,
    )


def scoped_native_statement(
    query: str, *, allowed_doc_ids: Collection[uuid.UUID], space: EvidenceSpace, limit: int
) -> Select:
    """先物化实际允许范围，再匹配；避免未知选择率的查询先扫描全局 GIN。"""
    if not allowed_doc_ids:
        raise ValueError("allowed_doc_ids 为空：空集合不是全库")
    if not space.chunk_types:
        raise ValueError("证据空间为空")
    scoped = (
        select(Chunk.chunk_id, Chunk.text, Chunk.content_tsv)
        .where(
            Chunk.doc_id.in_(list(allowed_doc_ids)),
            Chunk.chunk_type.in_(list(space.chunk_types)),
        )
        .cte("scoped_chunks")
        .prefix_with("MATERIALIZED")
    )
    native = native_query_cte(query)
    score = func.ts_rank(scoped.c.content_tsv, native.c.score_tsquery, type_=Float()).label("score")
    return (
        select(scoped.c.chunk_id, scoped.c.text, score)
        .select_from(scoped.join(native, true()))
        .where(scoped.c.content_tsv.bool_op("@@")(native.c.filter_tsquery))
        .order_by(score.desc(), scoped.c.chunk_id.asc())
        .limit(limit)
    )


async def retrieve_scoped_native_once(
    session: AsyncSession,
    query: str,
    *,
    allowed_doc_ids: Collection[uuid.UUID],
    space: EvidenceSpace,
    limit: int | None = None,
) -> LexicalChannelResult:
    return await _retrieve_native(
        session,
        query,
        allowed_doc_ids=allowed_doc_ids,
        space=space,
        limit=limit,
        statement_builder=scoped_native_statement,
    )


async def _retrieve_native(
    session: AsyncSession,
    query: str,
    *,
    allowed_doc_ids: Collection[uuid.UUID],
    space: EvidenceSpace,
    limit: int | None,
    statement_builder: Callable[..., Select],
) -> LexicalChannelResult:
    if limit is None:
        limit = default_limit_for(space)
    if type(limit) is not int or limit < 1:
        raise ValueError("limit 必须是正整数")
    has_text, has_digit, original = build_candidate_tsquery(query)
    candidates: tuple[LexicalCandidate, ...] = ()
    if original is not None:
        stmt = statement_builder(
            query, allowed_doc_ids=frozenset(allowed_doc_ids), space=space, limit=limit
        )
        rows = (await session.execute(stmt, {"query": query})).all()
        candidates = tuple(
            LexicalCandidate(row.chunk_id, row.text, float(row.score), channel_name(space))
            for row in rows
        )
    return LexicalChannelResult(
        channel=channel_name(space),
        space=space,
        candidates=candidates,
        requested=limit,
        returned=len(candidates),
        rule_version=LEXICAL_RULE_VERSION,
        scoring_source="lexical_ts_rank",
        jieba_branch=has_text,
        numeric_branch=has_digit,
        shortfall_reason=(
            "lexical_corpus_exhausted" if original is not None and len(candidates) < limit else None
        ),
    )
