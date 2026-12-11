"""茅台原页、平安银行失败交付的真实回放，以及原件/范围拒绝回归。"""

from __future__ import annotations

import json
import sys
import uuid
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest

from app.rag import original_pdf
from app.rag.evaluation import SourceType, _retrieval_items
from app.rag.hydration import (
    HydrationContext,
    HydrationFailure,
    HydrationSnapshot,
    LoadedBlock,
    LoadedCell,
    LoadedChunk,
    LoadedDocument,
    LoadedTable,
    NumericCell,
    RankingHydration,
    SourceFragment,
    SourceLocator,
    _a_share_calendar_cells,
    _a_share_cash_label,
    _a_share_native_annual_cells,
    _a_share_note_amount,
    _cash_continuation_witnesses,
    _native_numeric_bbox,
    attach_original_pdf_context,
    hydrate_table_chunk,
)
from app.rag.original_pdf import (
    OriginalPdfPageCache,
    OriginalPdfRegion,
    read_pdf_a_share_presentation,
    read_pdf_regions,
    read_pdf_usd_presentation,
)
from app.rag.query_analysis import ExplicitConstraints, analyze, disclosure_query
from app.rag.rerank_stage import RankedItem

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.p3_evidence_match import SourceCatalog
from scripts.p3_gold_contract import Case, content_sha256
from scripts.p3_public_preaccept import ActualAdapter

FIXTURE = Path(__file__).parent / "fixtures/p3/original-source-context-v1"
DOC = uuid.UUID("a99f3bcb-23a1-4b82-a6b0-b8c0cdba3f6a")


def original():
    data = json.loads((FIXTURE / "maotai-region.json").read_bytes())
    raw = (FIXTURE / "maotai-page7.pdf").read_bytes()
    assert content_sha256(raw) == data["fixture_pdf_sha256"]
    return data, raw


def test_overlapping_pdf_windows_reuse_only_verified_pages(monkeypatch):
    with pymupdf.open() as pdf:
        for number in (1, 2, 3):
            pdf.new_page().insert_text((50, 50), f"Page {number}: 1,234.56")
        raw = pdf.tobytes()
    digest = content_sha256(raw)
    wanted = frozenset({2, 3})
    expected = read_pdf_regions(raw, source_sha256=digest, pages=wanted)
    reads = []

    def read_pages(data, *, source_sha256, pages):
        reads.append(pages)
        return read_pdf_regions(data, source_sha256=source_sha256, pages=pages)

    monkeypatch.setattr(original_pdf, "read_pdf_regions", read_pages)
    cache = OriginalPdfPageCache()
    cache.read(raw, source_sha256=digest, pages=frozenset({1, 2}))
    assert cache.read(raw, source_sha256=digest, pages=wanted) == expected
    assert reads == [frozenset({1, 2}), frozenset({3})]

    with pytest.raises(ValueError, match="original_source_hash_mismatch"):
        cache.read(raw + b"\n", source_sha256=digest, pages=wanted)
    with pytest.raises(ValueError, match="original_source_page_out_of_range"):
        cache.read(raw, source_sha256=digest, pages=frozenset({2, 4}))


