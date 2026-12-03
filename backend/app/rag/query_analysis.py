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

import ast
import re
import uuid
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, timedelta

from app.errors import ConfigError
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
    is_week_based_annual_duration,
)
from app.rag.numeric_requests import parse_numeric_request

_R06_QUESTION = re.compile(
    r"(营业总收入|营业收入|总收入|净销售额|销售收入|收入)(?:同比)?(?:增长率|增速)?\s*"
    r"(?:与|和|及)\s*(?:经营活动产生的现金流量净额|经营活动现金流量净额|经营现金流(?:净额)?)"
    r"(?:同比)?(?:增长率|增速)?\s*(?:是否|有无|有没有)?(?:出现|发生|存在)?背离(?:了吗|吗)?[？?。]*$"
)


def match_r06_question(text: str, *, whole: bool = False) -> str | None:
    pattern = _R06_QUESTION.fullmatch if whole else _R06_QUESTION.search
    match = pattern(text.strip())
    return match[1] if match else None


# ---- 确定性规则的形态常量 ----------------------------------------------------

_YEAR_RE = re.compile(r"(?<![0-9])((?:19|20)\d{2})(?![0-9])")
# 来源范围是元数据，不是所问期间；原始问句仍保留给检索与可追溯记录。
_SOURCE_SCOPE_PREFIX_RE = re.compile(
    r"^\s*(?:Using\s+only\s+the\s+frozen\s+[A-Za-z0-9_.-]+\s+report\s*[,，]\s*"
    r"|仅使用冻结的\s*[A-Za-z0-9_.-]+\s*报告\s*[，,]\s*)",
    re.IGNORECASE,
)
# 2024年12月31日 / 2024-12-31 / 2024.12.31
_DATE_RE = re.compile(
    r"((?:19|20)\d{2})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})(?!\d)(?!\s*月)\s*日?"
)
_DATE_LIKE_RE = re.compile(r"(?:19|20)\d{2}\s*[-/.年]\s*\d+\s*[-/.月]\s*\d+(?!\d)(?!\s*月)\s*日?")
MONTH_RANGE_RE = re.compile(r"(?<!\d)(\d+)\s*月?\s*[-~—–～至到]\s*(\d+)\s*月")
_FY_RE = re.compile(r"(?<![0-9])(FY|fy)\s*((?:19|20)\d{2})")
_SCOPE_CONSOLIDATED_RE = re.compile(r"合并|consolidated", re.IGNORECASE)
_SCOPE_PARENT_RE = re.compile(r"母公司|单体|parent(?!\s+company\b)")
_PERIOD_END_RE = re.compile(r"期末|截至|时点|end of")
_ANNUAL_DURATION_RE = re.compile(r"年度|全年|年报|报告期|annual|fiscal year", re.IGNORECASE)
# 子年度文字（R-04）：“二季度/第一季度/Q2”与“上半年/下半年/H1”。只写
# "季度"/"半年"不带序号/上下时不可确定，不在规则内（不猜）。
_QUARTER_CN_RE = re.compile(r"第?\s*([一二三四1-4])\s*季度")
_QUARTER_EN_RE = re.compile(r"(?<![A-Za-z])q([1-4])(?![A-Za-z0-9])", re.IGNORECASE)
_SUB_ANNUAL_RE = re.compile(r"季度|半年|(?<![A-Za-z])[qh]\d+", re.IGNORECASE)
_HALF_CN_RE = re.compile(r"(上|下|前|后)\s*半年")
_HALF_EN_RE = re.compile(r"(?<![A-Za-z])h([12])(?![A-Za-z0-9])", re.IGNORECASE)
_CUMULATIVE_QUARTER_RE = re.compile(r"前\s*([一二三四1-4])\s*个?\s*季度")
_DATE_RANGE_SEPARATOR_RE = re.compile(r"\s*(?:至|到|—|–|~|～|-)\s*")
_YOY_RE = re.compile(r"同比|yoy|较上年|比上年")
_QOQ_RE = re.compile(r"环比|qoq|较上季|比上季|后期相比")
_DELTA_RE = re.compile(
    r"增长了多少|增幅|增长额|增量|差值|差额|变化额|absolute change"
    r"|\bchange in\b|\bdifference between\b",
    re.IGNORECASE,
)
# 输出目标 = **金额** 的问句措辞（F-06）。与 _DELTA_RE 分开：后者还承载
# "裸差额题 → ABSOLUTE_DELTA（基期歧义不猜）"的路由语义，且含"增长了多少"
# 这类比率问法（既有契约钉死"增长了多少"答比率）。金额词出现时，同比/
# 环比算子照常判种，输出目标记 delta。
_AMOUNT_TARGET_RE = re.compile(
    r"增长额|增长量|增加额|增量|差额|差值|变化额|absolute change"
    r"|\bchange in\b|\bdifference between\b",
    re.IGNORECASE,
)
_SHARE_RE = re.compile(r"占比|占.{0,4}比例|proportion|share of")
_WHY_RE = re.compile(r"为什么|为何|原因|缘由|why", re.IGNORECASE)
_DIAG_RE = re.compile(
    r"是否|有没有问题|异常|对比(?!例)|趋势|健康|质量|风险|怎么样|如何看待|analyse|analyze",
    re.IGNORECASE,
)
_NUMERIC_RE = re.compile(r"是多少|多少|金额|数值|多大|规模|有多少|how much|how many")
_AMOUNT_POLICY_SUBJECT_RE = re.compile(
    r"金额\s*(?:如何计量|怎么计量|的计量(?:方法|方式|口径)"
    r"|(?:采用|使用|按照|依据|用|以|按)(?:什么|哪种|何种)计量(?:方法|方式|口径))"
)
_COMPUTE_MARK_RE = re.compile(r"计算|算一下|增长率|增长率是多少|compute|calculate")
_DIRECT_VALUE_RE = re.compile(r"^\s*what\s+(?:is|are)\b", re.IGNORECASE)
_POLICY_SUBJECT_RE = re.compile(
    r"政策|方法|方式|计量基础|计量依据|会计处理|确认原则|确认时点|确认条件|确认收入|收入确认"
    r"|适用(?:条件|范围)|折算|汇率|保修|履约义务|运输|装卸|运费"
    r"|\b(?:polic(?:y|ies)|methods?|accounting treatment|measurement basis|recognition criteria)\b",
    re.IGNORECASE,
)
_SOURCE_LOOKUP_RE = re.compile(
    r"\b(?:locate|find|identify)\b[^.?!]*\b(?:source cell|row label|period header)\b"
    r"|定位[^。？！]*(?:原格|行标签|期间表头)",
    re.IGNORECASE,
)
_ADDITIONAL_DISCLOSURE_RE = re.compile(
    r"\b(?:also|and)\s+(?:provide|give|include|cite)\s+(?:the\s+)?"
    r"(?:(?:source|original)\s+)?(?:disclosure|explanation|narrative|evidence)\b"
    r"|同时(?:提供|给出)(?:原文|披露|说明)",
    re.IGNORECASE,
)
_OPEN_DESCRIPTION_RE = re.compile(
    r"\bhow\s+(?:does|do|did)\b|^\s*which\b|如何(?!看待)|哪些|怎样|什么时候|何时|什么情况|哪(?:一)?种",
    re.IGNORECASE,
)
_DIAGNOSTIC_REQUEST_RE = re.compile(
    r"是否|有没有问题|异常|对比(?!例)|趋势|怎么样|如何看待"
    r"|(?:质量|风险)(?:如何|怎样)|analyse|analyze|\bcompare\b",
    re.IGNORECASE,
)
_POLICY_EVALUATION_RE = re.compile(
    r"有没有问题|异常|对比(?!例)|趋势|健康|质量|风险|怎么样|如何看待|合理|激进|保守"
    r"|故意|操纵|虚增|虚减|隐瞒|错报|违规"
    r"|analyse|analyze|\bcompare\b",
    re.IGNORECASE,
)

