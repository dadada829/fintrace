"""P2-2：`query_facts` —— 事实查询（P2 交付物第一项，ROADMAP）。

## 为什么它是个独立的模块而不是 store 的一个方法

P2-1 记录里的原话："A 类修完之前，`facts` 表不要对外提供查询 ——
现在的数据读出来可能拿到母公司单体口径。" 本轮（P2-1 + P2-4）之后
查询的前置已经清零，但这个函数仍然要替调用方守三件事：

1. **`scope` 必须可过滤**：VIE / 母公司单体表的候选故意不带 scope
   （不猜合并），合并口径与母公司口径**身份不同、值差一个数量级**
   （jpm 4,424,900 vs 710,044）。不给 scope 参数的查询会把两者一起
   返回 —— 可以，但结果里必须带 scope 字段，让调用方自己看见。
2. **排序确定性**：同一身份在库里只有一行（唯一索引六列保证），
   多条只出现在多期间 / 多 scope 时。排序规则写死：
   来源优先级（XBRL > rule > llm，与 Committer 的 `_EXTRACTOR_RANK`
   同源）→ confidence → period_end 倒序 → fact_id 正序。
   "拿到哪个取决于插入顺序"正是 P2-1 要消灭的东西。
3. **被更正的事实默认不可见**：`superseded_by IS NOT NULL` 是旧事实
   （更正公告场景，ADR-0021 §4 版本链），默认过滤；显式
   `include_superseded=True` 才返回。

## `source_chunk_id` 现在全 NULL

TODO P2-2 原文要求"同时补 source_chunk_id"。它填的是
`table_cells → chunks` 的映射（facts 的行片来源），需要一次库内回填 +
迁移，**本轮没有库环境**（开发库不可达），因此查询只透出该字段
（NULL 即"未回填"），回填留到有库会话——查得到比查得全优先，
NULL 不会让调用方误读成 0。

## 事务边界

与 `committer.py` / `store.py` 一致：**不 commit**，事务由调用方给。
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import Select, case, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.facts import Entity, Fact
from app.facts.authority import AUTHORITY_RANK, EXTRACTOR_RANK, FORMAT_RANK

# 来源优先级（ADR-0021 §3：XBRL / 官方数据 > 审计后报表 > 附注明细 > MD&A）。
# 与 `committer._EXTRACTOR_RANK` 同源同值 —— 两边各存一份是因为 committer
# 在写侧裁决、这里在读侧排序，共用一个常量会让"改了写侧忘了读侧"变成
# 一次静默的行为分叉；测试钉死两边一致。
_EXTRACTOR_RANK = EXTRACTOR_RANK


@dataclass(frozen=True)
class FactSource:
    """溯源坐标。`chunk_id` 为 None = 尚未回填（见模块 docstring）。"""

    table_ordinal: int
    row: int
    col: int
    cell_id: uuid.UUID | None
    chunk_id: uuid.UUID | None


@dataclass(frozen=True)
class FactView:
    """一条事实的查询视图 —— 下游（检索 / API / 人）直接消费的形态。

    口径五件套（scope / period_end / unit / scale / period_type）一个都不少：
    I5 要求"口径缺失不入推理"，查询层再把它们原样带出来。
    """

    fact_id: uuid.UUID
    entity_id: uuid.UUID
    metric_code: str
    scope: str
    period_type: str
    period_end: date
    period_start: date | None
    unit: str
    scale: int
    currency: str | None
    value: Decimal
    label: str
    extractor: str
    confidence: Decimal
    unit_source: str
    period_precision: str
    xbrl_agreement: str
    source: FactSource
    chosen_reason: str | None
    source_authority: str = "unknown"
    source_format: str = "unknown"

    @property
    def scaled_value(self) -> Decimal:
        """按 scale 还原的值（`value_num` 是不含量级的数字）。

        例：`value_num=416161, unit=million, scale=1000000` → 416,161,000,000。
        下游要做算术就用它；只做展示用 `value` + `unit`/`scale`。
        """
        return self.value * self.scale

    @property
    def is_inherited_unit(self) -> bool:
        """单位是从段落继承来的吗（TODO 5.6 遗留项，置信度低于表头自带）。"""
        return self.unit_source == "inherited"


def build_fact_query(
    *,
    entity_id: uuid.UUID,
    metric_code: str | None = None,
    period_end: date | None = None,
    scope: str | None = None,
    period_start: date | None = None,
    period_type: str | None = None,
    currency: str | None = None,
    include_superseded: bool = False,
) -> Select[tuple[Fact]]:
    """构造查询（纯函数，不执行）—— 单测通过编译校验语句形态。"""
    conditions = [Fact.entity_id == entity_id]
    if metric_code is not None:
        conditions.append(Fact.metric_code == metric_code)
    if period_end is not None:
        conditions.append(Fact.period_end == period_end)
    if scope is not None:
        conditions.append(Fact.scope == scope)
    if period_start is not None:
        conditions.append(Fact.period_start == period_start)
    if period_type is not None:
        conditions.append(Fact.period_type == period_type)
    if currency is not None:
        conditions.append(Fact.currency == currency)
    if not include_superseded:
        conditions.append(Fact.superseded_by.is_(None))

    rank = case(_EXTRACTOR_RANK, value=Fact.extractor, else_=0)
    authority = case(
        (Fact.extractor == "xbrl", 4),
        else_=case(AUTHORITY_RANK, value=Fact.source_authority, else_=0),
    )
    source_format = case(FORMAT_RANK, value=Fact.source_format, else_=0)
    return (
        select(Fact)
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


def to_view(fact: Fact) -> FactView:
    """ORM 行 → 查询视图（纯映射，单测直接覆盖）。"""
    return FactView(
        fact_id=fact.fact_id,
        entity_id=fact.entity_id,
        metric_code=fact.metric_code,
        scope=fact.scope,
        period_type=fact.period_type,
        period_end=fact.period_end,
        period_start=fact.period_start,
        unit=fact.unit,
        scale=fact.scale,
        currency=fact.currency,
        value=fact.value_num,
        label=fact.label,
        extractor=fact.extractor,
        confidence=fact.confidence,
        unit_source=fact.unit_source,
        period_precision=fact.period_precision,
        xbrl_agreement=fact.xbrl_agreement,
        source=FactSource(
            table_ordinal=fact.source_table_ordinal,
            row=fact.source_row,
            col=fact.source_col,
            cell_id=fact.source_cell_id,
            chunk_id=fact.source_chunk_id,
        ),
        chosen_reason=fact.chosen_reason,
        source_authority=fact.source_authority or "unknown",
        source_format=fact.source_format or "unknown",
    )


async def resolve_entity_id(session: AsyncSession, name: str) -> uuid.UUID | None:
    """按名字找 entity（e2e 脚本用 `Entity.name` 建的行）。找不到返回 None。"""
    return (
        await session.execute(select(Entity.entity_id).where(Entity.name == name))
    ).scalar_one_or_none()


async def query_facts(
    session: AsyncSession,
    *,
    entity_id: uuid.UUID,
    metric_code: str | None = None,
    period_end: date | None = None,
    scope: str | None = None,
    period_start: date | None = None,
    period_type: str | None = None,
    currency: str | None = None,
    include_superseded: bool = False,
    limit: int | None = None,
) -> list[FactView]:
    """查事实。**不 commit**（事务由调用方给）。

    约定：
    - 不带 `scope` = 两个口径都返回（各带 scope 字段），**不默认合并**；
    - 不带 `metric_code` / `period_end` = 不过滤该维；
    - 返回顺序确定（见模块 docstring），同参数同结果。
    """
    stmt = build_fact_query(
        entity_id=entity_id,
        metric_code=metric_code,
        period_end=period_end,
        scope=scope,
        period_start=period_start,
        period_type=period_type,
        currency=currency,
        include_superseded=include_superseded,
    )
    if limit is not None:
        stmt = stmt.limit(limit)
    rows: Sequence[Fact] = (await session.execute(stmt)).scalars().all()
    return [to_view(row) for row in rows]


__all__ = [
    "FactSource",
    "FactView",
    "build_fact_query",
    "query_facts",
    "resolve_entity_id",
    "to_view",
]
