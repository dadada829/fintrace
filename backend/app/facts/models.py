"""P2 事实层：口径三元组与抽取结果的数据模型。

## 为什么口径是"一等公民"

ARCHITECTURE §5.3 定死：`facts` 的 `scope` / `period_type` / `unit` / `scale` /
`period_end` 全部 NOT NULL，抽不出来就**不写 facts**，改写 `fact_gaps`。
所以本层的类型系统要把"抽不出来"表达成**可判定的空**，而不是默认值：

- `FactCandidate` 的每个口径字段都允许 `None`，`None` 的含义是"未解析"；
- 调用方（Facts Committer）按 `is_complete()` 决定写 facts 还是 fact_gaps；
- **任何字段都没有"猜一个默认值"的分支** —— 猜出来的口径比缺口更危险
  （一个错误的 `scope=consolidated` 会让母公司单体报表的数字冒充合并口径）。

与 ARCHITECTURE §5.3 的表结构对应（`fact_id` / `entity_id` 由落库层生成）。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.ingest.models import StatementKind


class Scope(StrEnum):
    """合并 / 母公司。ADR-0012 与 ARCHITECTURE §5.3 的两值口径。

    为什么值得单列一个枚举：2026-09-20 的多样本检索实测抓到"公司对、报表错"——
    GS 的母公司单体报表片排第 27，而合并口径的正确答案排 404。
    数字是真的，口径是错的，检索层治不了，只能在事实层隔离。
    """

    CONSOLIDATED = "consolidated"
    PARENT = "parent"


class PeriodType(StrEnum):
    """期间类型。区分"期末余额"与"期间发生额"是勾稽校验的前提（P2 任务清单）。"""

    POINT_IN_TIME = "point_in_time"
    DURATION = "duration"
    AVERAGE = "average"


class ExtractorKind(StrEnum):
    """这条事实由谁产出。`rule` 之外的两个在 P2 后续落地（ARCHITECTURE §5.3）。"""

    RULE = "rule"
    LLM = "llm"
    XBRL = "xbrl"


class Agreement(StrEnum):
    """与独立来源（XBRL / 官方数据）比对的结果。ARCHITECTURE §5.3 的四值。"""

    MATCH = "match"
    MISMATCH = "mismatch"
    ROUNDING_DIFF = "rounding_diff"
    NO_DATA = "no_data"


class UnitSource(StrEnum):
    """单位来自表头自带还是从段落继承（TODO 5.6 遗留项，ADR-0021 §2）。

    必须落库的理由：继承来的单位置信度低于表头自带的，P2 做冲突消解时
    要能给前者降权；不区分就退化成"看起来一样可信"。

    **住在领域层而不是 db 层**（2026-09-23 F-06）：这两个值是 `FactCandidate`
    的显式字段（原来由 committer 从 confidence 阈值推导，见该字段注释），
    db 层从这边 import —— 存储词汇由领域层拥有，方向才是对的。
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


# 报表类型 → 期间类型的默认映射。只对"整张表就是一张报表"成立；
# 附注表（other）不在此列，它们的 period_type 由表头判定。
_PERIOD_TYPE_BY_KIND: dict[StatementKind, PeriodType] = {
    StatementKind.BALANCE_SHEET: PeriodType.POINT_IN_TIME,
    StatementKind.INCOME_STATEMENT: PeriodType.DURATION,
    StatementKind.CASH_FLOW: PeriodType.DURATION,
}


def default_period_type(kind: StatementKind) -> PeriodType | None:
    """按报表类型给期间类型；`other` 返回 None（不猜）。"""
    return _PERIOD_TYPE_BY_KIND.get(kind)


@dataclass(frozen=True)
class MetricDef:
    """指标字典的一条。`aliases` 是**归一化后**的匹配形态（见 `normalize_label`）。

    `exclude` 是排除短语（同样归一化、词边界匹配）：标签命中了别名、
    **同时**命中任一排除短语时，该指标对这个标签不成立，匹配继续往下找。
    治的是"同名不同数"——实测（`docs/reviews/2026-09-22-p2-facts-e2e.md` §2）:
    后缀变体行（`Total liabilities, mezzanine equity and equity`）会以
    `total liabilities` 前缀命中"负债合计"，而那个数其实是负债+夹层+权益三者的合计。
    """

    code: str
    name_cn: str
    name_en: str
    statement: StatementKind
    period_type: PeriodType
    aliases: tuple[str, ...]
    exclude: tuple[str, ...] = ()
    # 比例类指标由其他事实计算得出（`calc_formula` 描述），不从表格直接抽取。
    is_computed: bool = False
    calc_formula: str | None = None

    def __post_init__(self) -> None:
        if self.is_computed and not self.calc_formula:
            raise ValueError(f"{self.code} 标记为可计算却缺少 calc_formula")