def test_native_amount_ignores_only_a_coincident_line_with_trailing_space():
    value = "1,234.56"
    word = OriginalPdfRegion(1, (10, 20, 40, 30), value, "word")
    line = OriginalPdfRegion(1, (10, 20, 42.6, 30), value, "line")
    cell = NumericCell(
        uuid.uuid4(),
        1,
        2,
        Decimal("1234.56"),
        value,
        (),
        SourceLocator(page_no=1, bbox=[8, 18, 80, 32]),
    )
    assert _native_numeric_bbox(cell, (word, line)) == word.bbox
    taller = replace(word, bbox=(10, 20, 40, 33))
    trailing_space = replace(line, bbox=(10, 20, 43.1, 33))
    assert _native_numeric_bbox(cell, (taller, trailing_space)) == taller.bbox
    wide_padding = replace(trailing_space, bbox=(10, 20, 50, 33))
    assert _native_numeric_bbox(cell, (taller, wide_padding)) is None
    assert (
        _native_numeric_bbox(cell, (taller, replace(wide_padding, trailing_space=True)))
        == taller.bbox
    )
    both_sides = replace(line, bbox=(5, 20, 51, 30), trailing_space=True, leading_space=True)
    assert _native_numeric_bbox(cell, (word, both_sides)) == word.bbox
    assert _native_numeric_bbox(cell, (word, replace(both_sides, leading_space=False))) is None
    separate = OriginalPdfRegion(1, (45, 20, 75, 30), value, "word")
    assert _native_numeric_bbox(cell, (word, line, separate)) is None
    assert _native_numeric_bbox(cell, (word, replace(separate, kind="line"))) is None
    padded_line = replace(line, bbox=(10, 18.75, 45, 30), trailing_space=True)
    assert _native_numeric_bbox(cell, (word, padded_line), allow_contained=True) == word.bbox
    unrelated_line = replace(padded_line, bbox=(10, 18, 45, 32))
    assert _native_numeric_bbox(cell, (word, unrelated_line), allow_contained=True) is None


def test_annual_fact_original_cell_allows_one_off_center_amount():
    amount = OriginalPdfRegion(1, (51, 27, 71, 35), "100", "word")
    cell = NumericCell(
        cell_id=uuid.uuid4(),
        row_idx=4,
        col_idx=2,
        value=Decimal("100"),
        raw_text="100",
        header_path=("2024年度",),
        locator=SourceLocator(page_no=1, bbox=[45, 15, 90, 36]),
    )
    assert _native_numeric_bbox(cell, (amount,)) is None
    assert _native_numeric_bbox(cell, (amount,), allow_contained=True) == amount.bbox
    duplicate = replace(amount, bbox=(51, 17, 71, 25))
    assert _native_numeric_bbox(cell, (amount, duplicate), allow_contained=True) is None


def test_cash_flow_label_only_omits_a_separately_printed_note_on_the_same_row():
    label = "经营活动产生的现金流量净额"
    text = f"{label} 五、61(1)"
    locator = SourceLocator(page_no=1, bbox=[100, 30, 340, 42])
    native = (
        OriginalPdfRegion(1, (100, 27, 242, 40), label, "line"),
        OriginalPdfRegion(1, (274, 27, 327, 40), "五、61(1)", "line"),
    )
    assert _a_share_cash_label(text, locator, native) == label
    assert _a_share_cash_label(text, locator, native[:1]) == text
    other_row = replace(native[1], bbox=(274, 45, 327, 58))
    assert _a_share_cash_label(text, locator, (native[0], other_row)) == text


def test_a_share_note_amount_requires_separate_native_tokens_on_the_same_row():
    bbox = [200, 300, 430, 312]
    cell = LoadedCell(
        uuid.uuid4(),
        uuid.uuid4(),
        18,
        1,
        "五、25 36,713",
        "五、25 36,713",
        None,
        (),
        bbox,
        1,
        False,
    )
    locator = SourceLocator(page_no=1, bbox=bbox)
    note = OriginalPdfRegion(1, (280, 297, 315, 310), "五、25", "line", 3)
    amount = OriginalPdfRegion(1, (350, 300, 409, 313), "36,713", "line", 3)
    recovered = _a_share_note_amount(cell, locator, (note, amount))
    assert recovered is not None
    assert recovered.value == Decimal("36713")
    assert recovered.raw_text == "36,713"
    assert recovered.locator == locator

    assert _a_share_note_amount(cell, locator, (replace(note, text_block=4), amount)) is None
    assert (
        _a_share_note_amount(
            cell, locator, (note, amount, replace(amount, bbox=(320, 300, 348, 313)))
        )
        is None
    )
    assert (
        _a_share_note_amount(
            replace(cell, raw_text="25 36,713"), locator, (replace(note, quote="25"), amount)
        )
        is None
    )


