#!/usr/bin/env python
"""P2-1 探针（定点）：打印 resolve_scopes 对每张表的判定，与基线对比用。

backend/.venv/Scripts/python.exe scripts/p2_scope_probe.py [样本名 ...]
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples"

sys.path.insert(0, str(BACKEND))

from app.facts.extractor import resolve_scopes  # noqa: E402
from app.ingest.parser import parse_html_filing  # noqa: E402


def main() -> None:
    stems = sys.argv[1:] or None
    for d in ("html", "html-new"):
        for path in sorted((SAMPLES / d).glob("*.htm")):
            if stems and path.stem not in stems:
                continue
            result = parse_html_filing(path.read_bytes(), filename=path.name)
            scopes = resolve_scopes(result.tables, result.blocks)
            unresolved = [t.ordinal for t in result.tables if t.ordinal not in scopes]
            consolidated = [
                t.ordinal
                for t in result.tables
                if scopes.get(t.ordinal) and str(scopes[t.ordinal]) == "consolidated"
            ]
            parent = [t.ordinal for t in result.tables if str(scopes.get(t.ordinal)) == "parent"]
            print(
                f"{path.stem}: 共 {len(result.tables)} 张 | 合并 {len(consolidated)} | "
                f"母公司 {len(parent)}（{parent[:6]}）| 未解析 {len(unresolved)}"
            )
            # 只打前 25 个未解析的（太多说明泄漏）
            print(f"    未解析表序：{unresolved[:25]}")


if __name__ == "__main__":
    main()
