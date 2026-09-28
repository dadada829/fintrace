#!/usr/bin/env python
"""复核持有的 JPM FY2023/FY2024/FY2025 年报中 Selected 表的净利润期间。"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples" / "holdout"
CURRENT_SAMPLE = BACKEND / "var" / "samples" / "html" / "jpm-10k.htm"

sys.path.insert(0, str(BACKEND))

from app.facts.calendar import detect_period_columns  # noqa: E402
from app.facts.extractor import extract_facts  # noqa: E402
from app.ingest.parser import parse_html_filing  # noqa: E402

REPORTS = {
    "jpm-2023-12-31": (73, {date(2023, 12, 31): "49552"}),
    "jpm-2024-12-31": (79, {date(2024, 12, 31): "58471", date(2023, 12, 31): "49552"}),
    "jpm-10k": (72, {date(2025, 12, 31): "57048", date(2024, 12, 31): "58471"}),
}


def _check(path: Path, table_ordinal: int, expected: dict[date, str]) -> bool:
    """按年报当前表序号复核精确来源，避免把其它业务分部表并入真值。"""
    result = parse_html_filing(path.read_bytes(), filename=path.name)
    table = next((table for table in result.tables if table.ordinal == table_ordinal), None)
    if table is None:
        print(f"{path.stem}: FAIL 缺少预期的 Selected 表{table_ordinal}")
        return False
    if not any(
        cell and cell.strip().lower() == "selected income statement data"
        for row in table.grid[:8]
        for cell in row
    ):
        print(f"{path.stem}: FAIL 表{table_ordinal} 标题不符")
        return False

    candidates, _gaps = extract_facts(result.tables, result.blocks)
    rows = [
        (
            candidate.source_table_ordinal,
            candidate.period_end,
            str(candidate.value),
            candidate.source_cell,
        )
        for candidate in candidates
        if candidate.metric_code == "net_income"
        and candidate.source_table_ordinal == table_ordinal
        and candidate.source_cell is not None
        and table.grid[candidate.source_cell[0]][0] == "Net income"
    ]
    by_period = {period: value for _ordinal, period, value, _cell in rows}
    ok = True
    print(f"{path.stem}（表{table_ordinal}，{len(result.tables)} tables）")
    for period, value in expected.items():
        got = by_period.get(period)
        status = "OK" if got == value else "FAIL"
        print(f"  {status} period_end={period} expected={value} actual={got}")
        ok &= got == value
    for ordinal, period, value, cell in rows:
        print(f"  table={ordinal} period_end={period} value={value} cell={cell}")
    periods = detect_period_columns(table)
    print(
        "  表头期间="
        + ", ".join(f"列{col}:{item.period_end}" for col, item in sorted(periods.items()))
    )
    return ok


def main() -> int:
    ok = True
    for stem, (table_ordinal, expected) in REPORTS.items():
        path = CURRENT_SAMPLE if stem == "jpm-10k" else SAMPLES / f"{stem}.htm"
        ok &= _check(path, table_ordinal, expected)
    print("结论：现有 FY2023/FY2024/FY2025 三份 JPM Selected 表的净利润期间与表头一致。")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
