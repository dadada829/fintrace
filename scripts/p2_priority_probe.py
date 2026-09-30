"""P2 优先事项真实 A 股探针；选择原页解析，保持原始页号和生产处理路径。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import pymupdf

from app.facts.calendar import detect_period_columns
from app.facts.extractor import extract_facts
from app.ingest.parser import parse_pdf
from app.ingest.pdf_context import text_lines


class StatementPagesNotFoundError(ValueError):
    """The selected-page probe found no statement heading in the PDF."""


_STATEMENT_PAGE_TITLE = re.compile(
    r"(?:(?:合并(?:及(?:母公司|公司))?|母公司|银行))?"
    r"(?:年初(?:到|至)(?:本)?报告期末)?"
    r"(?:资产负债表|利润表|损益表|现金流量表)"
)
_ENGLISH_STATEMENT_PAGE_TITLE = re.compile(
    r"(?:(?:consolidated|company|group)\s+)?"
    r"(?:balance sheet|income statement|statement of (?:comprehensive )?income|"
    r"statement of financial position|statement of changes in equity|"
    r"statement of cash flows?)",
    re.IGNORECASE,
)
_YEAR_PREFIX = re.compile(r"^(?:19|20)\d{2}\s*年(?:\s*\d{1,2}\s*月(?:\s*\d{1,2}\s*日?)?)?(?:度)?")
_NUMBERED_PREFIX = re.compile(r"^(?:[一二三四五六七八九十]+\s*[、.]?|\d+\s*[、.．])")


def _normalized_heading(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text).strip().replace("（续）", "").replace("(续)", "")
    normalized = _YEAR_PREFIX.sub("", normalized)
    return _NUMBERED_PREFIX.sub("", normalized)


def is_english_statement_heading(text: str) -> bool:
    return _ENGLISH_STATEMENT_PAGE_TITLE.fullmatch(_normalized_heading(text)) is not None


def is_statement_heading(text: str) -> bool:
    """Recognize terse statement headings, including dates and list numbering."""
    normalized = _normalized_heading(text)
    return _STATEMENT_PAGE_TITLE.fullmatch(re.sub(r"\s+", "", normalized)) is not None or (
        _ENGLISH_STATEMENT_PAGE_TITLE.fullmatch(normalized) is not None
    )


def _has_statement_title_at_top(lines: list[tuple[str, Any]], page_height: float) -> bool:
    """Reject repeated English titles in contents/summaries; preserve Chinese report shapes."""
    return any(
        is_statement_heading(text)
        and (not is_english_statement_heading(text) or bbox.y0 <= page_height * 0.2)
        for text, bbox in lines
    )


def selected_pages(path: Path) -> set[int]:
    numbers: set[int] = set()
    with pymupdf.open(path) as doc:
        for index, page in enumerate(doc):
            lines = text_lines(page.get_text("dict"))
            if _has_statement_title_at_top(lines, page.rect.height):
                numbers.update(range(index + 1, min(index + 4, len(doc)) + 1))
    return numbers


def parse_pages(path: Path, *, full: bool) -> set[int] | None:
    """Return the requested page selection and fail closed when title search is empty."""
    if full:
        return None
    numbers = selected_pages(path)
    if not numbers:
        raise StatementPagesNotFoundError(
            f"{path.name}: 没找到三大报表标题页；请修正标题识别或显式使用 --full"
        )
    return numbers


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true", help="全量解析；默认只选标题页及续页")
    parser.add_argument(
        "--samples-dir",
        type=Path,
        default=ROOT / "backend/var/samples/a-share",
        help="PDF 样本目录",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "backend/var/p2-a-share-priority.json",
    )
    args = parser.parse_args()
    reports = []
    selection_errors = 0
    for path in sorted(args.samples_dir.glob("*.pdf")):
        try:
            numbers = parse_pages(path, full=args.full)
        except StatementPagesNotFoundError as exc:
            print(f"ERROR: {exc}")
            reports.append(
                {
                    "sample": path.name,
                    "pages": [],
                    "facts": [],
                    "gaps": {},
                    "selection_error": str(exc),
                }
            )
            selection_errors += 1
            continue
        result = parse_pdf(path.read_bytes(), filename=path.name, page_numbers=numbers)
        candidates, gaps = extract_facts(result.tables, result.blocks)
        reports.append(
            {
                "sample": path.name,
                "pages": sorted(numbers) if numbers is not None else "full",
                "kinds": dict(Counter(table.statement_kind.value for table in result.tables)),
                "merges": result.warnings,
                "tables": [
                    {
                        "ordinal": t.ordinal,
                        "pages": t.pages,
                        "title": t.title,
                        "periods": t.period_labels,
                        "label_column": t.label_column,
                        "unit": t.unit,
                        "scale": t.scale,
                        "currency": t.currency,
                        "filing_period_end": (
                            t.filing_period_end.isoformat() if t.filing_period_end else None
                        ),
                        "detected_periods": {
                            str(column): {
                                "period_end": period.period_end.isoformat(),
                                "period_start": (
                                    period.period_start.isoformat() if period.period_start else None
                                ),
                                "precision": period.precision,
                            }
                            for column, period in detect_period_columns(t).items()
                        },
                        "head": t.grid[:3],
                    }
                    for t in result.tables
                ],
                "facts": [
                    {
                        "metric": c.metric_code,
                        "label": c.label,
                        "value": str(c.value),
                        "period": str(c.period_end),
                        "period_start": str(c.period_start) if c.period_start else None,
                        "period_type": c.period_type.value if c.period_type else None,
                        "currency": c.currency,
                        "precision": c.period_precision.value if c.period_precision else None,
                        "scope": str(c.scope),
                        "unit": c.unit,
                        "scale": c.scale,
                        "extractor": c.extractor.value,
                        "source_authority": c.source_authority,
                        "source_format": c.source_format,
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
    return int(not reports or selection_errors > 0)


if __name__ == "__main__":
    raise SystemExit(main())
