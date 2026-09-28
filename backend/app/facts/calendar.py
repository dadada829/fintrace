"""P2 事实层：期间归一（`calendar.py`）。

## 难在哪（真实样本的形态）

三大表的期间列头**很少写在一行里**，而且年份表头与取值列之间常隔着货币符号列。
MSFT 三大表实测（`$` 独占一列）：

```text
row 1:  (In millions, except…   2025  None  ''      2024  None
row 4:  Revenue                 $      281,724 ''   $      245,122
```

- **年份在 col 2/6，数值在 col 3/7** —— 按"含年份的那一列"记期间，取值列就拿不到期间；
- 月份与年份还可能分行（`June 30,` 在 col 0，`2025` 在 col 2）。

所以本模块做三件事：
1. `_scan_column_periods`：按列收集年份，再与月日拼成 `period_end`；
2. `_expand_to_column_g_groups`：把期间从表头列**扩展到它覆盖的整组列**
   （合并单元格的语义：一个表头覆盖它到下一个表头之间的所有列）；
3. `_segment_mode_columns`：识别"列是主体分部"的表（BABA 的 VIE 合并明细表），
   只保留 Consolidated 列。

## 不识别的形态（写进 fact_gaps，不猜）

- 只有年份没有月份（`2025` / `2024`）→ `period_end = 该年 12-31`，
  并在 `ColumnPeriod.precision` 里标 `year`（落库时降权；**注意 MSFT 财年 6 月底，
  这样填出来的 12-31 是错的**，所以这个标记至关重要）；
- `Q1` / `three months ended` 等季度形态**尚未在真实样本上验证**（10 份样本全是年报）。
"""

from __future__ import annotations

import re
from calendar import monthrange
from dataclasses import dataclass, replace
from datetime import date

from app.ingest.models import TableData

_YEAR_RE = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")
# 月份必须是**完整 token**。第一版用 `\b(jan|feb|mar|…)[a-z]*`，结果把 "Gross **mar**gin"
# 判成三月 —— MSFT 财年 6 月底被填成 3 月 31（实测踩到）。改成显式全名 + 缩写，
# 结尾词边界挡住前缀匹配；全名放前面，避免 sep 抢先匹配 september。
#
# 日组后面的 `(?!\d)`（2026-09-23 F-05 修）：没有它，"February 2025" 的日组会
# **吞掉四位年的前两位** → day=20，period_end 静默变成 2025-02-20（真实语料里
# "May 2035" / "As of December 2025" 就是这个形态）。加上后日组匹配不到数字时
# 整体回退，表示"只写了月"。
_MONTH_DAY_RE = re.compile(
    r"\b(january|february|march|april|june|july|august|september|october|november|december"
    r"|sept|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b\.?\s*(\d{1,2})?(?!\d)",
    re.I,
)
# Chinese filings commonly put the year/month/day markers directly next to the
# digits, with optional spaces around each marker.
_CN_YEAR_MONTH_RE = re.compile(
    r"(?<!\d)(?:19|20)\d{2}\s*年\s*(\d{1,2})\s*月(?:\s*(\d{1,2})\s*日?)?"
)
_CN_MONTH_DAY_RE = re.compile(r"(?<!\d)(\d{1,2})\s*月\s*(\d{1,2})\s*日")
_MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

PRECISION_YEAR = "year"
PRECISION_EXACT = "exact"

# 只在前 8 行找期间头：真实表头高度实测 1~3 级（`header.py`），
# 留 8 行是给"空行 + 单位行 + 日期行"这种松散排版留余量。
_MAX_HEADER_SCAN_ROWS = 8


@dataclass(frozen=True)
class ColumnPeriod:
    """一列的期间。`precision` 告诉下游这个日期是表里写全的还是补的。"""

    period_end: date
    precision: str
    period_start: date | None = None


def _year_of(text: str) -> int | None:
    match = _YEAR_RE.search(text)
    return int(match.group(0)) if match else None


