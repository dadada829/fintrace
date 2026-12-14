"""Annual statement evidence must survive layout variation without borrowing a year or scope."""

from dataclasses import replace
from decimal import Decimal
from unittest.mock import AsyncMock
from uuid import uuid4

import pymupdf
import pytest

from app.answer import question_runs
from app.errors import ValidationError
from app.facts.extractor import extract_table
from app.facts.models import Scope
from app.ingest.models import BBox, Extractor, ExtractQuality, StatementKind, TableData
from app.ingest.pdf_context import (
    _native_statement_header,
    bind_detached_income_header,
    pdf_unit_glossary,
)
from app.rag.hydration import (
    HydrationContext,
    HydrationSnapshot,
    LoadedDocument,
    LoadedTable,
    NumericCell,
    SourceLocator,
    _a_share_amount_proof,
)
from app.rag.original_pdf import ASharePresentation, OriginalPdfRegion
from tests.test_answer_a_share import _scope


@pytest.mark.parametrize("defect", [None, "missing_span", "extra_value", "third_year"])
def test_only_covered_header_fragments_share_an_annual_amount(defect):
    table = TableData(
        grid=[
            ["项目", "", "2025年度", "", "", "2024年度", ""],
            ["营业收入", "100", None, None, "90", None, None],
        ],
        spans={(1, 1): (1, 3), (1, 4): (1, 3)},
        title="合并利润表",
        statement_kind=StatementKind.INCOME_STATEMENT,
        extractor=Extractor.PDF_LINES,
        quality=ExtractQuality(numeric_ratio=0.3),
        header_rows=1,
        unit="元",
        scale=1,
        currency="CNY",
    )
    if defect == "missing_span":
        table.spans.clear()
    if defect == "extra_value":
        table.grid[1][2] = "120"
    if defect == "third_year":
        table.grid[0][6] = "2023年度"
    annual = {
        fact.metric_code: fact.source_cell
        for fact in extract_table(table, scope=Scope.CONSOLIDATED).candidates
        if fact.metric_code.startswith("annual_")
    }
    assert annual == (
        {}
        if defect
        else {"annual_current_total_revenue": (1, 1), "annual_comparative_total_revenue": (1, 4)}
    )


def _opening():
    return TableData(
        grid=[["一、营业总收入", "123.00", "98.00"], ["其中：营业收入", "123.00", "98.00"]],
        extractor=Extractor.PDF_LINES,
        page_no=8,
        table_bbox=BBox(0, 80, 600, 120),
        cell_bboxes={(0, i): BBox(i * 200, 80, i * 200 + 200, 100) for i in range(3)},
    )


def _columns(top):
    return [
        (text, BBox(80 + i * 200, top, 120 + i * 200, top + 12))
        for i, text in enumerate(("项目", "2025年度", "2024年度"))
    ]


def test_wide_ruled_columns_use_header_containment():
    table = _opening()
    edges = {1: 395, 2: 595}
    args = (table, table.table_bbox, _columns(50), edges, 80, 25)
    assert _native_statement_header(*args) == {1: "2025年度", 2: "2024年度"}
    table.cell_bboxes[0, 2] = BBox(510, 80, 600, 100)
    assert not _native_statement_header(*args)


@pytest.mark.parametrize("defect", [None, "parent", "boundary", "shift", "currency", "interim"])
def test_detached_header_requires_matching_opening_and_scope(defect):
    table = _opening()
    prior = [
        ("母公司利润表" if defect == "parent" else "合并利润表", BBox(5, 680, 90, 703)),
        ("单位：美元" if defect == "currency" else "单位：元", BBox(370, 704, 425, 720)),
        *_columns(730),
    ]
    if defect == "shift":
        prior[-1] = ("2024年度", BBox(355, 730, 395, 742))
    if defect == "interim":
        prior[-1] = ("2024年上半年", prior[-1][1])
    current = [("母公司利润表", BBox(10, 15, 90, 30))] if defect == "boundary" else []
    bind_detached_income_header([table], prior, 800, current, 800)
    if defect:
        assert not table.title and not table.period_labels
    else:
        assert (table.title, table.preceding_statement_page) == ("合并利润表", 7)
        assert table.period_labels == {1: "2025年度", 2: "2024年度"}
        assert table.scale == 1 and table.currency is None


