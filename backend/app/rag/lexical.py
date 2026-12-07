"""P3 Lexical 通道（v1.3 方案 §八查询侧 / ADR-0030 §3）。

与 FTS 迁移是同一套派生规则的另一半：正文词项（`public.jiebacfg`）与
数字词项（`fts.ft_norm_numbers_v1` + `pg_catalog.simple`）都从与**写入端
同一个数据库函数**构造——单一权威入口（ADR-0030 §4）。

规则冻结状态（ADR-0030 §3）：

- tsquery 参数化构造：本模块只拼自己的 SQL 骨架，用户输入永远经
  `:query` 绑定，不进查询语法；
- 严格 AND 与正文 OR 始终取候选并集；纯数字保持严格查询。
  `LEXICAL_RULE_VERSION` 钉版本，改规则 = 新版本号 + golden；
- 两支均空（纯标点/空白/无词项字符）→ **不触库、不构造全库匹配**，
  直接返回空结果；
- 缺额无 ANN 概念：实返少于请求只可能是语料耗尽，记
  `lexical_corpus_exhausted`；列/函数缺失（如迁移未应用）由数据库显式
  报错——不静默降级为空结果。
"""

from __future__ import annotations

import asyncio
import re
import uuid
from collections.abc import AsyncIterator, Collection, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import Float, Select, and_, bindparam, column, false, func, or_, select, text, true
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.selectable import TextualSelect

from app.chunking.tables import ChunkType
from app.db.models.chunks import Chunk
from app.db.models.ingest import Table, TableCell
from app.facts.extractor import detect_scope
from app.facts.metric_dict import MetricDef, normalize_label
from app.facts.pdf_guard import strip_statement_label_number
from app.ingest.models import Extractor
from app.observability.logging import get_logger
from app.rag.a_share_statement import StatementWindow
from app.rag.bm25 import PARAMETERS, RANK_SQL, query_lexemes
from app.rag.eps import EPS_METRICS, eps_metric_for_label, short_eps_metric
from app.rag.lexical_filter import absorbed_or_filter
from app.rag.models import NARRATIVE_DEFAULT_LIMIT, TABLE_DEFAULT_LIMIT
from app.rag.pdf_revenue import RECONCILABLE_REVENUE_LABELS
from app.rag.vector import EvidenceSpace

# 查询规则版本（ADR-0030 §3/§4）：函数/词典/组合策略变化 = 新版本 + golden。
LEXICAL_RULE_VERSION = "v3_strict_union_any_text"
JIEBA_CONFIG = "public.jiebacfg"
SIMPLE_CONFIG = "pg_catalog.simple"
NORM_FUNCTION = "fts.ft_norm_numbers_v1"

NARRATIVE_LEXICAL = "narrative_lexical"
TABLE_LEXICAL = "table_lexical"

_HAS_TEXT_RE = re.compile(r"[A-Za-z\u4e00-\u9fff]")  # 正文词项：字母/汉字（纯数字不算）
_HAS_DIGIT_RE = re.compile(r"[0-9]")

_logger = get_logger(__name__)
# 先物化调用方的设置，再设置 LOCAL；不能依赖 SELECT 两个表达式的求值顺序。
# 原查询构造与 LOCAL 设置可在同一往返完成；过滤仍使用数据库原始 tsquery。
_ENTER_CUSTOM_PLAN = text(
    "WITH previous AS MATERIALIZED "
    "(SELECT current_setting('plan_cache_mode') AS mode) "
    "SELECT previous.mode, set_config('plan_cache_mode', 'force_custom_plan', true) "
    "FROM previous"
)
_RESTORE_PLAN = text("SELECT set_config('plan_cache_mode', :previous_mode, true)")


