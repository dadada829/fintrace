"""P3 Facts 查询适配层：带文档范围的 facts 查询（v1.3 方案 F-01）。

为什么不直接复用 `facts/query.py::query_facts`：它不接收 doc scope，
`FactView.source` 也不带 doc_id。P3 的硬门是"跨文档污染 = 0"
（§二十三），数值问题不允许"先 limit=1 再过滤"或查完再判范围。
本模块把允许文档集经 `Fact.source_cell_id → TableCell.cell_id →
TableCell.table_id → Table.table_id → Table.doc_id` **内连接**下推到
SQL，同时取出 `documents.file_hash`，让 hydration（§十四）拿得到
"来源文档 + hash"做最后一道范围复核。

内连接的语义是刻意为之：没有 `source_cell_id` 的旧行在范围查询里**不可见**——
无法证明来源的事实在本请求中就是缺席，而不是借其他报告的事实绕过范围
（F-01）。默认只查未 superseded 的事实（与 `query_facts` 同一约定）。
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import ColumnElement, Row, Select, case, or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.db.models.facts import Fact
from app.db.models.ingest import Document, Table, TableCell
from app.errors import RetrievalBudgetExhaustedError
from app.facts.authority import (
    AUTHORITY_RANK,
    AUTHORITY_REPLACEMENT_REASON,
    EXTRACTOR_RANK,
    FORMAT_RANK,
)
from app.facts.query import FactView, to_view
from app.rag.models import HistoricalFactRevision


@dataclass(frozen=True)
class ScopedFactView:
    """一条**已验证来源文档范围**的事实。

    `fact` 是 P2 查询视图（口径五件套齐全）；`doc_id`/`file_hash` 来自
    `documents`，供 EvidenceItem 的来源定位与 hydration 复核（F-01/§十四）。
    """

    fact: FactView
    doc_id: uuid.UUID
    file_hash: str
    source_version: int | None = None
    supersedes_id: uuid.UUID | None = None
    historical: bool = False

    @property
    def report_version(self) -> tuple[uuid.UUID, str, int | None]:
        return self.doc_id, self.file_hash, self.source_version

    @property
    def fact_id(self) -> uuid.UUID:
        return self.fact.fact_id

    @property
    def metric_code(self) -> str:
        return self.fact.metric_code

    @property
    def entity_id(self) -> uuid.UUID:
        return self.fact.entity_id

    @property
    def scope(self) -> str:
        return self.fact.scope

    @property
    def period_end(self) -> date:
        return self.fact.period_end

    @property
    def value(self) -> Decimal:
        return self.fact.value

    @property
    def scaled_value(self) -> Decimal:
        return self.fact.scaled_value

    @property
    def period_type(self) -> str:
        return self.fact.period_type

    @property
    def currency(self) -> str | None:
        return self.fact.currency

    @property
    def unit(self) -> str:
        return self.fact.unit

    @property
    def scale(self) -> int:
        return self.fact.scale

    @property
    def period_start(self) -> date | None:
        return self.fact.period_start

    @property
    def period_precision(self) -> str:
        return self.fact.period_precision

    def identity(self) -> tuple:
        """口径身份（entity/metric/scope/period/currency/unit/scale）。

        判"多个合法 fact 是同一身份还是不同身份"用同一把尺子（§五矩阵）。
        """
        return (
            self.fact.entity_id,
            self.fact.metric_code,
            self.fact.scope,
            self.fact.period_type,
            self.fact.period_start,
            self.fact.period_end,
            self.fact.currency,
            self.fact.unit,
            self.fact.scale,
        )


def _historical_fact_exists(revisions: Sequence[HistoricalFactRevision]) -> ColumnElement[bool]:
    successor = aliased(Fact)
    successor_cell = aliased(TableCell)
    successor_table = aliased(Table)
    successor_doc = aliased(Document)
    return (
        select(successor.fact_id)
        .join(successor_cell, successor.source_cell_id == successor_cell.cell_id)
        .join(successor_table, successor_cell.table_id == successor_table.table_id)
        .join(successor_doc, successor_table.doc_id == successor_doc.doc_id)
        .where(
            successor.fact_id == Fact.superseded_by,
            successor.chosen_reason == AUTHORITY_REPLACEMENT_REASON,
            successor_doc.supersedes_id == Document.doc_id,
            successor_doc.version == Document.version + 1,
            tuple_(
                Document.doc_id, Document.file_hash, successor_doc.doc_id, successor_doc.file_hash
            ).in_(
                [
                    (r.original_doc_id, r.original_hash, r.successor_doc_id, r.successor_hash)
                    for r in revisions
                ]
            ),
            Fact.period_precision == "exact",
            successor.period_precision == "exact",
            Fact.xbrl_agreement != "mismatch",
            successor.xbrl_agreement != "mismatch",
            TableCell.value_num == Fact.value_num,
            successor_cell.value_num == successor.value_num,
            successor.entity_id == Fact.entity_id,
            successor.metric_code == Fact.metric_code,
            successor.scope == Fact.scope,
            successor.period_type == Fact.period_type,
            successor.period_start.is_not_distinct_from(Fact.period_start),
            successor.period_end == Fact.period_end,
            successor.unit == Fact.unit,
            successor.scale == Fact.scale,
            successor.currency.is_not_distinct_from(Fact.currency),
        )
        .correlate(Fact, Document, TableCell)
        .exists()
    )


def build_scoped_fact_query(
    *,
    allowed_doc_ids: frozenset[uuid.UUID],
    entity_id: uuid.UUID | None = None,
    metric_code: str | None = None,
    period_end: date | None = None,
    period_start: date | None = None,
    scope: str | None = None,
    period_type: str | None = None,
    currency: str | None = None,
    include_superseded: bool = False,
    historical_revisions: Sequence[HistoricalFactRevision] = (),
) -> Select[tuple[Fact, uuid.UUID, str]]:
    """构造事实查询（纯函数，单测编译校验语句形态，不执行）。

    排序与 `facts/query.py::build_fact_query` 逐条一致（来源权威度 →
    格式 → 抽取器 → confidence → period_end 倒序 → fact_id 正序）——
    读侧候选序必须确定，这是 P2-1 定下的纪律，范围查询不能另起一套。
    """
    if not allowed_doc_ids:
        raise ValueError("allowed_doc_ids 为空：空集合不是全库（方案 F-01）")
    conditions: list[ColumnElement[bool]] = [Table.doc_id.in_(allowed_doc_ids)]
    if entity_id is not None:
        conditions.append(Fact.entity_id == entity_id)
    if metric_code is not None:
        conditions.append(Fact.metric_code == metric_code)
    if period_end is not None:
        conditions.append(Fact.period_end == period_end)
    if period_start is not None:
        conditions.append(Fact.period_start == period_start)
    if scope is not None:
        conditions.append(Fact.scope == scope)
    if period_type is not None:
        conditions.append(Fact.period_type == period_type)
    if currency is not None:
        conditions.append(Fact.currency == currency)
    if not include_superseded:
        active = Fact.superseded_by.is_(None)
        conditions.append(
            or_(active, _historical_fact_exists(historical_revisions))
            if historical_revisions
            else active
        )

    rank = case(EXTRACTOR_RANK, value=Fact.extractor, else_=0)
    authority = case(
        (Fact.extractor == "xbrl", 4),
        else_=case(AUTHORITY_RANK, value=Fact.source_authority, else_=0),
    )
    source_format = case(FORMAT_RANK, value=Fact.source_format, else_=0)
    return (
        select(Fact, Document.doc_id, Document.file_hash)
        .join(TableCell, Fact.source_cell_id == TableCell.cell_id)
        .join(Table, TableCell.table_id == Table.table_id)
        .join(Document, Table.doc_id == Document.doc_id)
        .where(*conditions)
        .order_by(
            authority.desc(),
            source_format.desc(),
            rank.desc(),
            Fact.confidence.desc(),
            Fact.period_end.desc(),
            Fact.fact_id.asc(),
        )
    )


async def query_facts_scoped(
    session: AsyncSession,
    *,
    allowed_doc_ids: frozenset[uuid.UUID],
    entity_id: uuid.UUID | None = None,
    metric_code: str | None = None,
    period_end: date | None = None,
    period_start: date | None = None,
    scope: str | None = None,
    period_type: str | None = None,
    currency: str | None = None,
    include_superseded: bool = False,
    historical_revisions: Sequence[HistoricalFactRevision] = (),
    limit: int | None = None,
    deadline_monotonic: float | None = None,
) -> list[ScopedFactView]:
    """按文档范围查事实。**不 commit**（事务由调用方给，与 P2 一致）。

    先范围、后 limit：不允许把 `limit` 下推到范围过滤之前（F-01 的
    "不能先 limit=1 再做文档过滤"）。

    `deadline_monotonic` 是 `time.monotonic()` 口径的子预算截止时刻。探针的
    装载是**顺序多次查询**（直查 / 两期比较 / 公式全量输入），不设守卫时
    前几条慢 SQL 就能吃掉整条请求的预算，后面的 rerank 与 hydration 一点
    时间都不剩。预算已尽就抛 `RetrievalBudgetExhaustedError`——见该类说明：
    超时不该伪装成"证据不足"。
    """
    if deadline_monotonic is not None and time.monotonic() >= deadline_monotonic:
        raise RetrievalBudgetExhaustedError(
            "结构化探针子预算已耗尽：不再发起事实查询（ADR-0013）",
            details={"metric_code": metric_code, "scope_docs": len(allowed_doc_ids)},
        )
    stmt = build_scoped_fact_query(
        allowed_doc_ids=allowed_doc_ids,
        entity_id=entity_id,
        metric_code=metric_code,
        period_end=period_end,
        period_start=period_start,
        scope=scope,
        period_type=period_type,
        currency=currency,
        include_superseded=include_superseded,
        historical_revisions=historical_revisions,
    )
    if limit is not None:
        stmt = stmt.limit(limit)
    rows: Sequence[Row[tuple[Fact, uuid.UUID, str, int, uuid.UUID | None]]] = (
        await session.execute(stmt.add_columns(Document.version, Document.supersedes_id))
    ).all()
    return [
        ScopedFactView(
            fact=to_view(fact),
            doc_id=doc_id,
            file_hash=file_hash,
            source_version=version,
            supersedes_id=supersedes_id,
            historical=bool(
                historical_revisions and not include_superseded and fact.superseded_by is not None
            ),
        )
        for fact, doc_id, file_hash, version, supersedes_id in rows
    ]


__all__ = [
    "ScopedFactView",
    "build_scoped_fact_query",
    "query_facts_scoped",
]