def test_cn_calendar_caption_is_bound_only_to_the_native_year_column():
    def fragment(quote, bbox):
        return SourceFragment(
            DOC,
            "0" * 64,
            1,
            "test",
            "test",
            "test",
            quote,
            quote,
            "0" * 64,
            (SourceLocator(page_no=1, bbox=bbox),),
        )

    title = fragment("合并现金流量表", [20, 5, 80, 15])
    caption = fragment("2024 年1—12 月", [20, 18, 80, 25])
    current = fragment("2024年度", [25, 30, 40, 40])
    prior = fragment("2023年度", [65, 30, 80, 40])
    first = NumericCell(
        uuid.uuid4(),
        1,
        2,
        Decimal("10"),
        "10",
        ("2024年度",),
        SourceLocator(page_no=1, bbox=[20, 60, 50, 75]),
    )
    second = replace(
        first,
        cell_id=uuid.uuid4(),
        col_idx=3,
        header_path=("2023年度",),
        locator=SourceLocator(page_no=1, bbox=[60, 60, 90, 75]),
    )
    cells, proof = _a_share_calendar_cells((first, second), (caption, current, prior), title)
    assert cells[0].header_path == ("2024年1月1日至2024年12月31日",)
    assert cells[1] == second
    assert proof == (caption, current)
    assert _a_share_calendar_cells((first, second), (caption, prior), title) == (
        (first, second),
        (),
    )
    quarter = replace(caption, quote="2024 年1—9 月")
    assert _a_share_calendar_cells((first, second), (quarter, current, prior), title) == (
        (first, second),
        (),
    )

    bare_caption = replace(caption, quote="2024 年度")
    bare_current = replace(current, quote="2024 年")
    bare_prior = replace(prior, quote="2023 年")
    rows = (replace(first, header_path=()), replace(second, header_path=()))
    restored, witnesses = _a_share_native_annual_cells(
        rows, (bare_caption, bare_current, bare_prior), title
    )
    assert restored[0].header_path == ("2024年1月1日至2024年12月31日",)
    assert restored[1] == rows[1]
    assert witnesses == (bare_caption, bare_current, bare_prior)
    printed = (bare_caption, bare_current, bare_prior)
    annual, witnesses = _a_share_native_annual_cells((first, second), printed, title)
    assert annual[0].header_path == ("2024年1月1日至2024年12月31日",)
    assert witnesses == printed
    wrong_year = replace(first, header_path=("2023年度",))
    assert _a_share_native_annual_cells((wrong_year, second), printed, title) == (
        (wrong_year, second),
        (),
    )
    mismatched = replace(bare_prior, quote="2022 年")
    assert _a_share_native_annual_cells(rows, (bare_caption, bare_current, mismatched), title) == (
        rows,
        (),
    )
    unaligned = replace(bare_prior, locators=(SourceLocator(page_no=1, bbox=[65, 45, 80, 50]),))
    assert _a_share_native_annual_cells(rows, (bare_caption, bare_current, unaligned), title) == (
        rows,
        (),
    )
    balance_title = replace(title, quote="合并资产负债表 (续)")
    date_caption = replace(caption, quote="2024 年12 月31 日")
    restored, witnesses = _a_share_native_annual_cells(
        rows, (date_caption, bare_current, bare_prior), balance_title
    )
    assert restored[0].header_path == ("2024年12月31日",)
    assert restored[1] == rows[1]
    assert witnesses == (date_caption, bare_current, bare_prior)
    restored, witnesses = _a_share_native_annual_cells(
        rows, (bare_current, bare_prior), title, "2024"
    )
    assert restored[0].header_path == ("2024年1月1日至2024年12月31日",)
    assert witnesses == (bare_current, bare_prior)
    recovered, witnesses = _a_share_native_annual_cells(
        rows[:1], (bare_current, bare_prior), title, "2024", column_cells=rows
    )
    assert recovered[0].header_path == ("2024年1月1日至2024年12月31日",)
    assert witnesses == (bare_current, bare_prior)
    assert _a_share_native_annual_cells(
        rows[1:], (bare_current, bare_prior), title, "2024", column_cells=rows
    ) == (rows[1:], ())
    assert _a_share_native_annual_cells(
        rows, (quarter, bare_current, bare_prior), title, "2024"
    ) == (rows, ())