@asynccontextmanager
async def _custom_lexical_plan(
    session: AsyncSession, *, candidate_tsq: str | None = None, query: str | None = None
) -> AsyncIterator[str | None]:
    """只在这次词法 SQL 使用 custom plan，退出后恢复调用方原设置。

    asyncpg 缓存的预备语句在 auto 下可于第六次转 generic，导致 tsquery
    在逐行过滤/排序中反复计算。强制 custom 不改变查询规则或连接池缓存。
    所有设置均为 LOCAL；数据库错误令事务失败、驱动取消令连接失效时，
    不向已坏事务追加恢复 SQL，由调用方结束事务/驱动断连恢复设置。
    本函数不提交或回滚调用方的事务。
    """
    if candidate_tsq is None:
        previous = (await session.execute(_ENTER_CUSTOM_PLAN)).scalar_one()
        prepared = None
    else:
        # candidate_tsq 只来自本模块 SQL 骨架，用户值经 :query 绑定。
        enter = text(
            _ENTER_CUSTOM_PLAN.text.replace(
                " FROM previous",
                f", CAST({candidate_tsq} AS text) AS candidate_tsquery FROM previous",
            )
        )
        previous, _mode, prepared = (await session.execute(enter, {"query": query})).one()
    try:
        if candidate_tsq is not None and not isinstance(prepared, str):
            raise TypeError("database candidate_tsquery must be text")
        yield prepared
    except (DBAPIError, asyncio.CancelledError):
        raise
    except BaseException:
        # 非数据库错误仍可恢复；恢复自身失败时保留原始错误并记录诊断。
        try:
            await session.execute(_RESTORE_PLAN, {"previous_mode": previous})
        except Exception:  # 不能让清理错误掩盖原始错误；记录后重新抛原错误。
            _logger.warning("lexical_plan_restore_failed", exc_info=True)
        raise
    else:
        # 成功路径的恢复失败必须使本次调用失败，不能交付伪成功。
        await session.execute(_RESTORE_PLAN, {"previous_mode": previous})


@dataclass(frozen=True, slots=True)
class LexicalCandidate:
    """一路词法召回的候选（带通道归属，供 RRF 保存每路 rank）。"""

    chunk_id: uuid.UUID
    text: str
    score: float
    channel: str


@dataclass(frozen=True, slots=True)
class LexicalChannelResult:
    """一路词法通道的完整产出（含诊断）。"""

    channel: str
    space: EvidenceSpace
    candidates: tuple[LexicalCandidate, ...]
    requested: int
    returned: int
    rule_version: str
    scoring_source: Literal["lexical_ts_rank", "lexical_bm25"]
    jieba_branch: bool
    numeric_branch: bool
    shortfall_reason: str | None


def channel_name(space: EvidenceSpace) -> str:
    return NARRATIVE_LEXICAL if space is EvidenceSpace.NARRATIVE else TABLE_LEXICAL


def build_tsquery(query: str) -> tuple[bool, bool, str | None]:
    """正文/数字分支的非空标记与组合 tsquery SQL 骨架。

    返回 `(jieba 分支非空, 数字分支非空, 组合 SQL)`；两支均空时第三个
    值为 None（调用方不得触库）。查询**值**不在骨架里——它在 SQL 中以
    `:query` 绑定（plainto_tsquery 的两个分支各引用一次）。
    """
    if not query or not query.strip():
        return False, False, None
    has_text = bool(_HAS_TEXT_RE.search(query))
    has_digit = bool(_HAS_DIGIT_RE.search(query))
    if not has_text and not has_digit:
        return False, False, None
    parts: list[str] = []
    if has_text:
        parts.append(f"plainto_tsquery('{JIEBA_CONFIG}'::regconfig, :query)")
    if has_digit:
        parts.append(f"plainto_tsquery('{SIMPLE_CONFIG}'::regconfig, {NORM_FUNCTION}(:query))")
    # 整体括号不能省：PG 里 `@@` 优先级低于 `&&`，不包会让
    # `content_tsv @@ b1` 先算成 boolean 再 && b2（operator does not exist）。
    if len(parts) == 1:
        return has_text, has_digit, f"({parts[0]})"
    combined = " && ".join(f"({part})" for part in parts)
    return has_text, has_digit, f"({combined})"


def build_candidate_tsquery(query: str) -> tuple[bool, bool, str | None]:
    """严格查询与正文 OR 的候选并集；不由其他切片是否命中决定来源资格。

    纯数字仍保留原严格规则。文本问句的严格命中也全部保留；扩大后的
    原 tsquery 保留为权威骨架；过滤仅允许集合等价简化，评分从原查询提取词项。
    """
    has_text, has_digit, strict = build_tsquery(query)
    if strict is None or not has_text:
        return has_text, has_digit, strict
    relaxed = (
        f"(replace(plainto_tsquery('{JIEBA_CONFIG}'::regconfig, :query)::text, "
        "' & ', ' | ')::tsquery)"
    )
    return has_text, has_digit, f"({strict} || {relaxed})"


