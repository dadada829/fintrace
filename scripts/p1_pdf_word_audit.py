"""用原页 word 坐标复核候选矩阵的切词；这是开发探针，不是人工真值。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ingest.models import BBox, Extractor, TableData
from app.ingest.normalize import normalize_text
from app.ingest.quality import compute_quality


def compact(text: str) -> str:
    return "".join(normalize_text(text).split()).casefold()


def audit(table: TableData, words_by_page: dict) -> list[dict]:
    issues = []
    for number, words in words_by_page.items():
        cells = []
        for row_idx, row in enumerate(table.grid):
            if table.row_pages and number not in table.row_pages[row_idx]:
                continue
            for col_idx, value in enumerate(row):
                bbox = table.cell_bboxes.get((row_idx, col_idx))
                if bbox is not None and value is not None:
                    cells.append((row_idx, col_idx, bbox, compact(value)))
        for x0, y0, x1, y1, text, *_ in words:
            word = compact(text)
            if len(word) < 2:
                continue
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
            containing = [
                cell
                for cell in cells
                if cell[2].x0 <= x <= cell[2].x1 and cell[2].y0 <= y <= cell[2].y1
            ]
            if not containing:
                continue
            neighboring = [
                cell
                for cell in cells
                if cell[2].x0 < x1 and cell[2].x1 > x0 and cell[2].y0 < y1 and cell[2].y1 > y0
            ]
            if any(word in cell[3] for cell in neighboring):
                continue
            issues.append(
                {
                    "page": number,
                    "word": text,
                    "bbox": [x0, y0, x1, y1],
                    "cells": [[row, col, table.grid[row][col]] for row, col, _, _ in neighboring],
                }
            )
    return issues


def main() -> int:
    manifest = json.loads(
        (ROOT / "backend/tests/fixtures/p1/pdf-review-candidates-v1.json").read_text(
            encoding="utf-8"
        )
    )
    rows = []
    for case in manifest["cases"]:
        table = TableData(
            grid=case["grid"],
            extractor=Extractor(case["extractor"]),
            row_pages=case["row_pages"],
            cell_bboxes={(row, col): BBox(*bbox) for row, col, bbox in case["cell_bboxes"]},
        )
        with pymupdf.open(ROOT / case["source_path"]) as doc:
            words = {number: doc[number - 1].get_text("words") for number in case["pages"]}
        issues = audit(table, words)
        quality = compute_quality(table)
        row = {
            "case": case["case_id"],
            "candidate_label": case["candidate_label"],
            "numeric_ratio": quality.numeric_ratio,
            "current_low_quality": quality.is_low_quality,
            "source_word_losses": len(issues),
            "examples": issues[:3],
            "human_reviewed": case["human_reviewed"],
        }
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    (ROOT / "backend/var/p1-review/word-audit.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
