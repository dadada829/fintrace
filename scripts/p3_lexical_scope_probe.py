"""只读对照文档扫描边界；原候选过滤、分值与排序保持，实验不自动晋级。"""

from __future__ import annotations

from typing import Any, cast
from uuid import UUID

from sqlalchemy import Float, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunks import Chunk
from app.rag.lexical import _custom_lexical_plan, build_candidate_tsquery, default_limit_for
from app.rag.lexical_filter import absorbed_or_filter
from app.rag.lexical_score import unique_or_score_query
from app.rag.vector import EvidenceSpace

ARMS = ("production", "prepared", "document_scope")
FILTER_ARMS = ("production", "prepared", "absorbed_filter")


def statement(item: dict[str, Any], *, document_scope: bool) -> Any:
    """OFFSET 0 保留文档扫描边界，避免与全库类型索引求交；不截断行数。"""
    docs = frozenset(UUID(d) for d in item["docs"])
    space = EvidenceSpace(item["space"])
    if not docs:
        raise ValueError("empty_document_scope")
    source = Chunk.__table__
    if document_scope:
        source = (
            select(Chunk.chunk_id, Chunk.text, Chunk.content_tsv, Chunk.chunk_type)
            .where(Chunk.doc_id.in_(docs))
            .offset(0)
            .subquery("document_chunks")
        )
    score = func.ts_rank(
        source.c.content_tsv, text("CAST(:score_tsquery AS tsquery)"), type_=Float()
    ).label("score")
    result = select(source.c.chunk_id, source.c.text, score).where(
        source.c.chunk_type.in_(space.chunk_types),
        source.c.content_tsv.op("@@")(text("CAST(:prepared_tsquery AS tsquery)")),
    )
    if not document_scope:
        result = result.where(Chunk.doc_id.in_(docs))
    return result.order_by(score.desc(), source.c.chunk_id.asc()).limit(default_limit_for(space))


async def rows(session: Any, item: dict[str, Any], arm: str) -> list[tuple]:
    if arm not in {*ARMS[1:], "absorbed_filter"}:
        raise ValueError("unknown_scope_arm")
    _, _, tsq = build_candidate_tsquery(item["query"])
    if tsq is None:
        raise ValueError("diagnostic_requires_nonempty_query")
    stmt = statement(item, document_scope=arm == "document_scope")
    async with _custom_lexical_plan(
        cast(AsyncSession, session), candidate_tsq=tsq, query=item["query"]
    ) as prepared:
        params = {
            "prepared_tsquery": absorbed_or_filter(cast(str, prepared))
            if arm == "absorbed_filter"
            else prepared,
            "score_tsquery": unique_or_score_query(cast(str, prepared)).value,
        }
        return [tuple(r) for r in (await session.execute(stmt, params)).all()]


async def explain(session: AsyncSession, item: dict[str, Any], arm: str) -> Any:
    # 与实验调用同一构造与绑定；计时请求结束后执行，不混入请求分位数。
    _, _, tsq = build_candidate_tsquery(item["query"])
    async with _custom_lexical_plan(session, candidate_tsq=tsq, query=item["query"]) as prepared:
        stmt = statement(item, document_scope=arm == "document_scope").params(
            prepared_tsquery=absorbed_or_filter(cast(str, prepared))
            if arm == "absorbed_filter"
            else prepared,
            score_tsquery=unique_or_score_query(cast(str, prepared)).value,
        )
        connection = await session.connection()
        compiled = stmt.compile(
            dialect=connection.dialect, compile_kwargs={"render_postcompile": True}
        )
        values = tuple(compiled.params[name] for name in compiled.positiontup or [])
        return (
            await connection.exec_driver_sql(
                "EXPLAIN (ANALYZE, BUFFERS, SETTINGS, FORMAT JSON) " + str(compiled), values
            )
        ).scalar_one()
