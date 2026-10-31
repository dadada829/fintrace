"""附注表内的可见标题与日期区域；不使用候选数值反推区域或期间。"""

from __future__ import annotations

import calendar
import re
from datetime import date

from app.ingest.header import header_path_levels
from app.ingest.models import TableData


def clean_label(text: str) -> str:
    return re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text).strip()


def row_dates(label: str) -> set[date]:
    dates = set()
    for month in range(1, 13):
        for match in re.finditer(
            rf"\b(?:{calendar.month_name[month]}|{calendar.month_abbr[month]})\s+(\d{{1,2}}),?\s*(\d{{4}})\b",
            label,
            re.I,
        ):
            try:
                dates.add(date(int(match[2]), month, int(match[1])))
            except ValueError:
                return set()
    return dates


def balance_row_days(label: str) -> set[tuple[int, int]]:
    """余额行可以只声明月日；行名里的准备金等说明日期不是余额期间。"""
    if not re.match(
        r"^(?:goodwill\s*(?:[-–—]|at\b|as of\b)|balances?\s+(?:as of|at)\b|as of\b|at\b)",
        clean_label(label),
        re.I,
    ):
        return set()
    return {
        (month, int(match[1]))
        for month in range(1, 13)
        for match in re.finditer(
            rf"\b(?:{calendar.month_name[month]}|{calendar.month_abbr[month]})\s+(\d{{1,2}})\b",
            label,
            re.I,
        )
    }


def receivable_allowance_label(label: str) -> bool:
    match = re.fullmatch(
        r"(?:accounts|trade) receivables?,?\s+net of allowances?\b(.*)", label, re.I
    )
    if not match:
        return False
    allowed = {
        "for",
        "credit",
        "loss",
        "losses",
        "doubtful",
        "accounts",
        "of",
        "as",
        "and",
        "respectively",
        "rmb",
        "cny",
        "usd",
        "us",
        "eur",
        "gbp",
        "hkd",
        *(calendar.month_name[m].casefold() for m in range(1, 13)),
        *(calendar.month_abbr[m].casefold() for m in range(1, 13)),
    }
    return set(re.findall(r"[a-z]+", match[1].casefold())) <= allowed


def standalone_label(table: TableData, row: int) -> str:
    evidence = table.inline_source_evidence
    if evidence and any(r == row for r, _ in evidence.cells):
        return ""
    cells = list(dict.fromkeys(clean_label(c) for c in table.grid[row] if c and clean_label(c)))
    if len(cells) != 1 or len(cells[0]) > 160:
        return ""
    return cells[0]


def date_marker(table: TableData, row: int) -> str:
    text = standalone_label(table, row)
    dates = row_dates(text)
    if len(dates) != 1 or not re.match(r"^(?:as of|balances? (?:as of|at))\b", text, re.I):
        return ""
    if set(re.findall(r"\b(?:19|20)\d{2}\b", text)) != {str(next(iter(dates)).year)}:
        return ""
    return text


def date_region_start(table: TableData, row: int) -> int | None:
    return next((r for r in range(row - 1, -1, -1) if date_marker(table, r)), None)


def _header_view(table: TableData, col: int, start: int, end: int) -> str:
    grid = table.grid[start:end]
    spans = {(r - start, c): span for (r, c), span in table.spans.items() if start <= r < end}
    view = TableData(grid=grid, spans=spans, header_rows=len(grid))
    header = " ".join(header_path_levels(view).get(col, []))
    if not re.search(r"\b(?:19|20)\d{2}\b", header):
        raw = " ".join(c for line in grid for c in line if c)
        dates = row_dates(raw)
        years = set(re.findall(r"\b(?:19|20)\d{2}\b", raw))
        if len(dates) == 1 and years == {str(next(iter(dates)).year)}:
            header += " " + next(iter(dates)).strftime("%B %d, %Y")
    return header


def balance_header(table: TableData, col: int, *, row: int | None = None) -> str:
    evidence = table.inline_source_evidence
    money_rows = {r for r, _ in evidence.cells} if evidence else set()
    first = min(money_rows, default=table.header_rows)
    depth = min(table.header_rows, first)
    # “Balance as of …”是表体的日期声明，即使弱表头探测将它算进表头。
    for r in range(depth):
        if date_marker(table, r).lower().startswith("balance"):
            depth = r
            break
    base = _header_view(table, col, 0, depth)
    if row is None:
        return base
    from app.facts.source_semantics import source_row_label

    # 有日期的数据行自行声明余额日期，不从此前表体日期继承。
    if balance_row_days(source_row_label(table, row)):
        return base
    start = date_region_start(table, row)
    if start is None:
        return base
    end = min((r for r in money_rows if start < r <= row), default=row)
    local = _header_view(table, col, start, end)
    # 重复的列头明确开启新区域；仅日期分区则保留原 Total 等列头及冲突年度。
    if re.search(r"\b(?:net|gross|accumulated|total|consolidated)\b", local, re.I):
        return local
    return base + " " + local


def metric_region(table: TableData, row: int) -> tuple[int, int, str]:
    """原格独立小标题划分混合表；准备、累计值与日期声明属于区域内部。"""
    headings = []
    for r in range(len(table.grid)):
        text = standalone_label(table, r)
        if not text or re.match(r"^(?:allowance|accumulated|balance|as of)\b", text, re.I):
            continue
        words = set(re.findall(r"[a-z]+", text.casefold()))
        receivable = bool(words & {"receivable", "receivables"}) and words <= {
            "accounts",
            "trade",
            "receivable",
            "receivables",
            "net",
        }
        if text.endswith(":") or receivable:
            headings.append((r, text))
    previous = [(r, text) for r, text in headings if r < row]
    start, topic = previous[-1] if previous else (table.header_rows, "")
    end = min((r for r, _ in headings if r > row), default=len(table.grid))
    return start, end, topic
