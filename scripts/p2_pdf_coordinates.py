"""保留原文坐标的 A 股错列探针。"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import pymupdf

from app.ingest.parser import parse_pdf
from app.ingest.pdf_context import column_edges, text_lines


def main() -> None:
    path = ROOT / "backend/var/samples/a-share/000001-annual.pdf"
    numbers = {125, 126, 127, 128}
    result = parse_pdf(path.read_bytes(), page_numbers=numbers)
    with pymupdf.open(path) as document:
        snapshot = []
        for table in result.tables:
            print(
                table.ordinal,
                table.pages,
                table.title,
                table.period_labels,
                column_edges(table),
            )
            for row in table.grid[:12]:
                print(row)
            for text, box in text_lines(document[table.pages[0] - 1].get_text("dict")):
                if "2023" in text or "2024" in text or "附注" in text:
                    print(text, box)
            snapshot.append(
                {
                    "grid": table.grid,
                    "title": table.title,
                    "pages": table.pages,
                    "header_rows": table.header_rows,
                    "statement_kind": table.statement_kind.value,
                    "period_labels": table.period_labels,
                    "label_column": table.label_column,
                    "cell_bboxes": {
                        f"{r},{c}": asdict(box) for (r, c), box in table.cell_bboxes.items()
                    },
                    "row_pages": table.row_pages,
                    "row_origins": table.row_origins,
                    "table_bbox": asdict(table.table_bbox),
                    "lines": [
                        {"text": text, "bbox": asdict(box)}
                        for text, box in text_lines(document[table.pages[0] - 1].get_text("dict"))
                    ],
                }
            )
        if "--snapshot" in sys.argv:
            target = ROOT / "backend/tests/fixtures/p2/pingan-bank-coordinates.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
