"""L3 事实层的 ORM 模型（P2，ADR-0021）。

与本模块其他文件的分工：`app/facts/` 是**抽取逻辑**（不碰库），
这里是**表结构**。连接两者的是 `app/facts/committer.py` 的 `commit_facts()` ——
事实的唯一落盘入口。

五张表的关系（ADR-0012 的分层：L3 只依赖 L1/L2，不依赖 rag）：

```text
documents ──< tables ──< table_cells ──< facts        （source_cell_id 溯源）
metric_dict ──< facts                                 （classifies）
xbrl_facts ──(映射)── concept_map ── metric_dict       （交叉校验的第二来源）
抽不出的事实 ──> fact_gaps                            （I5 的落地）
```

口径枚举与 `app/facts/models.py` **同源不同职责**：facts 侧是"抽取结果"
（字段可空，空 = 未解析，进 fact_gaps），db 侧是"落库约束"（NOT NULL + CHECK）。
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

import sqlalchemy as sa
from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, enum_column


class UnitSource(StrEnum):
    """单位来自表头自带还是从段落继承（TODO 5.6 遗留项，ADR-0021 §2）。

    必须落库的理由：继承来的单位置信度低于表头自带的，P2 做冲突消解时
    要能给前者降权；不区分就退化成"看起来一样可信"。
    """

    TABLE = "table"
    INHERITED = "inherited"


class PeriodPrecision(StrEnum):
    """期间精度：`exact` = 表里写全了月日；`year` = 只有年份，12-31 是补的。

    MSFT 财年 6 月底：只写 `2025` 时补出的 `2025-12-31` 是**错的**。
    不标这个精度，下游无法区分"表里写的"和"我们补的"。
    """

    EXACT = "exact"
    YEAR = "year"


class Agreement(StrEnum):
    """与独立来源（XBRL / 官方数据）比对的结果。四值与 ARCHITECTURE §5.3 一致。"""

    MATCH = "match"
    MISMATCH = "mismatch"
    ROUNDING_DIFF = "rounding_diff"
    NO_DATA = "no_data"


class Entity(Base):
    """标的公司（补 P0 遗留的 schema 空洞）。

    ARCHITECTURE §5.3 的 ER 图一直有它、`facts.entity_id` 的说明写着"标的公司"，
    但 ADR-0012 的表清单里没有它、迁移里也从未建过 —— P2 建 facts 时第一次撞上
    （`relation "entities" does not exist`）。字段取最小集：标识 + 上市地 + 报告币种。

    `cik` 唯一但可空：SEC 用 CIK，A 股/港股没有 CIK。**不猜报告币种** ——
    抽不出来就 NULL，让 P2 的口径校验去处理（与 `TableData.currency` 同一纪律）。
    """

    __tablename__ = "entities"

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    cik: Mapped[str | None] = mapped_column(String(32), nullable=True, unique=True)
    ticker: Mapped[str | None] = mapped_column(String(32), nullable=True)
    market: Mapped[str | None] = mapped_column(String(8), nullable=True)
    reporting_currency: Mapped[str | None] = mapped_column(String(10), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (Index("ix_entities_name", "name"),)


class MetricDict(Base):
    """指标字典（参考数据）。由 `app.facts.metric_dict.all_metrics()` 播种。

    刻意**不进运行时匹配路径**：匹配在 Python 里做（`match_metric`），
    字典拆到库里会多一条"库与代码不一致"的失效路径（ADR-0014 的教训）。
    表存在的意义是给人看、给 SQL join、给 P2 之后的口径覆盖度报告。
    """

    __tablename__ = "metric_dict"

    code: Mapped[str] = mapped_column(String(64), primary_key=True)
    name_cn: Mapped[str] = mapped_column(String(128), nullable=False)
    name_en: Mapped[str] = mapped_column(String(256), nullable=False)
    statement: Mapped[str] = mapped_column(String(32), nullable=False)
    period_type: Mapped[str] = mapped_column(String(32), nullable=False)
    # 归一化后的匹配形态（见 app/facts/metric_dict.py 的 normalize_label）
    aliases: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    is_computed: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=False, server_default=sa.false()
    )
    calc_formula: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (Index("ix_metric_dict_aliases", "aliases", postgresql_using="gin"),)


class Fact(Base):
    """一条事实。口径五列 NOT NULL 是 I5 的数据库层强制（ADR-0021 §2）。"""

    __tablename__ = "facts"

    fact_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.entity_id"), nullable=False
    )
    metric_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("metric_dict.code"), nullable=False
    )

    # ---- 口径三元组（+ 期间）：全部 NOT NULL ----
    scope: Mapped[str] = mapped_column(String(16), nullable=False)
    period_type: Mapped[str] = mapped_column(String(16), nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    unit: Mapped[str] = mapped_column(String(50), nullable=False)
    scale: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str | None] = mapped_column(String(10), nullable=True)

    # ---- 值与溯源 ----
    value_num: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    source_cell_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("table_cells.cell_id"), nullable=False
    )
    source_chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chunks.chunk_id"), nullable=True
    )
    # 人类可读坐标（排查用）：source_cell_id 是 UUID，肉眼不可读
    source_table_ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    source_row: Mapped[int] = mapped_column(Integer, nullable=False)
    source_col: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # ---- 来源与置信 ----
    extractor: Mapped[str] = mapped_column(String(16), nullable=False, default="rule")
    confidence: Mapped[Decimal] = mapped_column(
        Numeric(3, 2), nullable=False, default=Decimal("0.5")
    )
    unit_source: Mapped[str] = mapped_column(
        enum_column(UnitSource, "unit_source"), nullable=False, default=UnitSource.TABLE.value
    )
    period_precision: Mapped[str] = mapped_column(
        enum_column(PeriodPrecision, "period_precision"),
        nullable=False,
        default=PeriodPrecision.EXACT.value,
    )
    xbrl_agreement: Mapped[str] = mapped_column(
        enum_column(Agreement, "xbrl_agreement"), nullable=False, default=Agreement.NO_DATA.value
    )

    # ---- 版本与冲突 ----
    superseded_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("facts.fact_id"), nullable=True
    )
    chosen_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        # 同一标的同一指标同一期间同一口径只应有一个值（ADR-0021 §3）。
        # 违例不静默覆盖：Facts Committer 记 chosen_reason 并保留先到者。
        UniqueConstraint(
            "entity_id",
            "metric_code",
            "period_end",
            "scope",
            "unit",
            "scale",
            name="uq_facts_identity",
        ),
        Index("ix_facts_lookup", "entity_id", "metric_code", "period_end", "scope"),
    )


class FactGap(Base):
    """抽不出事实的诊断记录（I5：缺口径不进 facts，但必须能查为什么）。"""

    __tablename__ = "fact_gaps"

    gap_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.entity_id"), nullable=True
    )
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.doc_id"), nullable=True
    )
    metric_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    label: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # 缺口类型：missing() 的字段名（value / scope / unit …）+ 自由文本 reason
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    missing_fields: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    source_table_ordinal: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_row: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (Index("ix_fact_gaps_entity_metric", "entity_id", "metric_code"),)


class XbrlFact(Base):
    """SEC XBRL 官方事实（独立可信的第二来源，ARCHITECTURE §5.3）。"""

    __tablename__ = "xbrl_facts"

    xbrl_fact_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.entity_id"), nullable=False
    )
    concept: Mapped[str] = mapped_column(String(256), nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    value_num: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    unit: Mapped[str] = mapped_column(String(50), nullable=False)
    scale: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    currency: Mapped[str | None] = mapped_column(String(10), nullable=True)
    fiscal_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fiscal_period: Mapped[str | None] = mapped_column(String(8), nullable=True)
    form: Mapped[str | None] = mapped_column(String(16), nullable=True)
    filed_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    raw: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "entity_id", "concept", "period_end", "unit", "scale", name="uq_xbrl_facts_identity"
        ),
    )


class ConceptMap(Base):
    """XBRL concept ↔ metric_code 的映射表（ADR-0021 §1）。

    设计为可扩展配置而非硬编码：ROADMAP P2 的风险登记写着"口径映射是脏活"，
    值得单独一张表，并且允许一个 concept 映射到多个指标（它是多个指标的原料）。
    """

    __tablename__ = "concept_map"

    concept: Mapped[str] = mapped_column(String(256), primary_key=True)
    metric_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("metric_dict.code"), primary_key=True
    )
    # exact（concept 与科目一一对应）/ derived（需要单位或符号换算）
    mapping: Mapped[str] = mapped_column(String(16), nullable=False, default="exact")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


__all__ = [
    "Agreement",
    "ConceptMap",
    "Fact",
    "FactGap",
    "MetricDict",
    "PeriodPrecision",
    "UnitSource",
    "XbrlFact",
]