@pytest.mark.parametrize("conflicting_unit", [False, True])
@pytest.mark.parametrize(
    "declaration",
    [
        "报告期 指 2024 年01 月01 日至2024 年12 月31 日",
        "报告期、本报告期 指 2024 年1 月1 日-2024 年12 月31 日",
        "报告期、本期 指 2024 年1 月1 日至12 月31 日",
    ],
)
def test_a_share_report_presentation_keeps_native_scale_and_calendar(conflicting_unit, declaration):
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((36, 60), declaration, fontname="china-s")
        page.insert_text(
            (36, 90),
            "本集团会计年度采用公历年度，即每年自1 月1 日起至12 月31 日止。",
            fontname="china-s",
        )
        sentence = "本财务报表的列报货币为人民币，除有特别说明外，均以人民币千元为单位表示。"
        page.insert_text((36, 120), sentence, fontname="china-s")
        if conflicting_unit:
            page.insert_text((36, 150), sentence.replace("千元", "万元"), fontname="china-s")
        raw = pdf.tobytes()

    proof = read_pdf_a_share_presentation(raw, source_sha256=content_sha256(raw))
    assert proof is not None and proof.currency and proof.calendar and proof.report_period
    assert proof.report_period[0] == "2024"
    if conflicting_unit:
        assert proof.scale is None
    else:
        assert proof.scale is not None and proof.scale[0] == 1000
        assert proof.scale[1].quote == sentence


def test_untitled_cash_flow_requires_preceding_consolidated_title_and_aligned_years():
    def line(page, quote, x, y):
        return OriginalPdfRegion(page, (x, y, x + 37, y + 10), quote, "line")

    previous = (
        line(1, "4、合并现金流量表", 10, 70),
        line(1, "2024 年", 300, 100),
        line(1, "2023 年", 400, 100),
        line(1, "投资活动使用的现金流量净额", 10, 500),
        line(1, "后附财务报表附注为本财务报表的组成部分", 10, 550),
    )
    current = (
        line(2, "2024 年", 305, 80),
        line(2, "2023 年", 405, 80),
        line(2, "三、筹资活动产生的现金流量：", 10, 100),
    )
    assert _cash_continuation_witnesses(previous, current, "2024", 250) == previous + current
    assert not _cash_continuation_witnesses(
        (replace(previous[0], quote="公司现金流量表"), *previous[1:]), current, "2024", 250
    )
    assert not _cash_continuation_witnesses(
        previous, (*current, line(2, "母公司现金流量表", 10, 160)), "2024", 250
    )
    assert not _cash_continuation_witnesses(
        previous, (current[0], line(2, "2023 年", 445, 80), current[2]), "2024", 250
    )


def test_original_native_text_preserves_actual_page_and_coordinates():
    data, raw = original()
    regions = read_pdf_regions(raw, source_sha256=data["fixture_pdf_sha256"], pages=frozenset({1}))
    page = next(r for r in regions if r.kind == "page")
    assert page.page_no == 1  # 仅原第七页的派生 PDF，未把页码伪装成整份报告。
    assert data["unit"]["quote"] in page.quote
    assert all(r.bbox[2] > r.bbox[0] and r.bbox[3] > r.bbox[1] for r in regions)
    assert any("公司主要业务是茅台酒及系列酒的生产与销售。" in r.quote for r in regions)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Our reporting currency, the U.S. Dollar.", True),
        ("We received money in U.S. Dollars.", False),
        ("Our reporting currency is USD. Our reporting currency is Canadian dollars.", False),
        (
            "Foreign Currency Translation - Assets and liabilities of our foreign subsidiaries "
            "are translated to U.S. dollars at exchange rates prevailing at the balance sheet "
            "date, while income and expenses are translated at average rates for each month.",
            True,
        ),
        ("Our reporting currency is USD. All amounts in this report are expressed in HKD.", False),
    ],
)
def test_pdf_currency_requires_native_presentation_evidence(text, expected):
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        assert page.insert_textbox((50, 60, 545, 180), text) >= 0
        data = pdf.tobytes()
    region = read_pdf_usd_presentation(data, source_sha256=content_sha256(data))
    assert (region is not None) is expected
    if region is not None:
        assert region.page_no == 1 and " ".join(region.quote.split()) == text


