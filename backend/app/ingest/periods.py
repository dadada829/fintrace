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
- 中文 `2024年1-3月` 期间范围已用巨潮正式一季报样本验证；英文 `Q1` /
  `three months ended` 等表头形态仍未在真实样本中验证。
"""

from __future__ import annotations

import re
from calendar import monthrange
from dataclasses import dataclass, replace
from datetime import date

from app.ingest.models import Extractor, TableData
from app.observability.logging import get_logger

_logger = get_logger(__name__)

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
_CN_YEAR_MONTH_RANGE_RE = re.compile(
    r"(?<!\d)((?:19|20)\d{2})\s*年\s*(\d{1,2})\s*[-至~～]\s*(\d{1,2})\s*月"
)
_CN_MONTH_RANGE_RE = re.compile(r"(?<!\d)(\d{1,2})\s*[-至~～]\s*(\d{1,2})\s*月")
_CN_FIRST_THREE_QUARTERS_RE = re.compile(r"前\s*三\s*季度|前\s*三\s*季")
_CN_QUARTER_RE = re.compile(r"(?<!前)第?\s*([一二三四1-4])\s*季度")
_CN_MONTH_DAY_RE = re.compile(r"(?<!\d)(\d{1,2})\s*月\s*(\d{1,2})\s*日")
_CN_QUARTER_NUMBER = {"一": 1, "二": 2, "三": 3, "四": 4, "1": 1, "2": 2, "3": 3, "4": 4}
_EN_QUARTER_RE = re.compile(r"\b(?:([1-4])(?:st|nd|rd|th)\s+Q(?:uarter)?|Q([1-4]))\b", re.I)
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
_DATED_STATEMENT_HEADER = re.compile(
    r"^(for the year ended|as at|as of|at)\s+(\d{1,2})\s+"
    r"(january|february|march|april|june|july|august|september|october|november|december"
    r"|sept|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\.?\s+((?:19|20)\d{2})$",
    re.I,
)

PRECISION_YEAR = "year"
PRECISION_EXACT = "exact"

# 只在前 8 行找期间头：真实表头高度实测 1~3 级（`header.py`），
# 留 8 行是给"空行 + 单位行 + 日期行"这种松散排版留余量。
_MAX_HEADER_SCAN_ROWS = 8


def _header_scan_end(table: TableData) -> int:
    end = _MAX_HEADER_SCAN_ROWS
    if table.extractor is Extractor.HTML_TABLE:
        evidence = table.inline_source_evidence
        if evidence and evidence.cells:
            # Legacy sparse grids may undercount header_rows. Original monetary
            # bindings give the reliable boundary before dated body labels.
            end = min(end, min(row for row, _ in evidence.cells))
    return end


def is_note_reference_heading(text: str) -> bool:
    return (
        re.fullmatch(
            r"notes?|附注(?:\s*(?:编号|[一二三四五六七八九十]+))?|注释", text.strip(), re.I
        )
        is not None
    )


def source_column_roles(table: TableData) -> dict[str, str]:
    """只记录可见列头证明的附注号和实体组成列；供取值和写入共同使用。"""
    from app.ingest.header import header_path_levels

    end = min(_header_scan_end(table), table.header_rows or _MAX_HEADER_SCAN_ROWS)
    view = TableData(grid=table.grid, spans=table.spans, header_rows=end)
    levels = header_path_levels(view)
    aggregate = re.compile(r"consolidated(?:\s+totals?)?", re.I)
    subsets = re.compile(r"parent|subsidiar|variable interest|wfoe|eliminat", re.I)
    partitioned = any(subsets.search(part) for parts in levels.values() for part in parts)
    has_aggregate = any(
        aggregate.fullmatch(part.strip()) for parts in levels.values() for part in parts
    )
    roles = {str(col): "note_reference" for col in table.note_reference_columns}
    for col, parts in levels.items():
        notes = [i for i, part in enumerate(parts) if is_note_reference_heading(part)]
        if notes and not any(_YEAR_RE.search(part) for part in parts[notes[-1] + 1 :]):
            roles[str(col)] = "note_reference"
        elif str(col) not in roles and partitioned and has_aggregate:
            group = [
                "consolidated_total" if aggregate.fullmatch(part.strip()) else "entity_subset"
                for part in parts
                if aggregate.fullmatch(part.strip()) or subsets.search(part)
            ]
            roles[str(col)] = group[-1] if group else "entity_subset"
    return roles


def _statement_header_month_day(table: TableData, years: set[int]) -> tuple[int, int] | None:
    """裸年份位置提示继承同表明确日期；只认原表完整年度/时点声明。"""
    if table.extractor not in {Extractor.PDF_LINES, Extractor.PDF_TEXT}:
        return None
    allowed = (
        {"for the year ended"}
        if table.statement_kind.value in {"income_statement", "cash_flow"}
        else {"as at", "as of", "at"}
    )
    found = set()
    for row in table.grid[:_MAX_HEADER_SCAN_ROWS]:
        text = " ".join(" ".join(cell for cell in row if cell).split())
        match = _DATED_STATEMENT_HEADER.fullmatch(text)
        if match is None or match[1].lower() not in allowed or int(match[4]) not in years:
            continue
        day, month, year = int(match[2]), _MONTHS[match[3].lower()[:3]], int(match[4])
        try:
            date(year, month, day)
        except ValueError:
            return None
        found.add((month, day))
    return next(iter(found)) if len(found) == 1 else None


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


def _explicit_chinese_duration(text: str, year: int) -> ColumnPeriod | None:
    """Parse an explicit Chinese quarter or month range attached to one value column."""
    month_range = _CN_MONTH_RANGE_RE.search(text)
    if month_range is not None:
        start_month, end_month = map(int, month_range.groups())
        if 1 <= start_month <= end_month <= 12:
            return ColumnPeriod(
                _period_end(year, end_month, None),
                PRECISION_EXACT,
                date(year, start_month, 1),
            )

    if _CN_FIRST_THREE_QUARTERS_RE.search(text):
        return ColumnPeriod(date(year, 9, 30), PRECISION_EXACT, date(year, 1, 1))

    quarter = _CN_QUARTER_RE.search(text)
    if quarter is None:
        return None
    quarter_number = _CN_QUARTER_NUMBER[quarter.group(1)]
    start_month = (quarter_number - 1) * 3 + 1
    end_month = quarter_number * 3
    return ColumnPeriod(
        _period_end(year, end_month, None),
        PRECISION_EXACT,
        date(year, start_month, 1),
    )


def _quarter_report_column_periods(table: TableData) -> dict[int, ColumnPeriod]:
    """Use a uniquely identified A-share quarter filing with explicit statement headers."""
    report_end = table.filing_period_end
    if report_end is None or table.header_rows <= 0:
        return {}

    if table.statement_kind.value == "balance_sheet":
        labels = {
            "current": ("期末余额", "本报告期末"),
            "prior": ("期初余额", "上年度末", "上年年末"),
        }
    elif table.statement_kind.value in {"income_statement", "cash_flow"}:
        labels = {
            "current": ("本期发生额",),
            "prior": ("上期发生额",),
        }
    else:
        return {}

    numeric_columns = [col for col, count in enumerate(table.numeric_column_counts()) if count > 0]
    if not numeric_columns:
        return {}
    assignments: dict[str, set[int]] = {name: set() for name in labels}
    header_rows = min(table.header_rows, _MAX_HEADER_SCAN_ROWS, table.n_rows)
    for row_idx, row in enumerate(table.grid[:header_rows]):
        for header_col, cell in enumerate(row):
            if not cell:
                continue
            matches = [
                name
                for name, phrases in labels.items()
                if any(phrase in cell for phrase in phrases)
            ]
            if len(matches) != 1:
                continue
            target_col = numeric_column_for_header(table, row_idx, header_col, numeric_columns)
            if target_col is not None:
                assignments[matches[0]].add(target_col)

    if any(len(columns) != 1 for columns in assignments.values()):
        return {}
    current_col = next(iter(assignments["current"]))
    prior_col = next(iter(assignments["prior"]))
    if current_col == prior_col:
        return {}

    if table.statement_kind.value == "balance_sheet":
        prior_end = date(report_end.year - 1, 12, 31)
        return {
            current_col: ColumnPeriod(report_end, PRECISION_EXACT),
            prior_col: ColumnPeriod(prior_end, PRECISION_EXACT),
        }

    prior_end = date(report_end.year - 1, report_end.month, report_end.day)
    return {
        current_col: ColumnPeriod(report_end, PRECISION_EXACT, date(report_end.year, 1, 1)),
        prior_col: ColumnPeriod(prior_end, PRECISION_EXACT, date(prior_end.year, 1, 1)),
    }


def numeric_column_for_header(
    table: TableData,
    row: int,
    header_col: int,
    numeric_columns: list[int],
) -> int | None:
    """按原格几何或唯一邻列匹配表头与金额列；几何歧义时不回退猜列。"""
    header_bbox = table.cell_bboxes.get((row, header_col))
    if header_bbox is not None and table.numeric_column_edges:
        distances = sorted(
            (abs(table.numeric_column_edges[col] - header_bbox.x1), col)
            for col in numeric_columns
            if col in table.numeric_column_edges
        )
        if distances and distances[0][0] <= 40:
            if len(distances) == 1 or distances[1][0] - distances[0][0] > 4:
                return distances[0][1]
            return None

    distances_by_index = sorted((abs(col - header_col), col) for col in numeric_columns)
    if not distances_by_index or distances_by_index[0][0] > 2:
        return None
    if len(distances_by_index) > 1 and distances_by_index[1][0] == distances_by_index[0][0]:
        return None
    return distances_by_index[0][1]


def annotate_annual_relative_columns(table: TableData) -> None:
    """Bind relative annual headers using an original calendar-year witness and column geometry."""
    context = table.quality.extraction_parameters
    report_end = context.get("report_period_end")
    statement_end = context.get("statement_period_end")
    accounting_year = bool(context.get("accounting_year_text"))
    if report_end is not None and statement_end is not None and report_end != statement_end:
        return
    annual_end = report_end if context.get("report_period_text") else statement_end
    balance = table.title in {"合并资产负债表", "母公司资产负债表"}
    flow = table.title in {"合并利润表", "母公司利润表", "合并现金流量表", "母公司现金流量表"}
    if (
        table.period_labels
        or table.context_error
        or table.source_authority == "mda"
        or table.extractor not in {Extractor.PDF_LINES, Extractor.PDF_TEXT}
        or table.filing_period_end is not None
        or not (balance or flow)
        or not isinstance(annual_end, str)
        or re.fullmatch(r"(?:19|20)\d{2}-12-31", annual_end) is None
        or not table.numeric_column_edges
    ):
        return
    year = int(annual_end[:4])
    if report_end is not None and context.get("report_period_start") != f"{year}-01-01":
        return
    if (report_end is None or flow) and not accounting_year:
        return
    header = table.grid[: table.header_rows]
    if any(_year_of(cell) is not None for row in header for cell in row if cell):
        return  # Preserve an explicit period even if geometry could not align it.
    labels = (
        {
            "期末余额": year,
            "期初余额": year - 1,
            "本年年末数": year,
            "上年年末数": year - 1,
            "年末数": year,
            "年初数": year - 1,
        }
        if balance
        else {"本年金额": year, "上年金额": year - 1}
    )
    assignments: dict[int, set[int]] = {year: set(), year - 1: set()}
    columns = sorted(table.numeric_column_edges)
    for row, cells in enumerate(header):
        for col, raw in enumerate(cells):
            label = re.sub(r"\s+", "", raw or "")
            box = table.cell_bboxes.get((row, col))
            if label not in labels or box is None:
                continue
            target = numeric_column_for_header(table, row, col, columns)
            if target is not None and abs(table.numeric_column_edges[target] - box.x1) <= 40:
                assignments[labels[label]].add(target)
    if any(len(targets) != 1 for targets in assignments.values()):
        return
    mapped = {next(iter(targets)): value for value, targets in assignments.items()}
    if len(mapped) == 2:
        suffix = "年12月31日" if balance else "年1-12月"
        table.period_labels = {col: f"{value}{suffix}" for col, value in mapped.items()}


def _has_explicit_cn_annual_year(table: TableData, col: int, year: int) -> bool:
    """Whether a nearby header cell explicitly labels this value column as a year."""
    context = table.quality.extraction_parameters
    # A bare year may use the report's explicitly defined Jan-Dec period only
    # for a standalone primary flow statement. Keep the literal declaration in
    # the persisted extraction metadata; never infer a period from a filename.
    if (
        table.source_authority != "mda"
        and re.fullmatch(
            r"(?:合并|母公司|银行|公司)(?:利润表|损益表|现金流量表)", table.title or ""
        )
        and not re.search(
            r"季度|半年度|个月|[1-9一二三四五六七八九十]+月",
            " ".join(cell or "" for row in table.grid[: table.header_rows] for cell in row),
        )
    ):
        if (
            context.get("report_period_start") == f"{year}-01-01"
            and context.get("report_period_end") == f"{year}-12-31"
        ):
            return True
        # 比较列的精确期间还需要会计政策明确每年采用同一公历年度。
        if (
            context.get("accounting_year_text")
            and context.get("report_period_start") == f"{year + 1}-01-01"
            and context.get("report_period_end") == f"{year + 1}-12-31"
            and len(table.period_labels) == 2
            and {
                label.replace(" ", "").removesuffix("年") for label in table.period_labels.values()
            }
            == {str(year), str(year + 1)}
        ):
            return True
    pattern = re.compile(r"(?:19|20)\d{2}\s*年度")
    start = max(table.label_column + 1, col - 2)
    end = min(table.n_cols, col + 3)
    return any(
        (cell := row[header_col]) is not None
        and pattern.fullmatch(cell.strip()) is not None
        and _year_of(cell) == year
        for row in table.grid[:_MAX_HEADER_SCAN_ROWS]
        for header_col in range(start, min(end, len(row)))
    )


def _scan_column_periods(table: TableData) -> dict[int, ColumnPeriod]:
    """扫表的前若干行，按列找出期间。

    两趟：先收"含年份的格子"，再用**同一列或更靠前的列**里的月日补全。
    后者处理 `June 30,`（col 0）与 `2025`（col 2）分行的形态 ——
    月份写在行首、年份写在值列上方，这是 SEC 申报的常见排版。
    """
    years: dict[int, int] = {}
    month_days: dict[int, tuple[int, int | None]] = {}
    month_ranges: dict[int, tuple[int, int]] = {}
    if table.period_labels:
        for col, label in table.period_labels.items():
            year = _year_of(label)
            if year is not None:
                years[col] = year
                month_range = _CN_YEAR_MONTH_RANGE_RE.search(label)
                if month_range is not None:
                    month_ranges[col] = (
                        int(month_range.group(2)),
                        int(month_range.group(3)),
                    )
                else:
                    md = _month_day_of(label)
                    if md is not None:
                        month_days[col] = md
        # PDF 位置提示只覆盖已验证的数值列，不再扫描被切碎的日期单元格。
        statement_month_day = _statement_header_month_day(table, set(years.values()))
        labeled_periods: dict[int, ColumnPeriod] = {}
        for col, year in years.items():
            try:
                if col in month_ranges:
                    start_month, end_month = month_ranges[col]
                    labeled_periods[col] = ColumnPeriod(
                        _period_end(year, end_month, None),
                        PRECISION_EXACT,
                        date(year, start_month, 1),
                    )
                elif col in month_days:
                    labeled_periods[col] = ColumnPeriod(
                        _period_end(year, *month_days[col]), PRECISION_EXACT
                    )
                elif statement_month_day is not None:
                    labeled_periods[col] = ColumnPeriod(
                        _period_end(year, *statement_month_day), PRECISION_EXACT
                    )
                else:
                    explicit_annual = _has_explicit_cn_annual_year(table, col, year)
                    annual_start = (
                        date(year, 1, 1)
                        if explicit_annual
                        and table.statement_kind.value in {"income_statement", "cash_flow"}
                        else None
                    )
                    labeled_periods[col] = ColumnPeriod(
                        date(year, 12, 31),
                        PRECISION_EXACT if explicit_annual else PRECISION_YEAR,
                        annual_start,
                    )
            except (ValueError, OverflowError):
                table.invalid_period_columns.add(col)
                _logger.warning(
                    "invalid_period_header", extra={"table_ordinal": table.ordinal, "column": col}
                )
        return labeled_periods
    for row in table.grid[: _header_scan_end(table)]:
        for col, cell in enumerate(row):
            if not cell:
                continue
            year = _year_of(cell)
            if year is not None and col not in years:
                years[col] = year
            month_range = _CN_YEAR_MONTH_RANGE_RE.search(cell)
            if month_range is not None and col not in month_ranges:
                month_ranges[col] = (
                    int(month_range.group(2)),
                    int(month_range.group(3)),
                )
            md = _month_day_of(cell)
            if md is not None and col not in month_days:
                month_days[col] = md

    periods: dict[int, ColumnPeriod] = {}
    for col, year in years.items():
        try:
            if col in month_ranges:
                start_month, end_month = month_ranges[col]
                periods[col] = ColumnPeriod(
                    _period_end(year, end_month, None),
                    PRECISION_EXACT,
                    date(year, start_month, 1),
                )
                continue
            md = month_days.get(col)
            if md is None:
                # 向左找最近的月日（同一"列组"的月份常写在行首）
                for other in sorted(month_days, reverse=True):
                    if other <= col:
                        md = month_days[other]
                        break
            if md is None:
                explicit_annual = _has_explicit_cn_annual_year(table, col, year)
                annual_start = (
                    date(year, 1, 1)
                    if explicit_annual
                    and table.statement_kind.value in {"income_statement", "cash_flow"}
                    else None
                )
                periods[col] = ColumnPeriod(
                    date(year, 12, 31),
                    PRECISION_EXACT if explicit_annual else PRECISION_YEAR,
                    annual_start,
                )
            else:
                periods[col] = ColumnPeriod(_period_end(year, md[0], md[1]), PRECISION_EXACT)
        except (ValueError, OverflowError):
            table.invalid_period_columns.add(col)
            _logger.warning(
                "invalid_period_header", extra={"table_ordinal": table.ordinal, "column": col}
            )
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
        day = int(match.group(2)) if match.group(2) else None
        year = int(match.group(3))
        try:
            return ColumnPeriod(_period_end(year, month, day), PRECISION_EXACT)
        except (ValueError, OverflowError):
            _logger.warning("invalid_period_header", extra={"table_ordinal": table.ordinal})
            return None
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
    roles = source_column_roles(table)
    numeric_cols = [
        col
        for col, count in enumerate(table.numeric_column_counts())
        if count > 0 and col not in periods and roles.get(str(col)) != "note_reference"
    ]
    left_aligned = {
        header_col: max(
            (col for col in numeric_cols if 0 < header_col - col <= 2),
            default=None,
        )
        for header_col in headers
    }
    right_aligned = {
        header_col: min(
            (col for col in numeric_cols if 0 < col - header_col <= 2),
            default=None,
        )
        for header_col in headers
    }
    ambiguous_cols = {
        col for col in set(left_aligned.values()) & set(right_aligned.values()) if col is not None
    }
    left_votes = sum(col is not None for col in left_aligned.values())
    right_votes = sum(col is not None for col in right_aligned.values())
    if left_votes > right_votes:
        # Some native PDFs place the year heading just to the right of its amount column
        # (observed in Wuliangye's 2024 report). Map the adjacent numeric column back to
        # that heading so the prior-year value is not assigned the current-year period.
        for header_col, numeric_col in left_aligned.items():
            if numeric_col is not None:
                expanded[numeric_col] = periods[header_col]
    elif left_votes == right_votes and ambiguous_cols:
        # A numeric column between two nearby period headings can be claimed by both
        # layouts (right of the prior heading and left of the next). Keep the established
        # group expansion for compatibility, but make the unresolved assignment visible.
        _logger.warning(
            "period_column_layout_vote_tied",
            extra={
                "table_ordinal": table.ordinal,
                "columns": sorted(ambiguous_cols),
                "left_votes": left_votes,
                "right_votes": right_votes,
            },
        )
    return expanded


def _english_quarter_columns(table: TableData) -> dict[int, ColumnPeriod] | None:
    """明确公历财年＋每列唯一的年份／季度才输出，含歧义季度表不降级成年份表。"""
    from app.ingest.header import header_path_levels

    levels = header_path_levels(table)
    if not any(_EN_QUARTER_RE.search(part) for parts in levels.values() for part in parts):
        return None
    report_end = table.filing_period_end
    if report_end is None or (report_end.month, report_end.day) != (12, 31):
        return {}
    periods: dict[int, ColumnPeriod] = {}
    for col, parts in levels.items():
        text = " ".join(parts)
        quarters = {int(first or second) for first, second in _EN_QUARTER_RE.findall(text)}
        if not quarters:
            continue
        years = {int(year) for year in _YEAR_RE.findall(text)}
        if len(years) != 1 or len(quarters) != 1:
            return {}
        year, quarter = next(iter(years)), next(iter(quarters))
        end_month = quarter * 3
        periods[col] = ColumnPeriod(
            _period_end(year, end_month, None), PRECISION_EXACT, date(year, end_month - 2, 1)
        )
    return periods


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
    quarterly = _english_quarter_columns(table)
    if quarterly is not None:
        return quarterly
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

    table.invalid_period_columns.clear()
    periods = _detect_period_columns(table)
    for col in table.invalid_period_columns:
        periods.pop(col, None)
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
    report_periods = _quarter_report_column_periods(table)
    if report_periods:
        # 期末/期初、本期/上期列头与唯一季报标题合起来比模糊年份提示更具体。
        periods = report_periods
    roles = source_column_roles(table)
    periods = {
        col: period
        for col, period in periods.items()
        if roles.get(str(col)) not in {"note_reference", "entity_subset"}
    }
    if table.statement_kind.value == "balance_sheet":
        return periods
    levels = header_path_levels(table)
    header_limit = min(max(table.header_rows, _MAX_HEADER_SCAN_ROWS), table.n_rows)
    common = " ".join((row[0] or "") for row in table.grid[:header_limit] if row)
    for col, period in periods.items():
        grid_context = " ".join(
            row[col] or "" for row in table.grid[:header_limit] if col < len(row)
        )
        column_context = " ".join(
            [*levels.get(col, []), table.period_labels.get(col, ""), grid_context]
        )
        text = " ".join([common, column_context]).lower()
        explicit_duration = _explicit_chinese_duration(column_context, period.period_end.year)
        if explicit_duration is not None:
            periods[col] = explicit_duration
            continue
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