def _month_day_of(text: str) -> tuple[int, int | None] | None:
    """单元格里的月/日。`March` 与 `mar` 都归一到 3（取前三个字母查表）。

    第二个元素 None = **只写了月**（`February 2025` / 裸 `March`）—— 日由调用方
    按该年该月的真月末补（`monthrange`），不在这一层拍 31：那样 11 月/9 月会得到
    `date(y, 11, 31)` 直接 ValueError（裸月份单元格在 jpm/gs 真实表头出现过 4 次）。
    """
    chinese = _CN_YEAR_MONTH_RE.search(text)
    if chinese is not None:
        return int(chinese.group(1)), (
            int(chinese.group(2)) if chinese.group(2) is not None else None
        )
    chinese = _CN_MONTH_DAY_RE.search(text)
    if chinese is not None:
        return int(chinese.group(1)), int(chinese.group(2))
    match = _MONTH_DAY_RE.search(text)
    if match is None:
        return None
    month = _MONTHS[match.group(1).lower()[:3]]
    day = int(match.group(2)) if match.group(2) else None
    return month, day


def _period_end(year: int, month: int, day: int | None) -> date:
    """月日补全：无日时取该年该月的**真月末**。

    财报期间必然结束在月末（`June 30,` / `March 31,` 形态），所以"只写月"时
    月末是唯一合理推断，仍标 `exact`（月份与年都是表里写了的）。
    """
    return date(year, month, day if day is not None else monthrange(year, month)[1])


def _scan_column_periods(table: TableData) -> dict[int, ColumnPeriod]:
    """扫表的前若干行，按列找出期间。

    两趟：先收"含年份的格子"，再用**同一列或更靠前的列**里的月日补全。
    后者处理 `June 30,`（col 0）与 `2025`（col 2）分行的形态 ——
    月份写在行首、年份写在值列上方，这是 SEC 申报的常见排版。
    """
    years: dict[int, int] = {}
    month_days: dict[int, tuple[int, int | None]] = {}
    if table.period_labels:
        for col, label in table.period_labels.items():
            year = _year_of(label)
            if year is not None:
                years[col] = year
                md = _month_day_of(label)
                if md is not None:
                    month_days[col] = md
        # PDF 位置提示只覆盖已验证的数值列，不再扫描被切碎的日期单元格。
        return {
            col: ColumnPeriod(
                _period_end(year, *month_days[col]) if col in month_days else date(year, 12, 31),
                PRECISION_EXACT if col in month_days else PRECISION_YEAR,
            )
            for col, year in years.items()
        }
    for row in table.grid[:_MAX_HEADER_SCAN_ROWS]:
        for col, cell in enumerate(row):
            if not cell:
                continue
            year = _year_of(cell)
            if year is not None and col not in years:
                years[col] = year
            md = _month_day_of(cell)
            if md is not None and col not in month_days:
                month_days[col] = md

    periods: dict[int, ColumnPeriod] = {}
    for col, year in years.items():
        md = month_days.get(col)
        if md is None:
            # 向左找最近的月日（同一"列组"的月份常写在行首）
            for other in sorted(month_days, reverse=True):
                if other <= col:
                    md = month_days[other]
                    break
        if md is None:
            periods[col] = ColumnPeriod(date(year, 12, 31), PRECISION_YEAR)
        else:
            periods[col] = ColumnPeriod(_period_end(year, md[0], md[1]), PRECISION_EXACT)
    return periods


# ---------------------------------------------------------------------------
# 分部列模式（BABA 20-F 的 VIE 合并明细表）
# ---------------------------------------------------------------------------

_SEGMENT_MARKERS = (
    "parent",
    "other subsidiaries",
    "major vie",
    "primary beneficiary",
    "elimination",
    "consolidated total",
    "合并",
    "抵销",
)
# 只认 "consolidated total"，**不认裸 consolidated**：BABA 表头里的
# `Other Subsidiaries and Consolidated Entities` 也是一个分部名（实测踩到）。
_CONSOLIDATED_TOTAL_RE = re.compile(r"consolidated\s+total|合并", re.I)
# "For the year ended March 31, 2025" / "Year ended December 31, 2025"
_PERIOD_SENTENCE_RE = re.compile(
    r"(?:year|quarter|period)[s]?\s+ended\s+"
    r"([a-z]{3,9})\.?\s*(\d{1,2})?,?\s*((?:19|20)\d{2})",
    re.I,
)
_DATE_IN_TEXT_RE = re.compile(r"([a-z]{3,9})\.?\s+(\d{1,2}),?\s+((?:19|20)\d{2})", re.I)