@pytest.mark.parametrize("fault", ["hash", "invalid_digest", "wrong_page", "zero_page"])
def test_wrong_original_hash_or_page_is_refused(fault):
    data, raw = original()
    digest = data["fixture_pdf_sha256"]
    pages = frozenset({1})
    if fault == "hash":
        raw += b"changed"
    elif fault == "invalid_digest":
        digest = "not-a-digest"
    else:
        pages = frozenset({2 if fault == "wrong_page" else 0})
    with pytest.raises(ValueError, match="original_source_"):
        read_pdf_regions(raw, source_sha256=digest, pages=pages)


def context_snapshot():
    data, _ = original()
    block = LoadedBlock(
        DOC, 1, "para", data["unit"]["quote"], 1, data["unit"]["locator"]["bbox"], None
    )
    return HydrationSnapshot(
        {}, (block,), (), {}, {DOC: LoadedDocument(DOC, data["fixture_pdf_sha256"], 1)}, {}
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("physical_page", "row_top", "expected_failure"),
    [
        (2, 100, None),
        (2, 320, HydrationFailure.STATEMENT_BOUNDARY),
        (3, 100, HydrationFailure.STATEMENT_BOUNDARY),
    ],
)
async def test_statement_rows_follow_native_heading_boundaries(
    physical_page, row_top, expected_failure
):
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((150, 80), "合并资产负债表", fontname="china-s")
        pdf.new_page().insert_text((150, 300), "母公司资产负债表", fontname="china-s")
        pdf.new_page().insert_text((150, 80), "母公司资产负债表附注", fontname="china-s")
        raw = pdf.tobytes()

    digest = content_sha256(raw)
    chunk_id, table_id = uuid.uuid4(), uuid.uuid4()
    row_id = 1
    chunk = LoadedChunk(chunk_id, DOC, table_id, "row", "资产总计", row_id, None, None)
    cells = tuple(
        LoadedCell(
            uuid.uuid4(),
            table_id,
            row_id,
            col,
            text,
            text,
            value,
            (),
            [x, row_top, x + 80, row_top + 10],
            physical_page,
            False,
        )
        for col, x, text, value in ((0, 70, "资产总计", None), (1, 330, "100", Decimal(100)))
    )
    snapshot = HydrationSnapshot(
        {chunk_id: chunk},
        (),
        cells,
        {table_id: LoadedTable(table_id, DOC, 1, "合并资产负债表", "元", 1, "CNY", 1, None)},
        {DOC: LoadedDocument(DOC, digest, 1)},
        {},
    )

    async def load_original(doc_id, file_hash):
        assert (doc_id, file_hash) == (DOC, digest)
        return raw

    context = HydrationContext(frozenset({DOC}), "test-parser")
    snapshot = await attach_original_pdf_context(snapshot, load_original, context.allowed_doc_ids)
    result = hydrate_table_chunk(chunk, RankedItem(chunk_id, chunk.text, 1, 1), snapshot, context)
    assert result.failure is expected_failure
    assert (result.item is None) is (expected_failure is not None)