@dataclass(frozen=True)
class ExtractionGap:
    """一条**抽取层缺口**：这个行/表根本没产出候选，原因在现场就能说清。

    与 `FactCandidate` 的 gap 路径分工：那边是"候选有了但口径不全"（Committer
    写 `fact_gaps`），这边是"标签未匹配 / 报表类型不符 / 期间列未识别 /
    行内无可归属期间的数值"（2026-09-23 审查 F-02 之前这些只留在内存里）。

    `table_ordinal` 必带：`fact_gaps` 按文档归集缺口，没有出处的缺口落库也查不回来。
    `row` 可空：表级缺口（整张表不抽 / 期间未识别）没有行，`None` 不是"默认 0"。
    """

    label: str
    reason: str
    table_ordinal: int
    row: int | None = None


@dataclass(frozen=True)
class FactCandidate:
    """一条**待落库的事实**。口径字段为 None 表示未解析——不是"默认值"。

    `source_cell` 是 `(row_idx, col_idx)`，指向抽取出该值的格子；
    落库时由调用方映射为 `table_cells` 的主键（ARCHITECTURE §5.3 的 `source_cell_id`）。
    """

    metric_code: str
    value: Decimal | None
    source_table_ordinal: int
    source_cell: tuple[int, int] | None = None
    label: str = ""
    header_path: tuple[str, ...] = ()
    period_end: date | None = None
    period_start: date | None = None
    period_type: PeriodType | None = None
    scope: Scope | None = None
    unit: str | None = None
    scale: int | None = None
    currency: str | None = None
    extractor: ExtractorKind = ExtractorKind.RULE
    # 期间精度与单位来源（F-06：**显式字段，不再由 confidence 阈值推导**）。
    # 修复前 committer 写 `unit_source` / `period_precision` 时看
    # `confidence < 0.8` —— 一个数同时决定两个语义字段，任何以非期间原因降
    # confidence 的抽取（通道 B）都会顺带错标两者。None = 未标记（外部候选
    # 忘记给），committer 据此写 fact_gaps 而不是猜一个值。
    period_precision: PeriodPrecision | None = None
    unit_source: UnitSource | None = None
    confidence: Decimal = field(default_factory=lambda: Decimal("0.5"))
    xbrl_agreement: Agreement = Agreement.NO_DATA
    source_authority: str = "unknown"
    source_format: str = "unknown"
    source_concept: str | None = None

    def is_complete(self) -> bool:
        """能否写 `facts`。缺任何一项口径 → 走 `fact_gaps`（ARCHITECTURE 的硬约束）。"""
        return not self.missing()

    def missing(self) -> tuple[str, ...]:
        """缺口清单（写 `fact_gaps` 的 `reason` 用，便于按缺口类型统计）。"""
        gaps: list[str] = []
        if self.value is None:
            gaps.append("value")
        elif not self.value.is_finite():
            gaps.append("finite_value")
        if self.period_end is None:
            gaps.append("period_end")
        if self.period_type is None:
            gaps.append("period_type")
        if self.scope is None:
            gaps.append("scope")
        if self.unit is None:
            gaps.append("unit")
        if self.scale is None:
            gaps.append("scale")
        elif self.scale <= 0:
            gaps.append("positive_scale")
        # currency 与 unit/scale 同为口径五件套，`facts.currency` 列也是可空的：
        # 缺币种的候选以前能过 `is_complete()` 落库，而读侧的
        # `facts/validation.py` 与 `facts/calculations.py` 都把"缺币种"判成不可用
        # ——写入门宽于使用门，同一个字段在写和读两边答案相反。补上之后，
        # 缺币种与缺单位走同一条路：写 fact_gaps，不写 facts。
        #
        # 独立 `if`，不并进上面 scale 的 if/elif：`scale<=0` 与 `currency=None`
        # 是两个独立缺口，合成一个分支会让"scale=0 且 currency 齐备"漏报
        # （第一版就是这么写错的，靠 mypy 的 operator 报错才暴露出来）。
        if self.currency is None:
            gaps.append("currency")
        if self.source_cell is None:
            gaps.append("source_cell")
        elif any(index < 0 for index in self.source_cell):
            gaps.append("valid_source_cell")
        if not self.confidence.is_finite() or not Decimal(0) <= self.confidence <= Decimal(1):
            gaps.append("valid_confidence")
        if self.period_start is not None and (
            self.period_end is None
            or self.period_start > self.period_end
            or self.period_type == PeriodType.POINT_IN_TIME
        ):
            gaps.append("valid_period_start")
        return tuple(gaps)

    @property
    def identity(self) -> tuple[object, ...]:
        return (
            self.metric_code,
            self.scope,
            self.period_type,
            self.period_start,
            self.period_end,
            self.unit,
            self.scale,
            self.currency,
        )


__all__ = [
    "Agreement",
    "ExtractionGap",
    "ExtractorKind",
    "FactCandidate",
    "MetricDef",
    "PeriodPrecision",
    "PeriodType",
    "Scope",
    "UnitSource",
    "default_period_type",
]
