"""保留完整 PDF 中固定源格失败的诊断，不据 holdout 改动规则。"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.extractor import extract_facts
from app.ingest.header import header_path_levels
from app.ingest.parser import parse_pdf


def main() -> None:
    path = ROOT / "backend/var/samples/a-share/000001-annual.pdf"
    data = path.read_bytes()
    parsed = parse_pdf(data, filename=path.name)
    candidates, gaps = extract_facts(parsed.tables, parsed.blocks)
    for table in parsed.tables:
        if table.ordinal != 264:
            continue
        print(
            json.dumps(
                {
                    "source_sha256": hashlib.sha256(data).hexdigest(),
                    "ordinal": table.ordinal,
                    "pages": table.pages,
                    "kind": table.statement_kind.value,
                    "header_rows": table.header_rows,
                    "header_path": header_path_levels(table),
                    "quality": table.quality.as_dict(),
                    "grid_head": table.grid[:12],
                    "rows_around_failure": table.grid[33:41],
                    "candidates": [
                        repr(c) for c in candidates if c.source_table_ordinal == table.ordinal
                    ],
                    "gaps": [repr(g) for g in gaps if g.table_ordinal == table.ordinal],
                },
                ensure_ascii=False,
            ),
            flush=True,
        )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
