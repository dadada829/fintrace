"""P2 优先事项真实 A 股探针；选择原页解析，保持原始页号和生产处理路径。"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import pymupdf  # noqa: E402

from app.facts.extractor import extract_facts  # noqa: E402
from app.ingest.parser import parse_pdf  # noqa: E402
from app.ingest.pdf_context import STATEMENT_TITLE, text_lines  # noqa: E402


def selected_pages(path: Path) -> set[int]:
    numbers: set[int] = set()
    with pymupdf.open(path) as doc:
        for index, page in enumerate(doc):
            lines = text_lines(page.get_text("dict"))
            if any(
                STATEMENT_TITLE.fullmatch(text.replace(" ", "").removesuffix("(续)"))
                for text, _ in lines
            ):
                numbers.update(range(index + 1, min(index + 4, len(doc)) + 1))
    return numbers


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true", help="全量解析；默认只选标题页及续页")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "backend/var/p2-a-share-priority.json",
    )
    args = parser.parse_args()
    reports = []
    for path in sorted((ROOT / "backend/var/samples/a-share").glob("*.pdf")):
        numbers = None if args.full else selected_pages(path)
        result = parse_pdf(path.read_bytes(), filename=path.name, page_numbers=numbers)
        candidates, gaps = extract_facts(result.tables, result.blocks)
        reports.append(
            {
                "sample": path.name,
                "pages": sorted(numbers) if numbers else "full",
                "kinds": dict(Counter(table.statement_kind.value for table in result.tables)),
                "merges": result.warnings,
                "tables": [
                    {
                        "ordinal": t.ordinal,
                        "pages": t.pages,
                        "title": t.title,
                        "periods": t.period_labels,
                        "label_column": t.label_column,
                        "head": t.grid[:3],
                    }
                    for t in result.tables
                ],
                "facts": [
                    {
                        "metric": c.metric_code,
                        "value": str(c.value),
                        "period": str(c.period_end),
                        "period_start": str(c.period_start) if c.period_start else None,
                        "currency": c.currency,
                        "precision": c.period_precision.value if c.period_precision else None,
                        "scope": str(c.scope),
                        "unit": c.unit,
                        "scale": c.scale,
                        "table": c.source_table_ordinal,
                        "cell": c.source_cell,
                    }
                    for c in candidates
                ],
                "gaps": dict(Counter(gap.reason for gap in gaps)),
            }
        )
        print(f"{path.name}: candidates={len(candidates)} gaps={len(gaps)}")
    record = json.dumps(reports, ensure_ascii=False, indent=2) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(record, encoding="utf-8")
    print(f"完整明细 JSON：{args.output}")
    return 0 if reports else 1


if __name__ == "__main__":
    raise SystemExit(main())
