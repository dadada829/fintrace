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
    confidence: Decimal = field(default_factory=lambda: Decimal("0.5"))
    xbrl_agreement: Agreement = Agreement.NO_DATA

    def is_complete(self) -> bool:
        """能否写 `facts`。缺任何一项口径 → 走 `fact_gaps`（ARCHITECTURE 的硬约束）。"""
        return (
            self.value is not None
            and self.period_end is not None
            and self.period_type is not None
            and self.scope is not None
            and self.unit is not None
            and self.scale is not None
            and self.source_cell is not None
        )

    def missing(self) -> tuple[str, ...]:
        """缺口清单（写 `fact_gaps` 的 `reason` 用，便于按缺口类型统计）。"""
        gaps: list[str] = []
        if self.value is None:
            gaps.append("value")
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
        if self.source_cell is None:
            gaps.append("source_cell")
        return tuple(gaps)


__all__ = [
    "Agreement",
    "ExtractorKind",
    "FactCandidate",
    "MetricDef",
    "PeriodType",
    "Scope",
    "default_period_type",
]