# 跨语言词法召回只补充披露主题，不删主体、条件、否定或原始问题。
# 英文词形同时保留单复数，兼容当前词法配置；重排与覆盖仍消费原业务问句。
_DISCLOSURE_TOPICS = tuple(
    (re.compile(pattern, re.IGNORECASE), terms)
    for pattern, terms in (
        (r"收入|营收|销售|\brevenue\b|\bsales\b", "revenue recognition sales"),
        (
            r"坏账|应收|信用损失|\breceivables?\b|\bdoubtful\b",
            "receivables receivable doubtful allowance credit losses",
        ),
        (r"存货|库存|\binventor(?:y|ies)\b", "inventories inventory cost"),
        (r"货币资金|现金|\bcash\b", "cash equivalents"),
        (r"保修|质保|\bwarrant(?:y|ies)\b", "warranty warranties"),
        (r"运输|装卸|运费|\bshipping\b|\bhandling\b", "shipping handling"),
        (r"外币|汇兑|汇率|折算|\bforeign currency\b", "foreign currency translation exchange"),
        (r"租赁|\bleases?\b", "lease leases"),
        (r"折旧|\bdepreciation\b", "depreciation"),
        (r"摊销|\bamortization\b", "amortization"),
        (r"商誉|\bgoodwill\b", "goodwill impairment"),
        (r"所得税|\bincome taxes?\b", "income taxes"),
        (r"公允价值|\bfair value\b", "fair value"),
        (r"套期|衍生工具|\bhedg\w*\b|\bderivatives?\b", "hedging derivatives"),
    )
)
_UNRESOLVED_POLICY_RE = re.compile(
    r"(?:这|那|该)(?:一)?(?:项|种)?(?:会计)?政策|\b(?:this|that)\s+(?:accounting\s+)?policy\b",
    re.IGNORECASE,
)