def _consolidated_total_columns(table: TableData) -> list[int]:
    """表头里明确表示"合并口径合计"的列号。"""
    columns: list[int] = []
    for row in table.grid[:_MAX_HEADER_SCAN_ROWS]:
        for col, cell in enumerate(row):
            if cell and _CONSOLIDATED_TOTAL_RE.search(cell) and col not in columns:
                columns.append(col)
    return columns


def _header_period(table: TableData) -> ColumnPeriod | None:
    """从表头文字里找**唯一的**期间（分部列模式用）。

    优先整句形态（`For the year ended March 31, 2025`），
    回退到任意"月 日, 年"（BABA 实测两种都在表头出现过）。
    """
    header_text = " ".join(
        cell for row in table.grid[:_MAX_HEADER_SCAN_ROWS] for cell in row if cell
    )
    for regex in (_PERIOD_SENTENCE_RE, _DATE_IN_TEXT_RE):
        match = regex.search(header_text)
        if match is None:
            continue
        month = _MONTHS.get(match.group(1).lower()[:3])
        if month is None:
            continue
        day = int(match.group(2)) if match.group(2) else 31
        year = int(match.group(3))
        return ColumnPeriod(date(year, month, day), PRECISION_EXACT)
    return None


def _segment_mode_columns(
    table: TableData, periods: dict[int, ColumnPeriod]
) -> dict[int, ColumnPeriod]:
    """分部列模式：只保留 Consolidated 列，期间取表头整句。

    判定条件是"表头里出现了分部措辞" —— 没有分部措辞就原样返回，
    避免把普通单期间表误判成分部表。
    """
    header_text = " ".join(
        cell for row in table.grid[:_MAX_HEADER_SCAN_ROWS] for cell in row if cell
    ).lower()
    if not any(marker in header_text for marker in _SEGMENT_MARKERS):
        return periods
    markers = _consolidated_total_columns(table)
    if not markers:
        return {}
    period = _header_period(table)
    if period is None:
        return {}
    # 合并单元格展开后，**数值在标记列的右侧**：BABA 的 "Consolidated Total"
    # 写在 col 22，而数值在 col 23/27（RMB 与 US$ 两组）。所以从最后一个标记列
    # 起把右侧全部列纳入取值范围，由 `parse_number` 决定谁真有数字。
    return dict.fromkeys(range(markers[-1], table.n_cols), period)


def _expand_to_column_groups(
    table: TableData, periods: dict[int, ColumnPeriod]
) -> dict[int, ColumnPeriod]:
    """把期间从**表头列**扩展到它覆盖的整组列。

    为什么必须扩展：年份表头常落在货币符号列上方、数值在右边一列（见模块 docstring
    的 MSFT 实例）。按"含年份的那一列"记期间，取值列就拿不到期间，
    于是每一行都变成"没有可归属期间的数值"而进 fact_gaps。
    合并单元格的语义就是"这一个表头覆盖它到下一个表头之间的所有列"，照此扩展。
    """
    if not periods:
        return {}
    headers = sorted(periods)
    expanded: dict[int, ColumnPeriod] = {}
    for index, header_col in enumerate(headers):
        end = headers[index + 1] if index + 1 < len(headers) else table.n_cols
        for col in range(header_col, end):
            expanded[col] = periods[header_col]
    return expanded