def build_lexical_stmt(
    *,
    allowed_doc_ids: Collection[uuid.UUID],
    space: EvidenceSpace,
    limit: int,
    tsq: str,
    candidate_ids: Collection[uuid.UUID] = (),
) -> TextualSelect:
    """在 FTS 匹配后按 BM25 排序。tsq 只接受本模块的 SQL 骨架。"""
    if not allowed_doc_ids:
        raise ValueError("allowed_doc_ids 为空：空集合不是全库（方案 F-01）")
    k1, b = PARAMETERS[space]
    candidate_filter = "AND chunks.chunk_id = ANY(CAST(:candidates AS uuid[]))"
    stmt = (
        text(RANK_SQL.format(tsq=tsq, candidate_filter=candidate_filter if candidate_ids else ""))
        .bindparams(
            bindparam("docs", sorted(allowed_doc_ids)),
            bindparam("types", list(space.chunk_types)),
            bindparam("limit", limit),
            bindparam("k1", k1, type_=Float()),
            bindparam("b", b, type_=Float()),
        )
        .columns(Chunk.chunk_id, Chunk.text, column("score", Float()))
    )
    return stmt.bindparams(candidates=sorted(candidate_ids)) if candidate_ids else stmt


def matches_statement_label(metric: MetricDef, label: str) -> bool:
    label = normalize_label(label)
    # These two standard main-table rows can appear under a heading marked
    # 其中. Match the entire label, never a suffix on other revenue/cost rows.
    if metric.code == "total_revenue" and label in {"其中:营业收入", "其中：营业收入"}:
        label = "营业收入"
    if metric.code == "cost_of_revenue" and label in {"其中:营业成本", "其中：营业成本"}:
        label = "营业成本"
    if metric.code == "cash_at_end_of_period":
        label = strip_statement_label_number(label)
    if metric.code == "cost_of_revenue" and re.fullmatch(
        r"减[:：]营业成本", strip_statement_label_number(label)
    ):
        label = "营业成本"
    if label in {"total cost of revenue", "total cost of revenues"}:
        label = label.removeprefix("total ")
    if label == "net income (loss)":
        label = "net income"
    return label in metric.aliases


async def statement_rows(
    session: AsyncSession,
    doc_ids: Collection[uuid.UUID],
    metric: MetricDef,
    *,
    scoped_table_ids: Collection[uuid.UUID] = (),
    source_row_label: str | None = None,
    include_untitled_cash: bool = False,
    native_statement_windows: Sequence[StatementWindow] = (),
) -> set[uuid.UUID]:
    # Hydration uses the first nonempty cell as the row label. A later text cell
    # can nominate the row here, but cannot qualify it for an answer.
    statement_kind = Table.statement_kind == metric.statement
    if include_untitled_cash and metric.code == "cash_at_end_of_period":
        untitled_cash = and_(
            Table.title.is_(None),
            Table.page_no > 1,
            Table.statement_kind.in_(("other", "cash_flow")),
        )
        statement_kind = or_(statement_kind, untitled_cash)
    else:
        untitled_cash = false()
    native_rebind = (
        and_(Table.extractor == Extractor.PDF_LINES, TableCell.page_no.is_not(None))
        if native_statement_windows and len(doc_ids) == 1
        else false()
    )
    stmt = (
        select(
            Chunk.chunk_id,
            Table.table_id,
            Table.title,
            TableCell.norm_text,
            untitled_cash,
            native_rebind,
            TableCell.page_no,
            TableCell.bbox,
        )
        .join(Table, Table.table_id == Chunk.table_id)
        .join(
            TableCell,
            and_(TableCell.table_id == Table.table_id, TableCell.row_idx == Chunk.row_idx),
        )
        .where(
            Chunk.doc_id.in_(doc_ids),
            Chunk.chunk_type == ChunkType.ROW.value,
            Table.doc_id == Chunk.doc_id,
            or_(statement_kind, native_rebind),
            TableCell.value_num.is_(None),
            TableCell.norm_text.is_not(None),
        )
    )
    rows = (await session.execute(stmt)).all()
    return {
        chunk_id
        for chunk_id, table_id, title, label, untitled, rebind, page, bbox in rows
        if (
            detect_scope(title) is not None
            or table_id in scoped_table_ids
            or untitled
            or (rebind and any(window.contains(page, bbox) for window in native_statement_windows))
        )
        and (
            normalize_label(label) == normalize_label(source_row_label)
            if source_row_label is not None
            else (
                matches_statement_label(metric, label)
                or (
                    metric.code == "total_revenue"
                    and normalize_label(label) in RECONCILABLE_REVENUE_LABELS
                )
                or (
                    metric.code in EPS_METRICS
                    and metric.code in (short_eps_metric(label), eps_metric_for_label(label))
                )
            )
        )
    }