def _comparison_dates(text: str) -> tuple[date, date] | None:
    """明确变化额的两期截止日，不当成单期发生额的起止区间。"""
    if not _AMOUNT_TARGET_RE.search(text) or has_unparsed_full_date(text):
        return None
    matches = list(_DATE_RE.finditer(text))
    if len(matches) != 2:
        return None
    first, last = matches
    if not (
        re.search(r"(?:\bbetween|\bfrom|从)\s*$", text[: first.start()], re.IGNORECASE)
        and re.fullmatch(r"\s*(?:and|to|到|至)\s*", text[first.end() : last.start()], re.IGNORECASE)
    ):
        return None
    try:
        base, current = (date(*(int(p) for p in match.groups())) for match in matches)
    except ValueError:
        return None
    return (base, current) if base < current else None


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
                phrase = r"[ -]+".join(re.escape(part) for part in alias.split(" "))
                pattern = re.compile(rf"(?<![a-z\-]){phrase}(?![a-z\-])")
                entries.append((len(alias), alias, metric.code, pattern))
        entries.sort(key=lambda item: item[0], reverse=True)
        _ALIAS_RE_CACHE = tuple(entries)
    return _ALIAS_RE_CACHE


def _excluded(code: str, normalized: str) -> bool:
    metric = by_code(code)
    if metric is None:
        return False
    return any(
        re.search(
            r"(?<![a-z\-])"
            + r"[ -]+".join(re.escape(p) for p in phrase.split(" "))
            + r"(?![a-z\-])",
            normalized,
        )
        for phrase in metric.exclude
        if phrase
    )


def match_query_metrics(text: str) -> tuple[str, ...]:
    """在问句文本里扫描命中的 metric code（长别名优先，命中即停）。

    返回**所有**被排除短语否决前按长度降序首个命中的 code；一条问句只
    取一个主指标（"毛利率为什么下降"里毛利率是主指标）。没有命中返回
    空元组——不猜。
    """
    # 后续“同时给出...”中的输入科目/披露主题不能抢走主问题的目标指标。
    main = re.split(r"[?？]", text, maxsplit=1)[0]
    for span in (main, text):
        normalized = normalize_label(span)
        if not normalized:
            continue
        for _length, _alias, code, pattern in _alias_index():
            if pattern.search(normalized) and not _excluded(code, normalized):
                return (code,)
    return ()


# ---- 期间解析 ----------------------------------------------------------------


def last_day_of_month(year: int, month: int) -> int:
    """该年该月的最后一天（问句期间解析与列头期间文字共用，见 evaluation.py）。"""
    if month == 12:
        return 31
    return (date(year, month + 1, 1) - timedelta(days=1)).day


def shift_year(day: date) -> date:
    """整年平移；2 月 29 日在非闰年落到 2 月 28（不猜"对齐到哪一天"）。

    与 `structured._comparable` 共用（R-06）：解析器
    按本规则推导同比基期，可比性就必须按同一把尺子核对——用两年的完整
    日期相减判"闰日容忍"会把 2024-02-29→2023-02-28 的合法基期误判不可比。
    """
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
    last = last_day_of_month(year, month)
    if day.day == last_day_of_month(day.year, day.month):
        return date(year, month, last)
    return date(year, month, min(day.day, last))


def _window_months(start: date, end: date) -> int:
    """窗口的自然月跨度（含首尾月）：全年=12、季度=3、半年=6。

    用月数而不是天数度量"等长"：相邻季度天数本就不同（Q1 91 / Q2 91 /
    Q3 92，闰年再变），闰年的年度窗也差一天（366 vs 365）。
    """
    return (end.year - start.year) * 12 + (end.month - start.month) + 1


