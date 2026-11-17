"""原科目被 text 左边界截断：保留旧视图，补充由完整原词证明的视图。"""

from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.facts.extractor import extract_facts
from app.ingest import parse_pdf
from app.ingest.models import BBox, Extractor, TableData
from app.ingest.pdf_tables import _clipped_label_view

ORIGINAL = Path(__file__).parent / "fixtures/acquisition/000725-income-pages108-109.pdf"


def test_real_clipped_label_preserves_original_and_recovers_current_annual_revenue():
    parsed = parse_pdf(ORIGINAL.read_bytes())
    facts, _ = extract_facts(parsed.tables, parsed.blocks)
    revenue = [f for f in facts if f.metric_code == "total_revenue"]
    current = next(f for f in revenue if f.period_end == date(2024, 12, 31))
    assert (current.value, current.scale, current.currency, current.scope) == (
        Decimal("198380605661"),
        1,
        "CNY",
        "consolidated",
    )
    assert current.period_start == date(2024, 1, 1)
    prior = next(f for f in revenue if f.period_end == date(2023, 12, 31))
    assert prior.period_start is None  # 当年年度标题不授权猜比较期起点
    original = next(t for t in parsed.tables if any(r[0] == "收入" for r in t.grid))
    restored = next(
        t for t in parsed.tables if t.quality.extraction_parameters.get("label_boundary_proofs")
    )
    assert restored.ordinal != original.ordinal
    assert restored.grid[2][0] == "一、营业收入"
    assert [r[1:] for r in restored.grid] == [r[1:] for r in original.grid]
    assert restored.cell_bboxes[(2, 0)].x0 < original.cell_bboxes[(2, 0)].x0
    assert current.source_cell == (2, 2)
    assert not restored.quality.needs_review


@pytest.mark.parametrize("mutation", ["missing", "wrong_year", "conflicting", "interim"])
def test_annual_proof_must_match_one_explicit_statement_heading(mutation):
    import pymupdf

    from app.ingest.parser import _enrich_table
    from app.ingest.pdf_context import annotate_pdf_context
    from app.ingest.pdf_tables import extract_pages

    with pymupdf.open(ORIGINAL) as doc:
        page_dict = doc[0].get_text("dict")
    for block in page_dict["blocks"]:
        for line in block.get("lines", []):
            text = " ".join(s["text"] for s in line.get("spans", []))
            if "".join(text.split()) == "2024年度":
                line["spans"] = [line["spans"][0]]
                line["spans"][0]["text"] = {
                    "missing": "",
                    "wrong_year": "2025 年度",
                    "conflicting": "2024 年度",
                    "interim": "2024 年半年度",
                }[mutation]
                if mutation == "conflicting":
                    import copy

                    other = copy.deepcopy(line)
                    other["spans"][0]["text"] = "2025 年度"
                    block["lines"].append(other)
                    break
    table = next(
        t
        for t in extract_pages(ORIGINAL.read_bytes()).tables
        if t.page_no == 1 and t.quality.extraction_parameters.get("label_boundary_proofs")
    )
    annotate_pdf_context(table, page_dict)
    _enrich_table(table)
    facts, _ = extract_facts([table], [])
    assert all(f.period_start is None for f in facts if f.metric_code == "total_revenue")


@pytest.mark.parametrize("case", ["ambiguous_word", "outside_row", "numeric_change"])
def test_supplement_refuses_unproven_label_or_changed_numeric_columns(case):
    table = TableData(
        grid=[["收入", "100", "90"]],
        cell_bboxes={(0, i): BBox(20 + i * 40, 10, 60 + i * 40, 20) for i in range(3)},
        table_bbox=BBox(20, 10, 140, 20),
        page_no=1,
        extractor=Extractor.PDF_TEXT,
    )
    words = [(0, 10, 40, 20, "营业收入")]
    if case == "ambiguous_word":
        words.append((1, 10, 41, 20, "其他收入"))
    if case == "outside_row":
        words = [(0, 30, 40, 40, "营业收入")]
    raw = SimpleNamespace(
        extract=lambda: [["营业收入", "999", "90"]],
        rows=[SimpleNamespace(cells=[(0, 10, 60, 20), (60, 10, 100, 20), (100, 10, 140, 20)])],
        bbox=(0, 10, 140, 20),
    )
    page = SimpleNamespace(find_tables=lambda **_kwargs: SimpleNamespace(tables=[raw]))
    assert _clipped_label_view(page, table, words, 1) is None
    assert table.grid == [["收入", "100", "90"]]
