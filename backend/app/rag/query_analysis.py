"""P3 Query Analysis：规则优先、模型补充（v1.3 方案 §四）。

两层判断的代码落点：

- **第一层（本模块全部）**：确定性规则——metric_dict 别名、年份/日期、
  scope、比较算子、数值问句形态。60 条结构化题（§二十三 门）的路由必须
  由这一层独立完成：LLM 通道整体关闭时结果不变（R-07）；
- **第二层（LLM）**：只服务开放语言问题的文本检索关键词，且不得改变
  路由、不得覆盖显式约束（§四 / F-02）。本版 `analyze` 接受
  `llm_enrichment` 参数但**只作记录**，测试钉死"带不带提示路由相同"。

规则不命中时**不猜**：metric 解析失败留给 §五 路由矩阵处理
（TABLE_FALLBACK / CLARIFY），不默认合并口径，不默认补缺省 scope。
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, timedelta

from app.facts.metric_dict import all_metrics, by_code, normalize_label
from app.facts.models import PeriodPrecision, PeriodType, Scope
from app.rag.models import (
    Comparison,
    ComparisonKind,
    Intent,
    LLMEnrichment,
    ParsedQuery,
    PeriodWindow,
    QueryConstraints,
    ResolutionSource,
)

# ---- 确定性规则的形态常量 ----------------------------------------------------

_YEAR_RE = re.compile(r"(?<![0-9])((?:19|20)\d{2})(?![0-9])")
# 2024年12月31日 / 2024-12-31 / 2024.12.31
_DATE_RE = re.compile(r"((?:19|20)\d{2})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})\s*日?")
_FY_RE = re.compile(r"(?<![0-9])(FY|fy)\s*((?:19|20)\d{2})")
_SCOPE_CONSOLIDATED_RE = re.compile(r"合并|consolidated", re.IGNORECASE)
_SCOPE_PARENT_RE = re.compile(r"母公司|单体|parent(?!\s+company\b)")
_PERIOD_END_RE = re.compile(r"期末|截至|时点|end of")
_ANNUAL_DURATION_RE = re.compile(r"年度|全年|年报|报告期|annual|fiscal year", re.IGNORECASE)
_YOY_RE = re.compile(r"同比|yoy|较上年|比上年")
_QOQ_RE = re.compile(r"环比|qoq|较上季|比上季|后期相比")
_DELTA_RE = re.compile(r"增长了多少|增幅|增长额|增量|差值|差额|absolute change")
# 输出目标 = **金额** 的问句措辞（F-06）。与 _DELTA_RE 分开：后者还承载
# "裸差额题 → ABSOLUTE_DELTA（基期歧义不猜）"的路由语义，且含"增长了多少"
# 这类比率问法（既有契约钉死"增长了多少"答比率）。金额词出现时，同比/
# 环比算子照常判种，输出目标记 delta。
_AMOUNT_TARGET_RE = re.compile(r"增长额|增长量|增加额|增量|差额|差值|absolute change")
_SHARE_RE = re.compile(r"占比|占.{0,4}比例|proportion|share of")
_WHY_RE = re.compile(r"为什么|为何|原因|缘由|why")
_DIAG_RE = re.compile(
    r"是否|有没有问题|异常|对比|趋势|健康|质量|风险|怎么样|如何看待|analyse|analyze",
    re.IGNORECASE,
)
_NUMERIC_RE = re.compile(r"是多少|多少|金额|数值|多大|规模|有多少|how much|how many")
_COMPUTE_MARK_RE = re.compile(r"计算|算一下|增长率|增长率是多少|compute|calculate")


@dataclass(frozen=True)
class ExplicitConstraints:
    """调用方显式输入的约束（API 层解析后传入；显式输入一律压过规则）。"""

    allowed_doc_ids: Collection[uuid.UUID]
    entity_id: uuid.UUID | None = None
    entity_name: str | None = None
    scope: Scope | None = None
    metric_code: str | None = None
    period_end: date | None = None
    period_start: date | None = None
    period_type: PeriodType | None = None
    currency: str | None = None


# ---- metric 匹配（复用 metric_dict 的别名与词边界纪律） -----------------------

_ALIAS_RE_CACHE: tuple[tuple[int, str, str, re.Pattern[str]], ...] | None = None


def _alias_index() -> tuple[tuple[int, str, str, re.Pattern[str]], ...]:
    """别名索引（按别名长度降序，长别名优先——与 `match_metric` 同一纪律）。

    与 `match_metric` 的区别：那是给表格行标签用的"整标签命中"，这里要
    在**疑问句**里扫描子串，所以逐别名编译词边界模式并按长度降序尝试；
    排除短语同样生效（`beginning of` 等表头噪声对问句一样成立）。
    """
    global _ALIAS_RE_CACHE
    if _ALIAS_RE_CACHE is None:
        entries: list[tuple[int, str, str, re.Pattern[str]]] = []
        for metric in all_metrics():
            for alias in metric.aliases:
                if not alias:
                    continue
                pattern = re.compile(rf"(?<![a-z\-]){re.escape(alias)}(?![a-z\-])")
                entries.append((len(alias), alias, metric.code, pattern))
        entries.sort(key=lambda item: item[0], reverse=True)
        _ALIAS_RE_CACHE = tuple(entries)
    return _ALIAS_RE_CACHE


def _excluded(code: str, normalized: str) -> bool:
    metric = by_code(code)
    if metric is None:
        return False
    return any(
        re.search(rf"(?<![a-z\-]){re.escape(phrase)}(?![a-z\-])", normalized)
        for phrase in metric.exclude
        if phrase
    )


def match_query_metrics(text: str) -> tuple[str, ...]:
    """在问句文本里扫描命中的 metric code（长别名优先，命中即停）。

    返回**所有**被排除短语否决前按长度降序首个命中的 code；一条问句只
    取一个主指标（"毛利率为什么下降"里毛利率是主指标）。没有命中返回
    空元组——不猜。
    """
    normalized = normalize_label(text)
    if not normalized:
        return ()
    for _length, _alias, code, pattern in _alias_index():
        if pattern.search(normalized) and not _excluded(code, normalized):
            return (code,)
    return ()


# ---- 期间解析 ----------------------------------------------------------------


def _last_day_of_month(year: int, month: int) -> int:
    if month == 12:
        return 31
    return (date(year, month + 1, 1) - timedelta(days=1)).day


def _shift_year(day: date) -> date:
    """整年平移；2 月 29 日在非闰年落到 2 月 28（不猜"对齐到哪一天"）。"""
    try:
        return day.replace(year=day.year - 1)
    except ValueError:
        return day.replace(year=day.year - 1, day=28)


def _shift_months(day: date, months: int) -> date:
    """按月平移；月末对齐 + 目标月长度钳制（不猜"对齐到哪一天"）。

    - 源日期是**月末**（6/30、12/31）时，平移到目标月的**最后一天**：
      季末 6/30 前移一季度必须是 3/31，而不是 3/30；
    - 否则保留日号，超出目标月长度时落到该月最后一天（1/31 → 2/28）。
    """
    total = day.year * 12 + (day.month - 1) + months
    year, month_index = divmod(total, 12)
    month = month_index + 1
    last = _last_day_of_month(year, month)
    if day.day == _last_day_of_month(day.year, day.month):
        return date(year, month, last)
    return date(year, month, min(day.day, last))


def _window_months(start: date, end: date) -> int:
    """窗口的自然月跨度（含首尾月）：全年=12、季度=3、半年=6。

    用月数而不是天数度量"等长"：相邻季度天数本就不同（Q1 91 / Q2 91 /
    Q3 92，闰年再变），闰年的年度窗也差一天（366 vs 365）。
    """
    return (end.year - start.year) * 12 + (end.month - start.month) + 1


def sequential_base_dates(
    *, period_type: PeriodType | str | None, period_start: date | None, period_end: date
) -> tuple[date | None, date] | None:
    """环比基期的 `(period_start, period_end)`（确定性推导；推不出 None）。

    - **时点指标**：上一个相邻季度末（本期期末前移 3 个月）；
    - **期间指标**：紧邻的前一个等粒度窗口——末期 = 本期开始前一日，
      起期 = 本期起期前移一个月数跨度（季度 3 / 半年 6 / 全年 12 个月）。
      例：本期 `[2024-04-01, 2024-06-30]` → 基期 `[2024-01-01, 2024-03-31]`；
      本期 FY2024 → 基期 FY2023（年度数据的紧邻前一期就是上一年）；
    - **期间但缺 period_start**：窗口长度不可知，推不出（信息不足 → 澄清）。

    与 `structured._comparable` 共用（import 本函数）：环比可比性判"基期
    是否正是这个紧邻窗口"，不用"两期月日相同"——那会把正确的相邻季度
    误判成不可比（F-05）。
    """
    point_in_time = period_type is PeriodType.POINT_IN_TIME or (
        isinstance(period_type, str) and period_type == PeriodType.POINT_IN_TIME.value
    )
    if point_in_time:
        return None, _shift_months(period_end, -3)
    if period_start is None:
        return None
    return (
        _shift_months(period_start, -_window_months(period_start, period_end)),
        period_start - timedelta(days=1),
    )


def _window_from_year(
    year: int, period_type: PeriodType | None, precision: PeriodPrecision
) -> PeriodWindow:
    if period_type is PeriodType.POINT_IN_TIME:
        return PeriodWindow(
            period_type=PeriodType.POINT_IN_TIME,
            period_start=None,
            period_end=date(year, 12, 31),
            precision=precision,
        )
    return PeriodWindow(
        period_type=period_type or PeriodType.DURATION,
        period_start=date(year, 1, 1),
        period_end=date(year, 12, 31),
        precision=precision,
    )


def _parse_period(text: str, metric_code: str | None) -> tuple[PeriodWindow | None, int | None]:
    """解析年份/日期/财年，返回（当前期间窗, 主年份）。

    精度约定：只写"2024年" → `PeriodPrecision.YEAR`（12-31 是按年份补
    的，与 facts 的 period_precision 语义一致，P2 已知晓 FY 非 12 月
    底的公司会由此暴露歧义——这正是要的，不悄悄修正）。
    """
    metric = by_code(metric_code) if metric_code else None
    declared_type = metric.period_type if metric else None
    fy = _FY_RE.search(text)
    if fy:
        year = int(fy.group(2))
        return _window_from_year(year, declared_type, PeriodPrecision.YEAR), year
    date_match = _DATE_RE.search(text)
    if date_match:
        year, month, day = (int(part) for part in date_match.groups())
        end = date(year, month, min(day, _last_day_of_month(year, month)))
        if _PERIOD_END_RE.search(text) or declared_type is PeriodType.POINT_IN_TIME:
            return (
                PeriodWindow(PeriodType.POINT_IN_TIME, None, end, PeriodPrecision.EXACT),
                year,
            )
        return (
            PeriodWindow(PeriodType.DURATION, date(year, 1, 1), end, PeriodPrecision.EXACT),
            year,
        )
    year_match = _YEAR_RE.search(text)
    if year_match:
        year = int(year_match.group(1))
        return _window_from_year(year, declared_type, PeriodPrecision.YEAR), year
    return None, None


def _base_period(window: PeriodWindow | None, kind: ComparisonKind) -> PeriodWindow | None:
    """比较基期（确定性推导；推不出返回 None 交给探针报缺口）。

    问句没写期间（"净利润同比增长额是多少"里没有年份）时 window 为
    None——这不是错误，是"基期约束歧义"：返回 None，由探针判
    MISSING_PRIOR（§五：不猜基期）。

    同比与环比分别推导（F-05）：同比 = 整年平移的同月日窗口；环比 =
    紧邻的前一个等粒度窗口（`sequential_base_dates`）——两者共用
    `_shift_year` 会把Q2平移到上一年Q2，环比静默变同比。
    """
    if window is None:
        return None
    if kind is ComparisonKind.YOY:
        if window.period_type is PeriodType.POINT_IN_TIME or window.period_start is None:
            return PeriodWindow(
                period_type=PeriodType.POINT_IN_TIME,
                period_start=None,
                period_end=_shift_year(window.period_end),
                precision=window.precision,
            )
        return PeriodWindow(
            period_type=PeriodType.DURATION,
            period_start=_shift_year(window.period_start),
            period_end=_shift_year(window.period_end),
            precision=window.precision,
        )
    if kind is ComparisonKind.SEQUENTIAL:
        dates = sequential_base_dates(
            period_type=window.period_type,
            period_start=window.period_start,
            period_end=window.period_end,
        )
        if dates is None:
            return None
        start, end = dates
        return PeriodWindow(
            period_type=window.period_type,
            period_start=start,
            period_end=end,
            precision=window.precision,
        )
    return None


def _parse_comparison(text: str, current: PeriodWindow | None) -> Comparison | None:
    # 输出目标语义（F-06）：金额词（增长额/增量/差额…）与同比/环比同时
    # 出现时，算子取比较种类、输出目标取金额——否则执行层默认比率，金额
    # 题答成百分比。"增长了多少/增幅"仍是比率问法（既有契约），裸差额
    # 问句（无同比/环比）走 ABSOLUTE_DELTA（基期歧义不猜）。
    output = "delta" if _AMOUNT_TARGET_RE.search(text) else "rate"
    if _YOY_RE.search(text):
        return Comparison(ComparisonKind.YOY, _base_period(current, ComparisonKind.YOY), output)
    if _QOQ_RE.search(text):
        return Comparison(
            ComparisonKind.SEQUENTIAL, _base_period(current, ComparisonKind.SEQUENTIAL), output
        )
    if _DELTA_RE.search(text):
        return Comparison(ComparisonKind.ABSOLUTE_DELTA, None, output)
    if _SHARE_RE.search(text):
        return Comparison(ComparisonKind.SHARE, None)
    return None


def _decide_intent(
    text: str,
    *,
    metric_code: str | None,
    comparison: Comparison | None,
    looks_numeric: bool,
) -> Intent:
    """意图优先级（确定性）：why > diagnostic > 计算/比较 > 数值问句 > 直接事实 > 文本。

    "毛利率为什么下降"是 why 不是 compute——问的是原因不是数值；
    "收入同比增长多少"是 compute；"应收账款增长是否异常"是 diagnostic
    （Facts + Text 组合，F-02）。注意 **looks_numeric 在 metric 解析失败
    时仍然领先**："2024年研发投入是多少"按数值问句进 FACT_QUERY，由
    §五 矩阵判 METRIC_UNKNOWN → TABLE_FALLBACK；不许因为没解析出指标
    就悄悄变成文本检索（F-02：不得使未解析的数值问题自动进入文本路径）。
    """
    if _WHY_RE.search(text):
        return Intent.TEXT_EVIDENCE
    if _DIAG_RE.search(text):
        return Intent.DIAGNOSTIC
    if comparison is not None:
        return Intent.COMPUTE
    metric = by_code(metric_code) if metric_code else None
    if (
        metric is not None
        and metric.is_computed
        and (looks_numeric or _COMPUTE_MARK_RE.search(text))
    ):
        return Intent.COMPUTE
    if looks_numeric:
        return Intent.FACT_QUERY
    if metric_code is not None:
        return Intent.FACT_QUERY
    return Intent.TEXT_EVIDENCE


def analyze(
    query: str,
    *,
    explicit: ExplicitConstraints,
    llm_enrichment: LLMEnrichment | None = None,
) -> ParsedQuery:
    """确定性解析入口。

    `explicit` 必填：没有允许文档集就不给查（空集合不是全库，F-01）。
    `llm_enrichment` 只作记录，不参与任何路由字段（§四/R-07）。
    """
    text = query or ""
    sources: dict[str, ResolutionSource] = {}

    metric_codes = match_query_metrics(text)
    rule_metric = metric_codes[0] if metric_codes else None
    metric_code = explicit.metric_code or rule_metric
    if explicit.metric_code is not None:
        sources["metric_code"] = ResolutionSource.EXPLICIT
    elif rule_metric is not None:
        sources["metric_code"] = ResolutionSource.RULE
    else:
        sources["metric_code"] = ResolutionSource.MISSING

    rule_scope = (
        Scope.CONSOLIDATED
        if _SCOPE_CONSOLIDATED_RE.search(text)
        else Scope.PARENT
        if _SCOPE_PARENT_RE.search(text)
        else None
    )
    scope = explicit.scope or rule_scope
    sources["scope"] = (
        ResolutionSource.EXPLICIT
        if explicit.scope is not None
        else ResolutionSource.RULE
        if rule_scope is not None
        else ResolutionSource.MISSING
    )

    if explicit.period_end is not None:
        metric = by_code(metric_code) if metric_code else None
        period: PeriodWindow | None = PeriodWindow(
            period_type=explicit.period_type or (metric.period_type if metric else None),
            period_start=explicit.period_start,
            period_end=explicit.period_end,
            precision=PeriodPrecision.EXACT,
        )
        sources["period"] = ResolutionSource.EXPLICIT
    else:
        period, _year = _parse_period(text, metric_code)
        sources["period"] = (
            ResolutionSource.RULE if period is not None else ResolutionSource.MISSING
        )

    comparison = _parse_comparison(text, period)
    looks_numeric = bool(_NUMERIC_RE.search(text))

    if explicit.period_type is not None and period is not None:
        period = PeriodWindow(
            period_type=explicit.period_type,
            period_start=period.period_start,
            period_end=period.period_end,
            precision=period.precision,
        )

    constraints = QueryConstraints(
        allowed_doc_ids=frozenset(explicit.allowed_doc_ids),
        entity_id=explicit.entity_id,
        entity_name=explicit.entity_name,
        metric_code=metric_code,
        scope=scope,
        period=period,
        currency=explicit.currency,
    )
    if explicit.entity_id is not None:
        sources["entity_id"] = ResolutionSource.EXPLICIT
    elif explicit.entity_name is not None:
        sources["entity_id"] = ResolutionSource.MISSING  # 名字→id 由探针解析
    else:
        sources["entity_id"] = ResolutionSource.MISSING

    intent = _decide_intent(
        text, metric_code=metric_code, comparison=comparison, looks_numeric=looks_numeric
    )
    return ParsedQuery(
        query=text,
        intent=intent,
        constraints=constraints,
        comparison=comparison,
        looks_numeric=looks_numeric,
        sources=sources,
        llm_enrichment=llm_enrichment,
    )


def formula_input_codes(code: str) -> tuple[str, ...]:
    """可计算指标的输入 code 集合（供探针装载；与 calculations.py 同源）。"""
    import ast

    metric = by_code(code)
    if metric is None or not metric.is_computed or not metric.calc_formula:
        return ()
    tree = ast.parse(metric.calc_formula, mode="eval")
    return tuple(sorted({node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}))


__all__ = [
    "ExplicitConstraints",
    "analyze",
    "formula_input_codes",
    "match_query_metrics",
    "sequential_base_dates",
]