def yoy_base_dates(
    *, period_type: PeriodType | str | None, period_start: date | None, period_end: date
) -> tuple[date | None, date]:
    """同比基期的 `(period_start, period_end)`（确定性推导）。

    - 52/53-week fiscal duration: use the immediately preceding equally long window.
    - **时点指标/缺起点的期间**：`(None, 上一年的同月日)`；
    - **完整自然月期间**：起点整年前移、期末对齐到上一年同月月末；
    - **其他期间指标**：`(起点整年前移, 期末整年前移)`。

    装载层（`_base_period`）与可比性核对（`structured._comparable`）共用
    本函数：解析器推导的基期与可比性判断必须是同一规则，否则闰日对齐
    （2024-02-29 → 2023-02-28）这类合法基期会被自己的比较逻辑拒绝
    （R-06）。
    """
    point_in_time = period_type is PeriodType.POINT_IN_TIME or (
        isinstance(period_type, str) and period_type == PeriodType.POINT_IN_TIME.value
    )
    if point_in_time or period_start is None:
        return None, shift_year(period_end)
    if period_type == PeriodType.DURATION and is_week_based_annual_duration(
        period_start, period_end
    ):
        # A differing week count is not comparable. Require the immediately preceding
        # window of the same length, with exact Facts checked by the caller.
        prior_end = period_start - timedelta(days=1)
        return prior_end - (period_end - period_start), prior_end
    if period_start.day == 1 and period_end.day == last_day_of_month(
        period_end.year, period_end.month
    ):
        return _shift_months(period_start, -12), _shift_months(period_end, -12)
    return shift_year(period_start), shift_year(period_end)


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
    if (period_end - period_start).days == 13 * 7 - 1 and (
        period_start.day != 1
        or period_end.day != last_day_of_month(period_end.year, period_end.month)
    ):
        # Preserve the weekday boundary of a 13-week fiscal quarter.
        return period_start - timedelta(weeks=13), period_start - timedelta(days=1)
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


_QUARTER_MONTHS = {1: (1, 3), 2: (4, 6), 3: (7, 9), 4: (10, 12)}
_CN_QUARTER = {"一": 1, "二": 2, "三": 3, "四": 4}


def quarter_ordinal(text: str) -> int | None:
    """共享问句与表头的季度识别；允许 Q2 紧邻年份或中文。"""
    quarters = {int(match.group(1)) for match in _QUARTER_EN_RE.finditer(text)}
    for match in _QUARTER_CN_RE.finditer(text):
        token = match.group(1)
        quarters.add(int(token) if token.isdigit() else _CN_QUARTER[token])
    return next(iter(quarters)) if len(quarters) == 1 else None


def has_sub_annual_period(text: str) -> bool:
    """子年度语义即使缺少序号，也不能退化成年度。"""
    return _SUB_ANNUAL_RE.search(text) is not None


def has_month_range_period(text: str) -> bool:
    """保留月份范围语义；非法/互斥月份也不能退化为全年。"""
    return MONTH_RANGE_RE.search(text) is not None


def month_range_months(text: str) -> tuple[int, int] | None:
    """问句与表头共享月份范围，只有唯一合法范围才返回。"""
    spans: set[tuple[int, int]] = set()
    for match in MONTH_RANGE_RE.finditer(text):
        first, last = (int(part) for part in match.groups())
        if not 1 <= first <= last <= 12:
            return None
        spans.add((first, last))
    return next(iter(spans)) if len(spans) == 1 else None


def has_unparsed_full_date(text: str) -> bool:
    """形似完整数字日期却未完整消费，不能跳过后用年份猜窗口。"""
    return len(list(_DATE_LIKE_RE.finditer(text))) != len(list(_DATE_RE.finditer(text)))


def sub_annual_months(text: str) -> tuple[int, int] | None:
    """共享累计季度、独立季度与半年的月份窗；多种互斥身份不猜。"""
    spans: set[tuple[int, int]] = set()
    cumulative = list(_CUMULATIVE_QUARTER_RE.finditer(text))
    for match in cumulative:
        token = match.group(1)
        quarter = int(token) if token.isdigit() else _CN_QUARTER[token]
        spans.add((1, _QUARTER_MONTHS[quarter][1]))
    for pattern in (_QUARTER_CN_RE, _QUARTER_EN_RE):
        for match in pattern.finditer(text):
            if any(one.start() <= match.start() < one.end() for one in cumulative):
                continue
            token = match.group(1)
            quarter = int(token) if token.isdigit() else _CN_QUARTER[token]
            spans.add(_QUARTER_MONTHS[quarter])
    for match in _HALF_CN_RE.finditer(text):
        spans.add((1, 6) if match.group(1) in ("上", "前") else (7, 12))
    for match in _HALF_EN_RE.finditer(text):
        spans.add((1, 6) if match.group(1) == "1" else (7, 12))
    return next(iter(spans)) if len(spans) == 1 else None


def _sub_annual_window(
    year: int, first_month: int, last_month: int, *, point_in_time: bool
) -> PeriodWindow:
    """季度/半年窗口（起月初一 ~ 止月末最后一天；时点口径只取期末）。"""
    start = date(year, first_month, 1)
    end = date(year, last_month, last_day_of_month(year, last_month))
    if point_in_time:
        return PeriodWindow(PeriodType.POINT_IN_TIME, None, end, PeriodPrecision.EXACT)
    return PeriodWindow(PeriodType.DURATION, start, end, PeriodPrecision.EXACT)


