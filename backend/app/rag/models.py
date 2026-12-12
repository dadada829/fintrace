"""P3 检索层的类型与契约（v1.3 方案 §三～§五、§十五/附录 A）。

本模块承载三类东西：

1. **Query Analysis 的输出形态**（`ParsedQuery` / `QueryConstraints`）——
   方案 §三 的统一约束对象与 F-01 的`allowed_doc_ids`；
2. **结构化探针的结果形态**（`StructuredOutcome`）——方案 §五 行为矩阵
   每条路径的落点；
3. **数值载体不变量的最小可测 schema**（`NumericSlot` / `NumericCarrier`）——
   "任何答案数值只能由已提交事实、确定性计算或带口径的表格证据承载"
   （方案 §五、F-02）在代码层的强制点。

正式 EvidenceBundle 待 ADR-0029 拍板后形成（方案 §十五）；本模块的类型
按其拟定，采纳前保持稳定，不中途改公开签名。
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.facts.models import PeriodPrecision, PeriodType, Scope

#: 单路默认召回数（§十的起点，不是定值；只在冻结 train/dev 上调并绑定配置版本）。
#: 收敛到这里的理由：`fanout` 的编排表与 `lexical` / `vector` 的单路调用都需要
#: 同一个默认值，三处各写一遍数字必然漂移——曾经 `lexical` 的默认值写死 40，
#: 而 table 空间按表只有 30，单路直调与四路编排的 `requested` 会对不上，
#: 缺额诊断（`returned < requested`）跟着失真。
NARRATIVE_DEFAULT_LIMIT = 40
TABLE_DEFAULT_LIMIT = 30


class Intent(StrEnum):
    """查询意图（方案 §三 四类）。路由只由确定性层判定（§四/R-07）。"""

    FACT_QUERY = "fact_query"
    COMPUTE = "compute"
    TEXT_EVIDENCE = "text_evidence"
    DIAGNOSTIC = "diagnostic"


class RouteChannel(StrEnum):
    """结构化探针后的去向（方案 §五 矩阵 + F-02 四条路径）。"""

    FACTS = "facts"
    CALCULATION = "calculation"
    COMPOSITE = "composite"  # facts/calc 作辅助 + 文本四路（解释/诊断题）
    TABLE_FALLBACK = "table_fallback"  # metric 在字典但 fact 缺席，或科目未收录
    TEXT_RETRIEVAL = "text_retrieval"
    CLARIFY = "clarify"  # 身份歧义 / 输入不可计算 / 缺 entity 等，返回可澄清缺口


class ProbeReason(StrEnum):
    """探针判定原因码（进入 EvidenceBundle 的 reason 词汇表）。"""

    UNIQUE_FACT = "unique_fact"
    FACT_ABSENT = "fact_absent"
    AMBIGUOUS_IDENTITY = "ambiguous_identity"
    CONFLICTING_VALUES = "conflicting_values"
    METRIC_UNKNOWN = "metric_unknown"
    MISSING_INPUTS = "missing_inputs"
    MISSING_PRIOR = "missing_prior"
    PERIOD_INCOMPARABLE = "period_incomparable"
    IDENTITY_MISMATCH = "identity_mismatch"  # entity/scope/currency/unit/scale 不一致
    ZERO_DENOMINATOR = "zero_denominator"
    NON_POSITIVE_BASE = "non_positive_base"
    UNSUPPORTED_OPERATOR = "unsupported_operator"
    UNSUPPORTED_EXPRESSION = "unsupported_expression"
    OUTPUT_UNIT_UNKNOWN = "output_unit_unknown"
    OUTPUT_UNIT_CONVERSION_UNSUPPORTED = "output_unit_conversion_unsupported"
    MISSING_ENTITY = "missing_entity"
    CALCULATED = "calculated"
    TEXT_EVIDENCE = "text_evidence"
    DIAGNOSTIC = "diagnostic"
    AUTHORITY_MISMATCH = "authority_mismatch"  # P2 权威第二来源校验不符（F-04 计算输入同样适用）


class ComparisonKind(StrEnum):
    """比较算子（确定性白名单；白名单外 = UNSUPPORTED_OPERATOR）。"""

    YOY = "yoy"  # 同比
    SEQUENTIAL = "sequential"  # 环比
    ABSOLUTE_DELTA = "absolute_delta"
    SHARE = "share"  # 占比


ANNUAL_YOY_FORMULA = "(current - base) / base"


def annual_comparison_value(current: Decimal, base: Decimal, *, delta: bool) -> Decimal | None:
    if base <= 0:
        return None
    difference = current - base
    return difference if delta else difference / base


class NumericCarrier(StrEnum):
    """答案数值的合法载体（方案 §五 数值载体不变量）。"""

    COMMITTED_FACT = "committed_fact"
    DETERMINISTIC_CALC = "deterministic_calc"
    TABLE_CELL = "table_cell"


class ResolutionSource(StrEnum):
    """维度解析来源（F-01：每个维度的来源必须可追溯）。"""

    EXPLICIT = "explicit"  # 调用方显式输入
    RULE = "rule"  # 确定性规则解析
    DOC_METADATA = "doc_metadata"  # 已验证的文档元数据
    MODEL_CANDIDATE = "model_candidate"  # 通过服务端白名单复核的意图候选
    MISSING = "missing"
    AMBIGUOUS = "ambiguous"


def is_week_based_annual_duration(period_start: date, period_end: date) -> bool:
    return (period_end - period_start).days in {52 * 7 - 1, 53 * 7 - 1}


@dataclass(frozen=True)
class PeriodWindow:
    """一个明确的期间窗。`precision` 区分"申报原文写全了"与"按年份补全"。"""

    period_type: PeriodType | None
    period_start: date | None
    period_end: date
    precision: PeriodPrecision

    def __post_init__(self) -> None:
        if self.period_start is not None and self.period_start > self.period_end:
            raise ValueError("期间起点不能晚于期末")

    @property
    def has_annual_week_length(self) -> bool:
        """Whether the window has a possible 52- or 53-week fiscal duration."""
        return (
            self.period_type is PeriodType.DURATION
            and self.period_start is not None
            and is_week_based_annual_duration(self.period_start, self.period_end)
        )


@dataclass(frozen=True)
class Comparison:
    """比较题的另一半约束（方案 §三：同比题分别记录两期约束）。

    `output` 是问句的**输出目标语义**（F-06）：`rate` = 增长率（默认），
    `delta` = 增长额/增量。语义在解析层随算子一起记录，执行层不再默认
    比率——"同比增长额"只记同比算子会把它答成百分比。
    """

    kind: ComparisonKind
    base_period: PeriodWindow | None  # 规则可推导才填；填不出留 None 交给探针
    output: str = "rate"  # rate / delta（问句语义；非法值由执行层拒绝）


@dataclass(frozen=True)
class LLMEnrichment:
    """LLM 补充（方案 §四：只服务开放语言问题的文本检索关键词）。

    **不得改变确定性路由、不得覆盖显式约束、不得让未解析的数值问题
    自动进入文本答数路径**——由 `query_analysis.analyze` 强制，本类型
    只是承载容器。
    """

    keywords: tuple[str, ...] = ()
    candidate_metrics: tuple[str, ...] = ()
    model: str = ""


@dataclass(frozen=True, slots=True)
class HistoricalFactRevision:
    """An authorized report replacement whose successor was unavailable at cutoff."""

    original_doc_id: uuid.UUID
    original_hash: str
    successor_doc_id: uuid.UUID
    successor_hash: str


@dataclass(frozen=True)
class QueryConstraints:
    """统一约束对象（方案 §三 / F-01）。

    `allowed_doc_ids` **不允许为空**：空集合不是"全库"，是调用方的参数
    错误——由 `__post_init__` 直接拒绝，不做默认放宽。
    """

    allowed_doc_ids: frozenset[uuid.UUID]
    entity_id: uuid.UUID | None = None
    entity_name: str | None = None
    metric_code: str | None = None
    scope: Scope | None = None
    period: PeriodWindow | None = None
    currency: str | None = None
    historical_fact_revisions: tuple[HistoricalFactRevision, ...] = ()

    def __post_init__(self) -> None:
        if not self.allowed_doc_ids:
            raise ValueError(
                "allowed_doc_ids 为空：空集合不是全库（方案 F-01）；调用方必须显式给出允许文档集"
            )


@dataclass(frozen=True)
class ParsedQuery:
    """Query Analysis 的产物。路由字段（intent/constraints）与 LLM 提示无关。"""

    query: str
    intent: Intent
    constraints: QueryConstraints
    comparison: Comparison | None = None
    looks_numeric: bool = False
    sources: Mapping[str, ResolutionSource] = field(default_factory=dict)
    llm_enrichment: LLMEnrichment | None = None
    unsupported_expression: bool = False
    requested_output_unit: str | None = None
    calculation_formula: str | None = None  # Set only by a server-side profile.
    a_share_annual_yoy: bool = False  # Set only by a server-side profile.
    a_share_report_column_fact: bool = False  # Set only for reviewed rule inputs.
    annual_trend_reports: tuple[
        tuple[int, uuid.UUID], ...
    ] = ()  # Ordered, server-admitted reports.


@dataclass(frozen=True)
class NumericSlot:
    """答案数值槽——数值载体不变量的强制点（方案 §五、F-02）。

    载体与来源**互证**：类型合法只是必要条件，还必须带相应的
    fact_id / 公式与输入 / 单元格定位符。给任意 narrative 补一个坐标
    不能成为合法数值载体。
    """

    value: Decimal
    unit: str
    scale: int
    currency: str | None
    carrier: NumericCarrier
    doc_id: uuid.UUID | None = None
    file_hash: str | None = None
    fact_id: uuid.UUID | None = None
    calc_formula: str | None = None
    input_fact_ids: tuple[uuid.UUID, ...] = ()
    cell_locator: str | None = None

    def __post_init__(self) -> None:
        if not self.value.is_finite():
            raise ValueError("答案数值必须有限")
        if self.scale <= 0:
            raise ValueError("scale 必须为正")
        if self.carrier is NumericCarrier.COMMITTED_FACT and (
            self.fact_id is None or self.doc_id is None
        ):
            raise ValueError("committed_fact 槽必须带 fact_id 与来源文档")
        if self.carrier is NumericCarrier.DETERMINISTIC_CALC and (
            not self.calc_formula or not self.input_fact_ids
        ):
            raise ValueError("deterministic_calc 槽必须带公式与全部输入 fact_id")
        if self.carrier is NumericCarrier.TABLE_CELL and (
            not self.cell_locator or self.doc_id is None
        ):
            raise ValueError("table_cell 槽必须带单元格稳定定位符与来源文档")


@dataclass(frozen=True)
class StructuredOutcome:
    """结构化探针的判定（方案 §五 矩阵的返回值）。

    `channel` 决定后续流程去向；`numeric` 只在确定性路径上出现；
    `candidates` 承载 ambiguous / conflicting 的候选描述，供 P4 澄清或
    P5 数据质量核查。

    `input_facts` 是**确定性计算的全部输入事实视图**（含平均余额展开等
    不在 `facts` 里的输入）：EvidenceBundle 的 calc item 要带全部输入的
    来源片段（ADR-0029 §2：Calc 可涉及多个文档，不能用一个虚构的单来源
    覆盖全部输入）。直接事实题/文本题为空。
    """

    channel: RouteChannel
    reason: ProbeReason
    facts: tuple = ()  # tuple[app.rag.facts_scope.ScopedFactView, ...]（避免环依）
    calc: object | None = None  # app.facts.calculations.CalculationResult | GrowthResult
    numeric: NumericSlot | None = None
    candidates: tuple[str, ...] = ()
    reason_detail: str = ""
    input_facts: tuple = ()  # tuple[ScopedFactView, ...] calc 全部输入（含平均余额展开）


__all__ = [
    "NARRATIVE_DEFAULT_LIMIT",
    "TABLE_DEFAULT_LIMIT",
    "Comparison",
    "ComparisonKind",
    "Intent",
    "LLMEnrichment",
    "NumericCarrier",
    "NumericSlot",
    "ParsedQuery",
    "PeriodWindow",
    "ProbeReason",
    "QueryConstraints",
    "ResolutionSource",
    "RouteChannel",
    "StructuredOutcome",
]