@pytest.mark.parametrize(
    ("unit", "report_note", "original_value", "expected_scale", "continuation"),
    [
        ("单位：人民币万元", "", "123.45", 10000, None),
        ("单位：元", "本合并财务报表以人民币列报。", "123.45", 1, None),
        ("单位：元", "公司收到了人民币款项。", "123.45", None, None),
        ("单位：元", "", "123.45", None, None),
        ("单位：美元", "本合并财务报表以人民币列报。", "123.45", None, None),
        ("单位：元 币种：日元", "本合并财务报表以人民币列报。", "123.45", None, None),
        ("单位：人民币亿元 币种：美元", "", "123.45", None, None),
        ("单位：人民币万元", "", "125.45", None, None),
        ("单位：人民币万元", "", "123.45", 10000, "接上页"),
        ("单位：人民币万元", "", "123.45", None, "币种：美元"),
        ("单位：人民币万元", "", "123.45", None, "母公司资产负债表"),
    ],
)
async def test_a_share_table_requires_native_currency_scale_and_value(
    unit,
    report_note,
    original_value,
    expected_scale,
    continuation,
):
    row_page = 3 if continuation else 1
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((150, 80), "合并资产负债表", fontname="china-s")
        page.insert_text((150, 110), unit, fontname="china-s")
        page.insert_text((330, 140), "2025年12月31日", fontname="china-s")
        if continuation:
            pdf.new_page().insert_text((70, 90), continuation, fontname="china-s")
            page = pdf.new_page()
        page.insert_text((70, 170), "资产总计", fontname="china-s")
        page.insert_text((330, 170), original_value)
        if report_note:
            pdf.new_page().insert_text((70, 90), report_note, fontname="china-s")
        raw = pdf.tobytes()

    digest = content_sha256(raw)
    regions = read_pdf_regions(raw, source_sha256=digest, pages=frozenset({1, row_page}))
    bounds = {r.quote: list(r.bbox) for r in regions if r.kind == "line"}
    chunk_id, table_id = uuid.uuid4(), uuid.uuid4()
    cells = tuple(
        LoadedCell(
            uuid.uuid4(),
            table_id,
            row,
            col,
            text,
            text,
            amount,
            ("2025年12月31日",) if amount is not None else (),
            bounds[original],
            1 if row == 0 else row_page,
            row == 0,
        )
        for row, col, text, original, amount in (
            (0, 1, "2025年12月31日", "2025年12月31日", None),
            (1, 0, "资产总计", "资产总计", None),
            (1, 1, "123.45", original_value, Decimal("123.45")),
        )
    )
    chunk = LoadedChunk(chunk_id, DOC, table_id, "row", "资产总计", 1, None, None)
    snapshot = HydrationSnapshot(
        {chunk_id: chunk},
        (),
        cells,
        {
            table_id: LoadedTable(
                table_id,
                DOC,
                1,
                "合并资产负债表",
                None,
                None,
                None,
                1,
                None,
                "balance_sheet",
            )
        },
        {DOC: LoadedDocument(DOC, digest, 1)},
        {},
    )

    async def load_original(_doc_id, _file_hash):
        return raw

    context = HydrationContext(frozenset({DOC}), "test-parser", a_share_table_proof=True)
    snapshot = await attach_original_pdf_context(
        snapshot,
        load_original,
        context.allowed_doc_ids,
        a_share_table_proof=True,
    )
    result = hydrate_table_chunk(chunk, RankedItem(chunk_id, chunk.text, 1, 1), snapshot, context)
    if expected_scale is None:
        assert result.item is None
        return
    assert result.item is not None
    assert result.item.scale == expected_scale and result.item.currency == "CNY"
    assert any(f.quote == unit for f in result.item.context_fragments)
    if report_note:
        assert any(f.quote == report_note for f in result.item.context_fragments)


@pytest.mark.asyncio
async def test_original_loader_cannot_read_outside_allowed_scope():
    calls = []

    async def loader(doc_id, digest):
        calls.append((doc_id, digest))
        return original()[1]

    snapshot = await attach_original_pdf_context(context_snapshot(), loader, {uuid.UUID(int=2)})
    assert not calls
    assert not snapshot.original_pages
    allowed = await attach_original_pdf_context(context_snapshot(), loader, {DOC})
    assert len(calls) == 1
    assert (DOC, 1) in allowed.original_pages
    assert not allowed.context_warnings


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["missing", "wrong_bytes"])
async def test_missing_or_corrupt_original_is_visible_and_never_quoted(fault):
    async def loader(doc_id, digest):
        return None if fault == "missing" else original()[1] + b"drift"

    snapshot = await attach_original_pdf_context(context_snapshot(), loader, {DOC})
    assert not snapshot.original_pages
    assert len(snapshot.context_warnings) == 1
    expected = "source_missing" if fault == "missing" else "integrity_failed"
    assert expected in snapshot.context_warnings[0]