def default_limit_for(space: EvidenceSpace) -> int:
    """该空间的默认召回数（与 `fanout.DEFAULT_LIMITS` 同源，见 `models.py`）。"""
    return TABLE_DEFAULT_LIMIT if space is EvidenceSpace.TABLE else NARRATIVE_DEFAULT_LIMIT


def _build_restoring_stmt(
    *,
    allowed_doc_ids: Collection[uuid.UUID],
    space: EvidenceSpace,
    limit: int,
    candidate_ids: Collection[uuid.UUID] = (),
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
        candidate_ids=candidate_ids,
    ).lateral("ranked")
    return (
        select(ranked.c.chunk_id, ranked.c.text, ranked.c.score, restored.c.restored_mode)
        .select_from(restored.outerjoin(ranked, true()))
        .order_by(ranked.c.score.desc().nulls_first(), ranked.c.chunk_id.asc())
    )


async def _retrieve_restored_rows(
    session: AsyncSession, stmt: Select, *, tsq: str, query: str
) -> Sequence[Any]:
    enter = text(
        _ENTER_CUSTOM_PLAN.text.replace(
            "SELECT previous.mode",
            f", original AS MATERIALIZED (SELECT {tsq} AS value) SELECT previous.mode",
        ).replace(
            " FROM previous",
            ", CAST(original.value AS text), tsquerysend(original.value)"
            " FROM previous CROSS JOIN original",
        )
    )
    previous, _mode, original, binary = (await session.execute(enter, {"query": query})).one()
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
                    "terms": query_lexemes(binary),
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


async def retrieve_lexical_channel(
    session: AsyncSession,
    query: str,
    *,
    allowed_doc_ids: Collection[uuid.UUID],
    space: EvidenceSpace,
    limit: int | None = None,
    statement_metric: MetricDef | None = None,
    include_untitled_cash: bool = False,
    native_statement_windows: Sequence[StatementWindow] = (),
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
            scoring_source="lexical_bm25",
            jieba_branch=False,
            numeric_branch=False,
            shortfall_reason=None,
        )
    # 范围检查在 LOCAL 设置前完成；冻结调用方可变集合。
    docs = frozenset(allowed_doc_ids)
    if not docs:
        raise ValueError("allowed_doc_ids 为空：空集合不是全库（方案 F-01）")
    candidate_ids = (
        await statement_rows(
            session,
            docs,
            statement_metric,
            include_untitled_cash=include_untitled_cash,
            native_statement_windows=native_statement_windows,
        )
        if statement_metric
        else ()
    )
    stmt = _build_restoring_stmt(
        allowed_doc_ids=docs,
        space=space,
        limit=limit,
        candidate_ids=candidate_ids,
    )
    rows = await _retrieve_restored_rows(session, stmt, tsq=tsq, query=query)
    if any(row.chunk_id is not None and row.score is None for row in rows):
        raise ValueError("bm25_stats_or_positions_unavailable")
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
        scoring_source="lexical_bm25",
        jieba_branch=has_jieba,
        numeric_branch=has_numeric,
        shortfall_reason="lexical_corpus_exhausted" if len(candidates) < limit else None,
    )


__all__ = [
    "JIEBA_CONFIG",
    "LEXICAL_RULE_VERSION",
    "NARRATIVE_LEXICAL",
    "NORM_FUNCTION",
    "SIMPLE_CONFIG",
    "TABLE_LEXICAL",
    "LexicalCandidate",
    "LexicalChannelResult",
    "build_candidate_tsquery",
    "build_lexical_stmt",
    "build_tsquery",
    "channel_name",
    "retrieve_lexical_channel",
]
