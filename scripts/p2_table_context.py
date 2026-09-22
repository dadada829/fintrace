#!/usr/bin/env python
"""P2-1 探针（定点）：某张表在阅读顺序上的邻居块 + 全文关键词定位。

用法：
    backend/.venv/Scripts/python.exe scripts/p2_table_context.py <样本名> <表序> [关键词 ...]
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples"

sys.path.insert(0, str(BACKEND))

from app.ingest.models import BlockKind  # noqa: E402
from app.ingest.parser import parse_html_filing  # noqa: E402


def main() -> None:
    stem = sys.argv[1]
    ordinal = int(sys.argv[2])
    keywords = sys.argv[3:]
    path = next(
        p for d in ("html", "html-new") for p in [SAMPLES / d / f"{stem}.htm"] if p.exists()
    )
    result = parse_html_filing(path.read_bytes(), filename=path.name)

    # TABLE 块的第 ordinal 张 ↔ tables 的 ordinal（同一阅读顺序）
    table_blocks = [i for i, b in enumerate(result.blocks) if b.block_type is BlockKind.TABLE]
    if ordinal < len(table_blocks):
        pos = table_blocks[ordinal]
        print(f"=== {stem} 表{ordinal} 前后的块（块下标 {pos}） ===")
        for i in range(max(0, pos - 8), min(len(result.blocks), pos + 4)):
            block = result.blocks[i]
            marker = " <<< 表" if block.block_type is BlockKind.TABLE else ""
            text = (block.text or "").strip()
            text = text if len(text) <= 200 else text[:200] + "…"
            print(f"  [{i:4d}] {block.block_type.value:6s} {text!r}{marker}")

    for keyword in keywords:
        print(f"\n=== 含 {keyword!r} 的块 ===")
        hits = 0
        for i, block in enumerate(result.blocks):
            if keyword.lower() in (block.text or "").lower():
                hits += 1
                if hits <= 6:
                    text = (block.text or "").strip()
                    text = text if len(text) <= 220 else text[:220] + "…"
                    print(f"  [{i:4d}] {block.block_type.value:6s} {text!r}")
        print(f"  （共 {hits} 处）")


if __name__ == "__main__":
    main()