def test_real_maotai_layout_paragraph_is_narrative_without_numeric_carrier():
    data, raw = original()
    table_id = uuid.UUID(int=18)
    chunk_id = uuid.UUID(int=63)
    actual = sorted(
        (c for c in data["cells"] if c["ordinal"] == 18 and c["row_idx"] == 63),
        key=lambda c: c["col_idx"],
    )
    quote = " ".join(c["raw_text"] for c in actual if c["raw_text"])
    cells = tuple(
        LoadedCell(
            uuid.UUID(c["cell_id"]),
            table_id,
            63,
            c["col_idx"],
            c["raw_text"],
            c["raw_text"],
            None,
            (),
            c["bbox"],
            7,
            False,
        )
        for c in actual
    )
    regions = tuple(
        replace(r, page_no=7)
        for r in read_pdf_regions(
            raw, source_sha256=data["fixture_pdf_sha256"], pages=frozenset({1})
        )
    )
    snapshot = HydrationSnapshot(
        {chunk_id: LoadedChunk(chunk_id, DOC, table_id, "row", quote, 63, None, None)},
        (),
        cells,
        {table_id: LoadedTable(table_id, DOC, 18, None, None, None, None, 7, None)},
        {DOC: LoadedDocument(DOC, data["original_source_sha256"], 1)},
        {},
        {(DOC, 7): regions},
    )
    context = HydrationContext(frozenset({DOC}), "actual-v2-parser")
    ranked = RankedItem(
        chunk_id, quote, 3, 0.03, rerank_score=0.8, rerank_rank=2, scoring_source="rerank"
    )
    result = hydrate_table_chunk(snapshot.chunks[chunk_id], ranked, snapshot, context)
    assert result.item is not None
    assert not result.item.numeric_cells
    parsed = analyze(
        "贵州茅台公司的主要业务是什么",
        explicit=ExplicitConstraints(allowed_doc_ids=frozenset({DOC})),
    )
    items, gaps = _retrieval_items(RankingHydration((result.item,), (), 1, False), parsed)
    assert not gaps
    assert len(items) == 1
    assert items[0].source_type is SourceType.NARRATIVE
    assert items[0].value is None
    assert items[0].pre_rerank_rank == 3
    assert items[0].final_rank == 2
    assert any(data["unit"]["quote"] in f.quote for f in items[0].source_fragments)
    # 缺少原页佐证时仍保留表格来源；不能仅凭文字长度改证据空间。
    without_page = replace(result.item, context_fragments=())
    fallback, _ = _retrieval_items(RankingHydration((without_page,), (), 1, False), parsed)
    assert fallback[0].source_type is SourceType.TABLE


class RecordedConnection:
    def __init__(self, data):
        self.data = data

    def execute(self, statement, parameters=None):
        if statement.startswith("SELECT doc_id"):
            records = self.data["documents"]
        elif statement.startswith("SELECT f.*"):
            records = self.data["fact_rows"]
        else:
            records = [self.data["relocated_cells"][parameters[0]]]
        return SimpleNamespace(fetchall=lambda: records, fetchone=lambda: records[0])


def pab_replay(fixture_name="pab-delivered-source.json"):
    data = json.loads((FIXTURE / fixture_name).read_bytes())
    for row in data["fact_rows"]:
        row["value_num"] = Decimal(row["value_num"])
    catalog = SourceCatalog.model_validate(data["catalog"])
    adapter = ActualAdapter(
        catalog, RecordedConnection(data), data["parser_version"], data["unit_bindings"]
    )
    return data, adapter, Case.model_validate(data["case"])


