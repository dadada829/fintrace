#!/usr/bin/env python
"""P2-1 探针（定点）：打印指定样本指定表序号的网格，人工核对冲突行的真实上下文。

用法：
    backend/.venv/Scripts/python.exe scripts/p2_table_dump.py <样本名> <表1> [表2 ...]
例：
    backend/.venv/Scripts/python.exe scripts/p2_table_dump.py baba-20f 33 25
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples"

sys.path.insert(0, str(BACKEND))

from app.ingest.parser import parse_html_filing  # noqa: E402


def main() -> None:
    stem = sys.argv[1]
    ordinals = [int(a) for a in sys.argv[2:]]
    path = next(
        p for d in ("html", "html-new") for p in [SAMPLES / d / f"{stem}.htm"] if p.exists()
    )
    result = parse_html_filing(path.read_bytes(), filename=path.name)
    by_ordinal = {t.ordinal: t for t in result.tables}
    for ordinal in ordinals:
        table = by_ordinal.get(ordinal)
        if table is None:
            print(f"表 {ordinal} 不存在（共 {len(result.tables)} 张）")
            continue
        print(
            f"\n=== {stem} 表{ordinal} kind={table.statement_kind.value} "
            f"unit={table.unit}/{table.scale} title={table.title!r} "
            f"rows={len(table.grid)} cols={max(len(r) for r in table.grid)} ==="
        )
        for row_idx, row in enumerate(table.grid):
            cells = [f"{c!r}" if c not in (None, "") else "·" for c in row[: min(len(row), 8)]]
            print(f"  r{row_idx:3d}: " + " | ".join(cells))


if __name__ == "__main__":
    main()
