#!/usr/bin/env python
"""P2-1 探针（定点）：哪些块命中 VIE 引导句正则（诊断 scope 泄漏用）。

用法：
    backend/.venv/Scripts/python.exe scripts/p2_vie_intro_probe.py [样本名 ...]
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples"

sys.path.insert(0, str(BACKEND))

from app.facts.extractor import _VIE_INTRO_RE  # noqa: E402
from app.ingest.models import BlockKind  # noqa: E402
from app.ingest.parser import parse_html_filing  # noqa: E402


def main() -> None:
    stems = sys.argv[1:] or None
    for d in ("html", "html-new"):
        for path in sorted((SAMPLES / d).glob("*.htm")):
            if stems and path.stem not in stems:
                continue
            result = parse_html_filing(path.read_bytes(), filename=path.name)
            table_blocks = [
                i for i, b in enumerate(result.blocks) if b.block_type is BlockKind.TABLE
            ]
            hits = []
            for i, block in enumerate(result.blocks):
                if block.block_type in (BlockKind.TITLE, BlockKind.PARA) and _VIE_INTRO_RE.search(
                    block.text or ""
                ):
                    next_tables = [n for n, pos in enumerate(table_blocks) if pos > i][:3]
                    hits.append((i, (block.text or "")[:150], str(next_tables)))
            print(f"{path.stem}: {len(hits)} 处命中")
            for i, text, tables in hits:
                print(f"  [{i:5d}] 后续表 {tables:10s} {text!r}")


if __name__ == "__main__":
    main()
