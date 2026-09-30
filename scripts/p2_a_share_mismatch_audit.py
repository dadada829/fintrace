#!/usr/bin/env python
"""回读新浪比对中的 A 股 mismatch 源行，便于判断期间/指标/重述差异。"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples" / "a-share"
PRIORITY_PATH = BACKEND / "var" / "p2-a-share-priority.json"
VALIDATION_PATH = BACKEND / "var" / "p2-a-share-validation.json"

sys.path.insert(0, str(BACKEND))

from app.ingest.normalize import parse_number
from app.ingest.parser import parse_pdf


def _source_value_matches(table, mismatch: dict) -> bool:
    row_idx, col_idx = mismatch["cell"]
    if row_idx >= len(table.grid) or col_idx >= len(table.grid[row_idx]):
        return False
    value = parse_number(table.grid[row_idx][col_idx])
    return value is not None and value * Decimal(str(mismatch["scale"])) == Decimal(
        str(mismatch["extracted_value"])
    )


def main(priority_path: Path = PRIORITY_PATH, validation_path: Path = VALIDATION_PATH) -> int:
    reports = json.loads(priority_path.read_text(encoding="utf-8"))
    comparisons = json.loads(validation_path.read_text(encoding="utf-8"))
    differences = [row for row in comparisons if row["agreement"] in {"mismatch", "rounding_diff"}]
    if not differences:
        print("没有 mismatch / rounding_diff 源行需要回读。")
        return 0

    by_table: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for difference in differences:
        by_table[(difference["sample"], difference["table"])].append(difference)

    for (sample, ordinal), rows in sorted(by_table.items()):
        report = next(item for item in reports if item["sample"] == sample)
        table_meta = next(item for item in report["tables"] if item["ordinal"] == ordinal)
        parsed = parse_pdf(
            (SAMPLES / sample).read_bytes(),
            filename=sample,
            page_numbers=set(table_meta["pages"]),
        )
        table_candidates = [
            item
            for item in parsed.tables
            if item.title == table_meta["title"] and set(item.pages) == set(table_meta["pages"])
        ]
        matching_rows = [
            item
            for item in table_candidates
            if any(_source_value_matches(item, row) for row in rows)
        ]
        if len(matching_rows) != 1:
            raise RuntimeError(
                f"{sample} table={ordinal}: 源值对应表数量为 {len(matching_rows)}，"
                f"title={table_meta['title']!r}, pages={table_meta['pages']}"
            )
        table = matching_rows[0]
        print(
            f"{sample} table={ordinal} pages={table.pages} title={table.title!r} "
            f"kind={table.statement_kind.value} label_column={table.label_column}"
        )
        for difference in rows:
            row_idx, col_idx = difference["cell"]
            print(
                f"  {difference['agreement']} {difference['metric']} "
                f"{difference['period']} {difference['scope']} "
                f"cell=({row_idx},{col_idx}) "
                f"extracted={difference['extracted_value']} "
                f"reference={difference['reference_value']}"
            )
            if row_idx >= len(table.grid) or col_idx >= len(table.grid[row_idx]):
                print("    ERROR: source coordinate is outside the parsed table")
            else:
                print(f"    source_row={table.grid[row_idx]}")
                print(f"    source_cell={table.grid[row_idx][col_idx]!r}")
                for context_idx in range(max(0, row_idx - 3), min(len(table.grid), row_idx + 4)):
                    print(f"    context[{context_idx}]={table.grid[context_idx]}")
    print(f"回读差异源行：{len(differences)} 条")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--priority", type=Path, default=PRIORITY_PATH)
    parser.add_argument("--validation", type=Path, default=VALIDATION_PATH)
    args = parser.parse_args()
    raise SystemExit(main(args.priority, args.validation))