@pytest.mark.parametrize("change", [None, "wrong_currency", "new_section", "no_heading"])
def test_glossary_continuation_requires_an_aligned_definition(change):
    with pymupdf.open() as doc:
        page = doc.new_page()
        if change != "no_heading":
            page.insert_text((40, 70), "释义", fontname="china-s")
        page.insert_text((40, 110), "释义项 指 释义内容", fontname="china-s")
        page.insert_text((170, 750), "指", fontname="china-s")
        page = doc.new_page()
        if change == "new_section":
            page.insert_text((40, 60), "第二节", fontname="china-s")
        name = "美元" if change == "wrong_currency" else "人民币"
        for x, text in [(40, "元（万元）"), (170, "指"), (235, f"{name}元（{name}万元）")]:
            page.insert_text((x, 105), text, fontname="china-s")
        found = pdf_unit_glossary(page)
        assert [entry[2] for entry in found] == (
            [] if change in {"new_section", "no_heading"} else [change is None]
        )


@pytest.mark.parametrize("declaration", ["单位：元", "单位：千元", "单位：美元"])
def test_glossary_currency_needs_matching_local_unit_and_retains_witness(declaration):
    key = uuid4()
    doc = LoadedDocument(key, "a" * 64, 1)
    table = LoadedTable(uuid4(), key, 1, "合并利润表", "元", 1, "CNY", 7, None)
    cell = NumericCell(uuid4(), 1, 1, Decimal(1), "1", (), SourceLocator(7, [0, 80, 120, 95]))
    glossary = OriginalPdfRegion(2, (10, 45, 400, 60), "元、万元 指 人民币元、万元", "currency")
    original = (
        OriginalPdfRegion(7, (10, 10, 100, 24), "合并利润表", "line"),
        OriginalPdfRegion(7, (10, 30, 100, 46), declaration, "line"),
    )
    snapshot = HydrationSnapshot(
        {},
        (),
        (),
        {},
        {},
        {},
        original_pages={(key, 7): original},
        original_a_share_presentation={key: ASharePresentation(None, None, None, None, glossary)},
    )
    proof = _a_share_amount_proof(
        snapshot, doc, HydrationContext(frozenset({key}), "v1"), table, (), (cell,)
    )
    if declaration == "单位：元":
        assert proof[:2] == ("元", 1)
        assert proof[2][-1].quote == glossary.quote
        assert proof[2][-1].locators[0].page_no == 2
    else:
        assert proof is None


@pytest.mark.parametrize("calendar", [None, False])
async def test_trend_without_facts_still_requires_original_report_admission(monkeypatch, calendar):
    profile, template = _scope(hybrid=False)
    docs = tuple(
        replace(
            template,
            source=template.source.model_copy(update={"doc_id": uuid4()}),
            annual_periods=(),
            calendar_year_end=calendar,
        )
        for _ in range(2)
    )
    reports = tuple(
        profile.reports[0].model_copy(update={"doc_id": doc.source.doc_id, "fiscal_year": year})
        for year, doc in zip((2023, 2024), docs, strict=True)
    )
    profile = profile.model_copy(update={"reports": reports, "annual_trend_enabled": True})
    sources = frozenset(d.source for d in docs)
    monkeypatch.setattr(question_runs, "current_sources", AsyncMock(return_value=sources))
    monkeypatch.setattr(question_runs, "load_selected", AsyncMock(return_value=docs))
    admission = AsyncMock(side_effect=ValidationError("拒绝未经审核的原件"))
    monkeypatch.setattr(question_runs, "admit_reports", admission)
    db = AsyncMock()
    db.get.return_value = None
    db.__aenter__.return_value = db
    service = question_runs.AnnualQuestionRuns(
        lambda: db, profile, AsyncMock(return_value={s.doc_id for s in sources})
    )
    with pytest.raises(ValidationError):
        await service.submit(
            "owner",
            question_runs.SubmitAnnualQuestion(
                request_id=uuid4(),
                question="2023年至2024年某制造合并总资产的逐年金额和趋势是什么？",
            ),
        )
    if calendar is None:
        admission.assert_awaited_once_with(db, profile, docs)
    else:
        admission.assert_not_awaited()