def _sub_annual_from_text(
    text: str, year: int, declared_type: PeriodType | None
) -> PeriodWindow | None:
    """从问句文字解析季度/半年窗口（R-04：子年度词不能被全年默认吞掉）。

    问句只写"2024年二季度"时，按年份补全成全年会让季度/半年问题静默
    变成年度问题（两期数据都精确时错误年度计算还会成功）。识别不出
    序号/上下半年时返回 None，由调用方标记歧义并要求澄清。
    """
    months = sub_annual_months(text)
    if has_month_range_period(text):
        explicit_months = month_range_months(text)
        if explicit_months is None or (months is not None and months != explicit_months):
            return None
        if has_sub_annual_period(text) and months is None:
            return None
        months = explicit_months
    if months is not None:
        first_month, last_month = months
        return _sub_annual_window(
            year, first_month, last_month, point_in_time=_is_point_in_time(text, declared_type)
        )
    return None


def _is_point_in_time(text: str, declared_type: PeriodType | None) -> bool:
    """截止日措辞不覆盖已声明期间类型，也不吞掉明确的发生额期间。"""
    if declared_type is not None:
        return declared_type is PeriodType.POINT_IN_TIME
    if _ANNUAL_DURATION_RE.search(text):
        return False
    if re.search(r"期末|时点|end of", text):
        return True
    if has_sub_annual_period(text) or has_month_range_period(text):
        return False
    return _PERIOD_END_RE.search(text) is not None


def _period_analysis_text(text: str) -> str:
    """只忽略明确来源前缀中的期间词，不从文件名猜测问题未声明的期间。"""
    match = _SOURCE_SCOPE_PREFIX_RE.match(text)
    return text[match.end() :] if match is not None else text


def _parse_period(
    text: str, metric_code: str | None, *, period_type: PeriodType | None = None
) -> tuple[PeriodWindow | None, int | None]:
    """解析年份/日期/财年/季度/半年，返回（当前期间窗, 主年份）。

    精度约定：只写"2024年" → `PeriodPrecision.YEAR`（12-31 是按年份补
    的，与 facts 的 period_precision 语义一致，P2 已知晓 FY 非 12 月
    底的公司会由此暴露歧义——这正是要的，不悄悄修正）；季度/半年按文字
    完整确定，记 `PeriodPrecision.EXACT`（R-04）。
    """
    metric = by_code(metric_code) if metric_code else None
    declared_type = period_type or (metric.period_type if metric else None)
    comparison_dates = _comparison_dates(text)
    if comparison_dates is not None:
        # 起点未声明则保持 None，由实际输入事实的唯一性与期间完整性核验；
        # 不把财年自动补为 1 月 1 日。
        end = comparison_dates[1]
        return PeriodWindow(declared_type, None, end, PeriodPrecision.EXACT), end.year
    # 精确日期先于年份/财年标签；非法日期不能被钳制成另一合法日期。
    date_matches = list(_DATE_RE.finditer(text))
    if has_unparsed_full_date(text):
        return None, None  # 形似日期但未完整识别，不能跳过或消费日号前缀
    if date_matches:
        try:
            dates = [date(*(int(part) for part in match.groups())) for match in date_matches]
        except ValueError:
            return None, None
        if len(dates) == 2 and _DATE_RANGE_SEPARATOR_RE.fullmatch(
            text[date_matches[0].end() : date_matches[1].start()]
        ):
            start, end = dates
            if start > end or declared_type is PeriodType.POINT_IN_TIME:
                return None, None
            return PeriodWindow(PeriodType.DURATION, start, end, PeriodPrecision.EXACT), end.year
        if len(dates) != 1:
            return None, None  # 多日期但没有明确区间关系：不能擅自挑一个
        end = dates[0]
        if has_sub_annual_period(text) or has_month_range_period(text):
            sub = _sub_annual_from_text(text, end.year, declared_type)
            return (sub, end.year) if sub and sub.period_end == end else (None, None)
        if _is_point_in_time(text, declared_type):
            return PeriodWindow(
                PeriodType.POINT_IN_TIME, None, end, PeriodPrecision.EXACT
            ), end.year
        return (
            PeriodWindow(PeriodType.DURATION, date(end.year, 1, 1), end, PeriodPrecision.EXACT),
            end.year,
        )
    if len(set(_YEAR_RE.findall(text))) > 1:
        return None, None
    fy = _FY_RE.search(text)
    year_match = _YEAR_RE.search(text)
    if has_sub_annual_period(text) or has_month_range_period(text):
        year = int(fy.group(2)) if fy else int(year_match.group(1)) if year_match else None
        return (
            _sub_annual_from_text(text, year, declared_type) if year is not None else None,
            year,
        )
    if fy:
        year = int(fy.group(2))
        return _window_from_year(year, declared_type, PeriodPrecision.YEAR), year
    year_match = _YEAR_RE.search(text)
    if year_match:
        year = int(year_match.group(1))
        sub_annual = _sub_annual_from_text(text, year, declared_type)
        if sub_annual is not None:
            return sub_annual, year
        return _window_from_year(year, declared_type, PeriodPrecision.YEAR), year
    return None, None