def _detect_period_columns(table: TableData) -> dict[int, ColumnPeriod]:
    """表格的取值列映射：列号 → `ColumnPeriod`。找不到期间返回空 dict。

    两种列语义（**实测出来的，不是设计出来的**）：

    1. **每列一个期间**（美股 10-K 常态）：表头行按列写 `2025` / `2024`；
    2. **列是主体分部**（BABA 20-F 的 VIE 合并明细表）：表头是
       `Parent | Other Subsidiaries | Major VIEs | Primary Beneficiaries |
       Eliminations | Consolidated Total`，全表共用一个期间。
       这时只认 Consolidated 列 —— 其余列是母公司 / VIE 单体数字，
       把它们当事实就是"公司对、报表错"的直接成因（2026-09-20 检索实测里
       GS 母公司单体片排到第 27 名就是这么来的）。

    返回值同时是"哪些列能取值"的最终答案；非数值判据仍由 `parse_number` 把关
    （与质量闸门同源）。
    """
    if table.statement_kind.value == "other":
        # 附注表的期间形态未验证（样本里的 other 表以分部/附注为主），
        # 现在扫了只会给出不可信的期间，所以明确不扫。
        return {}
    # 模式判定必须用**扩展前**的表头列数：一个年份表头扩展后也会覆盖多列，
    # 用扩展后的数量判会把 VIE 明细表误判成"每列一个期间"（实测踩到：BABA 的
    # 分部列被当成期间列，取到 Other Subsidiaries 的 833,583 而不是
    # Consolidated Total 的 996,347）。
    raw = _scan_column_periods(table)
    if table.period_labels:
        return raw  # 几何提示已经指向数值列，扩展会把附注号误当金额
    if len(raw) >= 2:
        return _expand_to_column_groups(table, raw)
    return _segment_mode_columns(table, _expand_to_column_groups(table, raw))


def detect_period_columns(table: TableData) -> dict[int, ColumnPeriod]:
    """期间起点只从年度/月份数的明确声明推导，不按期末猜年度。"""
    from app.ingest.header import header_path_levels

    periods = _detect_period_columns(table)
    for col, period in list(periods.items()):
        contexts = {
            context
            for (row, column), context in table.cell_periods.items()
            if column == col
            and context[0][:4] == str(period.period_end.year)
            and (context[1] is None) == (table.statement_kind.value == "balance_sheet")
        }
        if len(contexts) == 1:
            context_end, context_start = next(iter(contexts))
            periods[col] = ColumnPeriod(
                date.fromisoformat(context_end),
                PRECISION_EXACT,
                date.fromisoformat(context_start) if context_start else None,
            )
    if table.statement_kind.value == "balance_sheet":
        return periods
    levels = header_path_levels(table)
    header_limit = max(table.header_rows, _MAX_HEADER_SCAN_ROWS)
    common = " ".join((row[0] or "") for row in table.grid[:header_limit] if row)
    for col, period in periods.items():
        column_context = " ".join([*levels.get(col, []), table.period_labels.get(col, "")])
        text = " ".join([common, column_context]).lower()
        lengths: set[int] = set()
        for phrase, months in (
            (r"\bthree\s+months\b", 3),
            (r"\bsix\s+months\b", 6),
            (r"\bnine\s+months\b", 9),
            (r"\b(?:fiscal\s+)?years?\s+ended\b", 12),
        ):
            if re.search(phrase, text):
                lengths.add(months)
        if "年度" in text:
            lengths.add(12)
        if len(lengths) == 1 and period.period_start is None:
            months = next(iter(lengths))
            end = period.period_end
            # 从结束月份后的第一天回移 months，处理跨年与非十二月财年。
            month_index = end.year * 12 + end.month - months
            start = date(month_index // 12, month_index % 12 + 1, 1)
            if end.day == monthrange(end.year, end.month)[1]:
                # 中国上市公司年报以公历年度为报告期。列头明确写出“2024年度”
                # 时，起止日均已确定；单独出现“2024”仍保留 year 精度，避免猜财年。
                explicit_cn_year = re.search(
                    rf"(?<!\d){period.period_end.year}\s*年度", column_context
                )
                exact_cn_calendar_year = (
                    explicit_cn_year is not None and end.month == 12 and end.day == 31
                )
                periods[col] = replace(
                    period,
                    precision=PRECISION_EXACT if exact_cn_calendar_year else period.precision,
                    period_start=start,
                )
    return periods


__all__ = ["PRECISION_EXACT", "PRECISION_YEAR", "ColumnPeriod", "detect_period_columns"]