def test_actual_byd_empty_header_metadata_uses_only_delivered_original_period():
    data, adapter, case = pab_replay("byd-empty-header-delivered-source.json")
    assert not data["fact_rows"][0]["header_path"]
    before = adapter.score(case, data["actual_bundle_before"])
    assert before["group_numerator"] == 0
    assert any(
        "period_header" in reason for c in before["candidates"] for reason in c["miss_reasons"]
    )
    bundle = deepcopy(data["actual_bundle_before"])
    for item in bundle["items"]:
        if item["source_type"] == "fact":
            item["source_fragments"] += data["actual_original_fragments"]
    after = adapter.score(case, bundle)
    assert after["group_numerator"] == 1
    assert after["complete"]
    assert not data["fact_rows"][0]["header_path"]


@pytest.mark.parametrize("fault", ["hash", "page", "quote_hash", "missing_header", "wrong_value"])
def test_actual_byd_empty_header_cannot_be_replaced_by_guessed_or_wrong_context(fault):
    data, adapter, case = pab_replay("byd-empty-header-delivered-source.json")
    bundle = deepcopy(data["actual_bundle_before"])
    fragments = deepcopy(data["actual_original_fragments"])
    for fragment in fragments:
        if fault == "hash":
            fragment["document_hash"] = "0" * 64
        elif fault == "page":
            for loc in fragment["locators"]:
                loc["page_no"] = 1
        elif fault == "quote_hash":
            fragment["quote_hash"] = "0" * 64
    if fault == "missing_header":
        fragments = [f for f in fragments if "2024" not in f["quote"] and "2023" not in f["quote"]]
    for item in bundle["items"]:
        if item["source_type"] == "fact":
            item["source_fragments"] += fragments
            if fault == "wrong_value":
                item["value"] = "0"
    assert adapter.score(case, bundle)["group_numerator"] == 0


def test_actual_pab_failure_requires_delivered_original_label_and_period():
    data, adapter, case = pab_replay()
    before = adapter.score(case, data["actual_bundle_before"])
    assert before["group_numerator"] == 0
    bundle = deepcopy(data["actual_bundle_before"])
    for item in bundle["items"]:
        if item["source_type"] == "fact":
            item["source_fragments"] += data["actual_original_fragments"]
    after = adapter.score(case, bundle)
    assert after["group_numerator"] == 1
    assert after["complete"]


@pytest.mark.parametrize("fault", ["hash", "page", "quote_hash", "missing_header"])
def test_actual_pab_original_context_cannot_cover_wrong_source_or_missing_period(fault):
    data, adapter, case = pab_replay()
    bundle = deepcopy(data["actual_bundle_before"])
    fragments = deepcopy(data["actual_original_fragments"])
    for f in fragments:
        if fault == "hash":
            f["document_hash"] = "0" * 64
        elif fault == "page":
            for loc in f["locators"]:
                loc["page_no"] = 1
        elif fault == "quote_hash":
            f["quote_hash"] = "0" * 64
    if fault == "missing_header":
        fragments = [f for f in fragments if "2024" not in f["quote"] and "2023" not in f["quote"]]
    for item in bundle["items"]:
        if item["source_type"] == "fact":
            item["source_fragments"] += fragments
    assert adapter.score(case, bundle)["group_numerator"] == 0


@pytest.mark.parametrize(
    "query,expected",
    [
        (
            "What is Intel's revenue for FY2024? Also provide the disclosure for material risks.",
            "material risks.",
        ),
        ("2024年营业收入是多少，同时提供原文：公司主要业务及风险。", "公司主要业务及风险。"),
        ("What is revenue for FY2024? Also provide the disclosure", None),
        ("公司主要业务是什么", None),
        ("2024年营业收入是多少", None),
    ],
)
def test_disclosure_clause_keeps_full_numeric_constraints(query, expected):
    parsed = analyze(
        query,
        explicit=ExplicitConstraints(
            allowed_doc_ids=frozenset({DOC}),
            metric_code="revenue" if query.startswith("What") else None,
        ),
    )
    assert disclosure_query(parsed) == (expected or query)
    assert parsed.query == query