def _base_period(window: PeriodWindow | None, kind: ComparisonKind) -> PeriodWindow | None:
    """比较基期（确定性推导；推不出返回 None 交给探针报缺口）。

    问句没写期间（"净利润同比增长额是多少"里没有年份）时 window 为
    None——这不是错误，是"基期约束歧义"：返回 None，由探针判
    MISSING_PRIOR（§五：不猜基期）。

    同比与环比分别推导（F-05）：同比 = 整年平移的同月日窗口
    （`yoy_base_dates`，闰日按 `shift_year` 规则对齐）；环比 = 紧邻的
    前一个等粒度窗口（`sequential_base_dates`）——两者共用同一个平移
    会把 Q2 平移到上一年 Q2，环比静默变同比。

    两个基期推导函数同时是 `structured._comparable` 的核对尺子（R-06）：
    推导与比较同一规则，解析器产出的基期不会被自己的比较逻辑拒绝。
    """
    if window is None:
        return None
    if kind is ComparisonKind.YOY:
        start, end = yoy_base_dates(
            period_type=window.period_type,
            period_start=window.period_start,
            period_end=window.period_end,
        )
        return PeriodWindow(
            period_type=PeriodType.POINT_IN_TIME if start is None else PeriodType.DURATION,
            period_start=start,
            period_end=end,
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
        dates = _comparison_dates(text)
        base = (
            PeriodWindow(current.period_type, None, dates[0], PeriodPrecision.EXACT)
            if dates is not None and current is not None and current.period_end == dates[1]
            else None
        )
        return Comparison(ComparisonKind.ABSOLUTE_DELTA, base, output)
    if _SHARE_RE.search(text):
        return Comparison(ComparisonKind.SHARE, None)
    return None


def _asks_for_value(text: str, metric_code: str | None) -> bool:
    # “What is revenue under the new policy” 的主语是金额；policy 只是后置条件。
    subject = re.split(
        r"\b(?:under|after|before|according\s+to|in\s+accordance\s+with)\b",
        text,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    return bool(
        _NUMERIC_RE.search(_AMOUNT_POLICY_SUBJECT_RE.sub("", text))
        or (
            metric_code and _DIRECT_VALUE_RE.search(text) and not _POLICY_SUBJECT_RE.search(subject)
        )
    )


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
    main = re.split(r"[?？]", text, maxsplit=1)[0]
    direct_value = _asks_for_value(main, metric_code)
    if direct_value and _ADDITIONAL_DISCLOSURE_RE.search(text):
        return Intent.DIAGNOSTIC
    if not direct_value and _SOURCE_LOOKUP_RE.search(text):
        return Intent.TEXT_EVIDENCE
    if _WHY_RE.search(text):
        return Intent.TEXT_EVIDENCE
    if (
        not direct_value
        and _OPEN_DESCRIPTION_RE.search(text)
        and not _DIAGNOSTIC_REQUEST_RE.search(text)
    ):
        return Intent.TEXT_EVIDENCE
    if (
        not direct_value
        and _POLICY_SUBJECT_RE.search(main)
        and not _POLICY_EVALUATION_RE.search(text)
    ):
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

    period_text = _period_analysis_text(text)
    rule_period, _year = _parse_period(period_text, metric_code, period_type=explicit.period_type)
    if explicit.period_end is not None:
        metric = by_code(metric_code) if metric_code else None
        period_type = explicit.period_type or (metric.period_type if metric else None)
        start = explicit.period_start
        conflict = False
        if start is None and rule_period is not None:
            if rule_period.period_end == explicit.period_end:
                period_type = period_type or rule_period.period_type
                start = rule_period.period_start
            elif (
                rule_period.precision is PeriodPrecision.EXACT
                and rule_period.period_start is not None
            ):
                conflict = True  # 部分显式输入不能将明确季度/区间改成另一窗口
        elif start is None and (
            has_sub_annual_period(period_text)
            or has_month_range_period(period_text)
            or _DATE_RE.search(period_text)
            or _DATE_LIKE_RE.search(period_text)
        ):
            conflict = True  # 显式期末不足以解决问句尚未确定的起止身份
        if period_type is PeriodType.POINT_IN_TIME and explicit.period_start is None:
            start = None
        period: PeriodWindow | None = (
            PeriodWindow(
                period_type=period_type,
                period_start=start,
                period_end=explicit.period_end,
                precision=PeriodPrecision.EXACT,
            )
            if not conflict
            else None
        )
        sources["period"] = ResolutionSource.AMBIGUOUS if conflict else ResolutionSource.EXPLICIT
    else:
        period = rule_period
        sources["period"] = (
            ResolutionSource.RULE
            if period is not None
            else ResolutionSource.AMBIGUOUS
            if has_sub_annual_period(period_text)
            or has_month_range_period(period_text)
            or _DATE_RE.search(period_text)
            or _DATE_LIKE_RE.search(period_text)
            or explicit.period_start is not None
            or len(set(_YEAR_RE.findall(period_text))) > 1
            else ResolutionSource.MISSING
        )
        if explicit.period_start is not None and period is not None:
            period = PeriodWindow(
                period.period_type, explicit.period_start, period.period_end, period.precision
            )
            sources["period"] = ResolutionSource.EXPLICIT

    if explicit.period_type is not None and period is not None:
        period = PeriodWindow(
            period_type=explicit.period_type,
            period_start=period.period_start,
            period_end=period.period_end,
            precision=period.precision,
        )

    # 比较基期必须由最终合并后的期间推导，不能沿用覆盖之前的规则窗口。
    comparison = _parse_comparison(period_text, period)
    looks_numeric = _asks_for_value(text, metric_code)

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
    if (
        intent is Intent.TEXT_EVIDENCE
        and _UNRESOLVED_POLICY_RE.search(text)
        and not any(pattern.search(text) for pattern, _terms in _DISCLOSURE_TOPICS)
    ):
        sources["text_subject"] = ResolutionSource.AMBIGUOUS
    unsupported_expression, requested_output_unit = parse_numeric_request(text)
    if _WHY_RE.search(text) or _DIAG_RE.search(text):
        # 原因/诊断题中提及算式或单位不代表要求执行数值变换。
        unsupported_expression, requested_output_unit = False, None
    if unsupported_expression:
        intent = Intent.COMPUTE
    elif requested_output_unit is not None:
        intent = Intent.FACT_QUERY if intent is Intent.TEXT_EVIDENCE else intent
    return ParsedQuery(
        query=text,
        intent=intent,
        constraints=constraints,
        comparison=comparison,
        unsupported_expression=unsupported_expression,
        requested_output_unit=requested_output_unit,
        looks_numeric=looks_numeric,
        sources=sources,
        llm_enrichment=llm_enrichment,
    )


def disclosure_query(parsed: ParsedQuery) -> str:
    """组合题检索明确的披露子句，财务约束仍使用整句解析结果。"""
    if parsed.intent is not Intent.DIAGNOSTIC:
        return parsed.query
    marker = _ADDITIONAL_DISCLOSURE_RE.search(parsed.query)
    if marker is None:
        return parsed.query
    text = re.sub(
        r"^\s*(?:for\s*)?(?:证据)?(?:回答)?\s*[:：]?\s*",
        "",
        parsed.query[marker.end() :],
        flags=re.IGNORECASE,
    ).strip()
    return text or parsed.query


_REPORT_QUESTION_PREFIX = re.compile(
    r"^\s*[^:：。！？?!\n]{0,100}?(?:年报|财报|报告)(?:中)?"
    r"(?:如何|怎么)?(?:描述|披露|说明)(?:了)?"
    r"(?:下列|以下|如下)(?:事项|问题|内容)\s*[:：]\s*"
)
_CITATION_REQUEST_SUFFIX = re.compile(
    r"(?<=[。！？?!])\s*请(?:引用|提供|附上|给出)(?:相关)?"
    r"(?:原文|出处|来源|引文|引用)(?:依据)?[。！？?!\s]*$"
)
_REPORT_LOCATOR_PREFIX = re.compile(
    r"^\s*(?:在|根据|按照)?(?:这|该|本)(?:一|份)?(?:年报|财报|报告|文档)(?:里|中)?"
    r"\s*[，,:：]?\s*"
    r"|^\s*(?:in|according to)\s+(?:this|the)\s+(?:annual\s+)?report\s*[,;:]?\s*",
    re.IGNORECASE,
)
_SYMBOL_REPORT_LOCATOR_PREFIX = re.compile(
    r"^\s*[A-Z][A-Z0-9.-]{0,15}\s*(?:年报|财报|报告)"
    r"(?:中|里|(?=如何|怎么))\s*[，,:：]?\s*"
)


def retrieval_query(parsed: ParsedQuery) -> str:
    """检索只投影用户的业务问题；原问句及完整约束仍供路由和来源资格使用。"""
    query = disclosure_query(parsed)
    if parsed.intent is Intent.TEXT_EVIDENCE and not parsed.looks_numeric:
        # 引用要求不属于证据主题；“原文”会误中切片的人工排版标记。
        query = _CITATION_REQUEST_SUFFIX.sub("", query).strip()
        # 单份原件已由文档集圈定，报告定位套话不应把封面/股票简称排在主题前。
        # 多文档及比较请求保留上下文，不能把主体关系从检索表达中裁掉。
        if len(parsed.constraints.allowed_doc_ids) == 1 and parsed.comparison is None:
            query = _REPORT_QUESTION_PREFIX.sub("", query).strip()
            query = _REPORT_LOCATOR_PREFIX.sub("", query).strip()
            query = _SYMBOL_REPORT_LOCATOR_PREFIX.sub("", query).strip()
        query = query or parsed.query
    if parsed.intent is not Intent.TEXT_EVIDENCE or not re.search(
        r"source\s+cell|定位.+原格", query, re.IGNORECASE
    ):
        return query
    metric = by_code(parsed.constraints.metric_code or "")
    if metric is None:
        return query
    label = re.search(r"\bconsolidated\s+(.+?)\s+source\s+cell\b", query, re.IGNORECASE)
    if label is None:
        label = re.search(
            r"\bconsolidated\s+(.+?)\s+for\s+(?:19|20)\d{2}-\d{2}-\d{2}",
            query,
            re.IGNORECASE,
        )
    aliases = [alias for alias in metric.aliases if alias.casefold() in query.casefold()]
    if label is not None:
        alias = label[1].strip()
    elif aliases:
        alias = max(aliases, key=len)
    else:
        return query
    scope = ""
    if parsed.constraints.scope is not None:
        scope = "合并" if re.search(r"[\u3400-\u9fff]", alias) else "consolidated"
        if str(parsed.constraints.scope) != "consolidated":
            scope = "母公司" if re.search(r"[\u3400-\u9fff]", alias) else "parent"
    # 完整期间仍留在 parsed 的答案资格门；切片缺列头时不让日期词挡住行召回。
    return " ".join(x for x in (alias, scope) if x)


def lexical_query(parsed: ParsedQuery) -> str:
    """中文披露主题附带英文检索词；不改模型问题、路由或最终答案约束。"""
    query = retrieval_query(parsed)
    if (
        parsed.intent is not Intent.TEXT_EVIDENCE
        or parsed.looks_numeric
        or not re.search(r"[\u3400-\u9fff]", query)
    ):
        return query
    terms = dict.fromkeys(
        term
        for pattern, aliases in _DISCLOSURE_TOPICS
        if pattern.search(query)
        for term in aliases.split()
        if not re.search(rf"\b{re.escape(term)}\b", query, re.IGNORECASE)
    )
    return " ".join((query, *terms))


def a_share_lexical_query(parsed: ParsedQuery, *, table_only: bool) -> str:
    """A reversible search-term projection for the reviewed A-share slice."""
    if table_only and (metric := by_code(parsed.constraints.metric_code or "")):
        if metric.code == "cash_at_end_of_period":
            return " ".join((metric.name_cn, "年末现金及现金等价物余额"))
        return metric.name_cn
    query = lexical_query(parsed)
    if parsed.intent is not Intent.TEXT_EVIDENCE:
        return query
    extra = (
        ("何时确认", "确认时点"),
        ("什么时候确认", "确认时点"),
        ("如何计量", "计量方法"),
        ("怎么计量", "计量方法"),
    )
    terms = tuple(
        dict.fromkeys(term for cue, term in extra if cue in parsed.query and term not in query)
    )
    return " ".join((query, *terms))


def formula_input_codes(code: str, formula: str | None = None) -> tuple[str, ...]:
    """可计算指标的输入 code 集合（供探针装载；与 calculations.py 同源）。

    公式来自指标字典（生产上由 `seed_metric_dict` 幂等播种，可随字典更新）。
    一条语法坏掉的公式以前会让 `ast.parse` 的 SyntaxError 直接逃出检索链路
    → Starlette 500，既不是信封也没有 trace_id，而排障时最需要的就是
    "哪个指标的哪条公式坏了"。改成 ConfigError（SYS_1007）：对外仍是 500，
    但带结构化 details 与 trace，消息里点名指标与公式原文。
    """
    metric = by_code(code)
    if metric is None or not metric.is_computed:
        return ()
    formula = formula or metric.calc_formula
    if not formula:
        return ()
    try:
        tree = ast.parse(formula, mode="eval")
    except SyntaxError as exc:
        raise ConfigError(
            f"指标 {code} 的计算公式不是合法表达式：{exc.msg}",
            details={"metric_code": code, "calc_formula": formula},
        ) from exc
    except ValueError as exc:
        # 空公式 / 含空字节等：parse 在词法阶段就拒，同样属于字典数据问题。
        raise ConfigError(
            f"指标 {code} 的计算公式无法解析",
            details={"metric_code": code, "calc_formula": formula},
        ) from exc
    return tuple(sorted({node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}))


__all__ = [
    "MONTH_RANGE_RE",
    "ExplicitConstraints",
    "analyze",
    "formula_input_codes",
    "has_month_range_period",
    "has_sub_annual_period",
    "has_unparsed_full_date",
    "last_day_of_month",
    "match_query_metrics",
    "month_range_months",
    "quarter_ordinal",
    "sequential_base_dates",
    "shift_year",
    "sub_annual_months",
    "yoy_base_dates",
]
