"""复核真实 HTML rowspan 与平安银行续表的来源契约；失败退出非零。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ingest.models import BlockKind
from app.ingest.parser import parse_html_filing, parse_pdf


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--generalization", action="store_true", help="复测未用于本轮修复的历史扩展样本"
    )
    args = parser.parse_args()
    failures = 0
    samples = ROOT / "backend/var/samples"
    names = (
        [
            "holdout/aapl-2022-09-24",
            "holdout/aapl-2023-09-30",
            "holdout/aapl-2024-09-28",
            "holdout/msft-2023-06-30",
            "holdout/msft-2024-06-30",
            "holdout/msft-2025-06-30",
            "holdout/jpm-2023-12-31",
            "holdout/jpm-2024-12-31",
        ]
        if args.generalization
        else [
            "html/aapl-10k",
            "html/baba-20f",
            "html/jpm-10k",
            "html/msft-10k",
            "html/tsla-10k",
            "html-new/amzn-10k",
            "html-new/gs-10k",
            "html-new/jd-20f",
            "html-new/ko-10k",
            "html-new/nvda-10k",
        ]
    )
    for path in (samples / f"{name}.htm" for name in names):
        data = path.read_bytes()
        result = parse_html_filing(data, filename=path.name)
        checks = []
        for table in result.tables:
            for (row, col), (height, _width) in table.spans.items():
                for target_row in range(row + 1, min(row + height, table.n_rows)):
                    if table.grid[target_row][col] != table.grid[row][col]:
                        checks.append(
                            {
                                "table": table.ordinal,
                                "anchor": [row, col],
                                "target_row": target_row,
                                "expected": table.grid[row][col],
                                "actual": table.grid[target_row][col],
                            }
                        )
        failures += len(checks)
        print(
            json.dumps(
                {
                    "sample": path.name,
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "tables": len(result.tables),
                    "rowspan_failures": len(checks),
                    "examples": checks[:3],
                },
                ensure_ascii=False,
            ),
            flush=True,
        )

    path = samples / "a-share/000001-annual.pdf"
    data = path.read_bytes()
    result = parse_pdf(data, filename=path.name, page_numbers={126, 127, 128})
    ordinals = {table.ordinal for table in result.tables}
    unresolved = [
        {"page": block.page_no, "ordinal": block.source_table_ordinal}
        for block in result.blocks
        if block.block_type is BlockKind.TABLE and block.source_table_ordinal not in ordinals
    ]
    row_mappings = [
        {"ordinal": table.ordinal, "rows": table.n_rows, "mapped": len(table.row_pages)}
        for table in result.tables
        if len(table.row_pages) != table.n_rows
    ]
    failures += len(unresolved) + len(row_mappings)
    print(
        json.dumps(
            {
                "sample": path.name,
                "sha256": hashlib.sha256(data).hexdigest(),
                "selected_pages": [126, 127, 128],
                "tables": len(result.tables),
                "unresolved_table_blocks": unresolved,
                "invalid_row_mappings": row_mappings,
                "merge_warnings": [w for w in result.warnings if "合并" in w],
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    print(f"source_contract_failures={failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
