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
    bind_detached_annual_header,
    needs_previous_annual_header,
    pdf_unit_glossary,
)
from app.ingest.quality import compute_quality
from app.rag.hydration import (
    HydrationContext,
    HydrationSnapshot,
    LoadedDocument,
    LoadedTable,
    NumericCell,
    SourceLocator,
    _a_share_amount_proof,
)
from app.rag.original_pdf import ASharePresentation, OriginalPdfRegion, read_a_share_presentation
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


def test_continuation_density_counts_empty_source_cells_but_not_projection_padding():
    table = TableData(
        grid=[["项目", "附注", "年度"], ["收入", "", "10"], ["成本", "", "9"]],
        extractor=Extractor.PDF_LINES,
        row_origins=[
            {"columns": {"0": 0, "1": 1, "2": 2}},
            {"columns": {"0": 0, "1": 1, "2": 2}},
            {"columns": {"0": 0, "2": 1}},
        ],
    )
    assert compute_quality(table).numeric_ratio == 2 / 8
    assert table.grid[-1] == ["成本", "", "9"]
    table.row_origins = []
    assert compute_quality(table).numeric_ratio == 2 / 9


@pytest.mark.parametrize(
    "defect", [None, "wrong_caption", "wrong_mapping", "no_span", "missing_year", "extra_note"]
)
def test_footer_caption_and_unit_require_local_annual_columns_and_a_verified_label(defect):
    table = _opening()
    table.grid = [
        ["", "项目", "附注", "2025年度", "2024年度"],
        ["一、营业总收入", None, "", "123.00", "98.00"],
    ]
    table.label_column = 1
    table.spans = {(1, 0): (1, 2)}
    table.cell_bboxes = {
        (1, 0): BBox(0, 100, 160, 120),
        (1, 3): BBox(200, 100, 400, 120),
        (1, 4): BBox(400, 100, 600, 120),
    }
    table.period_labels = {3: "2025年度", 4: "2024年度"}
    current = _columns(82)
    prior = [
        ("合并利润表", BBox(5, 680, 90, 703)),
        ("2024年1-12月" if defect == "wrong_caption" else "2025年1-12月", BBox(5, 706, 110, 720)),
        ("单位：元 币种：人民币", BBox(370, 730, 490, 741)),
    ]
    if defect == "wrong_mapping":
        table.period_labels[3] = "2023年度"
    if defect == "no_span":
        table.spans.clear()
    if defect == "missing_year":
        current.pop()
    if defect == "extra_note":
        prior.append(("母公司报表附注", BBox(15, 746, 180, 760)))
    bind_detached_annual_header([table], prior, 800, current, 800)
    if defect:
        assert table.title is table.preceding_statement_page is None
    else:
        assert (table.title, table.currency, table.preceding_statement_page) == (
            "合并利润表",
            "CNY",
            7,
        )


@pytest.mark.parametrize(
    "change",
    [None, "split_currency", "new_paragraph", "different_column", "subsidiary", "conflict"],
)
def test_presentation_across_two_native_lines_keeps_both_witnesses(change):
    with pymupdf.open() as doc:
        page = doc.new_page()
        before, after = (
            ("本财务报表以人民币", "列示。")
            if change == "split_currency"
            else ("本财务报", "表以人民币列示。")
        )
        prefix = "说明" * 18 + ("境外子公司" if change == "subsidiary" else "。")
        page.insert_text((45, 100), prefix + before, fontname="china-s")
        x = 240 if change == "different_column" else 45
        y = 170 if change == "new_paragraph" else 120
        page.insert_text((x, y), after, fontname="china-s")
        if change == "conflict":
            page.insert_text((45, 200), "本财务报表以美元列示。", fontname="china-s")
        result = read_a_share_presentation([(page, page.get_text("blocks"))])
        if change == "conflict":
            assert result is None
        elif change in {None, "split_currency"}:
            assert result.currency.quote.endswith(before)
            assert [region.quote for region in result.currency_support] == [after]
        else:
            assert result.currency is None and not result.currency_support


@pytest.mark.parametrize("defect", [None, "other_header", "interim", "not_first", "titled"])
def test_fragmented_header_can_trigger_previous_page_lookup(defect):
    table = _opening()
    table.grid[0] = ["", "项目", "", "2025年度", "", "2024年度"]
    table.period_labels = {3: "2025年度", 5: "2024年度"}
    if defect == "other_header":
        table.grid[0][1] = "费用"
    elif defect == "interim":
        table.period_labels[3] = "2025年上半年"
    elif defect == "not_first":
        table.grid[0][0] = "附注"
    elif defect == "titled":
        table.title = "母公司利润表"
    assert needs_previous_annual_header(table) is (defect is None)


@pytest.mark.parametrize("placement", ["previous", "current"])
@pytest.mark.parametrize("change", [None, "offset", "overlap", "foreign", "second_unit"])
def test_detached_header_requires_one_aligned_pair_of_amount_fields(placement, change):
    table = _opening()
    table.grid.insert(0, ["项目", "2025年度", "2024年度"])
    table.cell_bboxes = {(1, col): box for (_, col), box in table.cell_bboxes.items()}
    table.period_labels = {1: "2025年度", 2: "2024年度"}
    prior = [
        ("合并利润表", BBox(220, 688, 380, 704)),
        ("2025年1—12月", BBox(230, 710, 370, 724)),
    ]
    current = _columns(82)
    top = 735 if placement == "previous" else 42
    y = top + 15 if change == "offset" else top
    x = 450 if change == "overlap" else 480
    text = {"foreign": "币种：美元", "second_unit": "单位：元"}.get(change, "币种：人民币")
    fields = [(text, BBox(x, y, 570, y + 12)), ("单位：元", BBox(410, top, 470, top + 12))]
    (prior if placement == "previous" else current).extend(fields)
    bind_detached_annual_header([table], prior, 800, current, 800)
    if change:
        assert table.title is table.preceding_statement_page is None
    else:
        assert (table.title, table.currency, table.unit) == ("合并利润表", "CNY", "元")
        assert table.unit_source == ("inherited" if placement == "previous" else "table")


@pytest.mark.parametrize("cash", [False, True])
@pytest.mark.parametrize(
    "defect",
    [None, "no_period", "interim", "year", "scope", "other_heading", "unit", "duplicate", "scale"],
)
def test_footer_title_and_caption_can_precede_local_unit_and_header(cash, defect):
    title = "合并现金流量表" if cash else "合并利润表"
    prior = [
        (title, BBox(220, 688, 380, 704)),
        ("2025年1—12月", BBox(230, 710, 370, 724)),
        ("19 / 215", BBox(280, 765, 320, 779)),
    ]
    current = [
        ("2025年年度报告", BBox(250, 12, 350, 28)),
        ("单位：元 币种：人民币", BBox(415, 51, 580, 65)),
        *_columns(82),
    ]
    table = _opening()
    table.grid = [["项目", "2025年度", "2024年度"], *table.grid]
    table.period_labels = {1: "2025年度", 2: "2024年度"}
    if cash:
        table.grid[1:] = [
            ["一、经营活动产生的现金流量：", "", ""],
            ["销售商品、提供劳务收到的现金", "123.00", "98.00"],
        ]
    row = 2 if cash else 1
    table.cell_bboxes = {(row, i): BBox(i * 200, 100, i * 200 + 200, 120) for i in range(3)}
    if defect == "no_period":
        prior.pop(1)
    elif defect == "interim":
        prior[1] = ("2025年1—6月", prior[1][1])
    elif defect == "year":
        current[0] = ("2024年年度报告", current[0][1])
    elif defect == "scope":
        prior[0] = (title.replace("合并", "母公司"), prior[0][1])
    elif defect == "other_heading":
        current.insert(1, ("母公司利润表", BBox(230, 30, 370, 46)))
    elif defect == "unit":
        current[1] = ("单位：元 币种：美元", current[1][1])
    elif defect == "duplicate":
        prior.insert(2, ("单位：万元", BBox(415, 730, 580, 744)))
    elif defect == "scale":
        table.unit, table.scale = "万元", 10000
    bind_detached_annual_header([table], prior, 800, current, 800)
    if defect:
        assert table.title is table.preceding_statement_page is None
    else:
        assert (table.title, table.preceding_statement_page) == (title, 7)
        assert (table.unit, table.scale, table.currency, table.unit_source) == (
            "元",
            1,
            "CNY",
            "table",
        )
        assert table.period_labels == {1: "2025年度", 2: "2024年度"}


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
    bind_detached_annual_header([table], prior, 800, current, 800)
    if defect:
        assert not table.title and not table.period_labels
    else:
        assert (table.title, table.preceding_statement_page) == ("合并利润表", 7)
        assert table.period_labels == {1: "2025年度", 2: "2024年度"}
        assert table.scale == 1 and table.currency is None


@pytest.mark.parametrize(
    "defect",
    [
        None,
        "other_scope",
        "missing_section",
        "other_activity",
        "amount_in_section",
        "wrong_row",
        "wrong_year",
        "unrelated_footer",
        "misaligned",
        "duplicate",
        "no_amount",
    ],
)
def test_cash_flow_footer_binds_only_to_the_verified_opening_amounts(defect):
    table = _opening()
    table.grid[0] = ["一、经营活动产生的现金流量：", "", ""]
    table.grid[1] = ["销售商品、提供劳务收到的现金", "127.22", "102.18"]
    table.cell_bboxes = {(1, i): BBox(i * 200, 100, i * 200 + 200, 120) for i in range(3)}
    prior = [
        (
            "母公司现金流量表" if defect == "other_scope" else "合并现金流量表",
            BBox(5, 680, 120, 703),
        ),
        ("单位：元", BBox(370, 704, 425, 720)),
        *_columns(730),
        ("第 7 页 共 86 页", BBox(260, 770, 335, 785)),
    ]
    if defect == "missing_section":
        table.grid.pop(0)
    if defect == "other_activity":
        table.grid[0][0] = "二、投资活动产生的现金流量："
    if defect == "amount_in_section":
        table.grid[0][1] = "800"
    if defect == "wrong_row":
        table.grid[1][0] = "购买商品、接受劳务支付的现金"
    if defect == "no_amount":
        table.grid[1][1] = "未披露"
    if defect == "wrong_year":
        prior[4] = ("2023年度", prior[4][1])
    if defect == "unrelated_footer":
        prior.append(("三、其他事项", BBox(30, 745, 100, 760)))
    if defect == "misaligned":
        table.cell_bboxes[1, 1] = BBox(320, 100, 400, 120)
    tables = [table, _opening()] if defect == "duplicate" else [table]
    bind_detached_annual_header(tables, prior, 800, [], 800)
    if defect:
        assert (
            not table.title and not table.period_labels and table.preceding_statement_page is None
        )
    else:
        assert (table.title, table.preceding_statement_page) == ("合并现金流量表", 7)
        assert table.period_labels == {1: "2025年度", 2: "2024年度"}
        assert table.unit == "元" and table.currency is None


@pytest.mark.parametrize(
    "change",
    [
        None,
        "wrong_currency",
        "new_section",
        "no_heading",
        "two_breaks",
        "three_breaks",
        "middle_section",
        "middle_shift",
        "missing_top",
        "missing_bottom",
        "interruption",
    ],
)
def test_glossary_continuation_requires_an_aligned_definition(change):
    with pymupdf.open() as doc:
        page = doc.new_page()
        if change != "no_heading":
            page.insert_text((40, 70), "释义", fontname="china-s")
        page.insert_text((40, 110), "释义项 指 释义内容", fontname="china-s")
        page.insert_text((170, 750), "指", fontname="china-s")
        if change in {
            "two_breaks",
            "three_breaks",
            "middle_section",
            "middle_shift",
            "missing_top",
            "missing_bottom",
            "interruption",
        }:
            middle = doc.new_page()
            if change == "middle_section":
                middle.insert_text((40, 400), "第 三 节 董事会报告", fontname="china-s")
            if change not in {"missing_top", "interruption"}:
                middle.insert_text((170, 80), "指", fontname="china-s")
            if change not in {"missing_bottom", "interruption"}:
                middle.insert_text(
                    (210 if change == "middle_shift" else 170, 745), "指", fontname="china-s"
                )
            if change == "three_breaks":
                middle = doc.new_page()
                for y in [85, 480, 730]:
                    middle.insert_text((170, y), "指", fontname="china-s")
        page = doc.new_page()
        if change == "new_section":
            page.insert_text((40, 60), "第二节", fontname="china-s")
        name = "美元" if change == "wrong_currency" else "人民币"
        for x, text in [(40, "元（万元）"), (170, "指"), (235, f"{name}元（{name}万元）")]:
            page.insert_text((x, 105), text, fontname="china-s")
        found = pdf_unit_glossary(page)
        assert [entry[2] for entry in found] == (
            [True]
            if change in {None, "two_breaks", "three_breaks"}
            else [False]
            if change == "wrong_currency"
            else []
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


@pytest.mark.parametrize("field", ["PAGE", "PAGE\\", "PAID", "PAGE注", "shift"])
def test_only_aligned_vertical_page_field_can_follow_annual_columns(field):
    table = _opening()
    previous = [
        ("合并利润表", BBox(5, 650, 90, 669)),
        ("单位：元", BBox(370, 675, 425, 687)),
        *_columns(690),
    ]
    for i, letter in enumerate("PAGE" if field == "shift" else field):
        x = 340 if field == "shift" and i == 2 else 300
        previous.append((letter, BBox(x, 730 + i * 12, x + 5, 740 + i * 12)))
    bind_detached_annual_header([table], previous, 800, [], 800)
    assert bool(table.title) == (field in {"PAGE", "PAGE\\"})


@pytest.mark.parametrize(
    "change",
    [
        None,
        "foreign",
        "wrong_year",
        "alias",
        "rounding",
        "scale",
        "parent",
        "missing",
        "conflict",
        "issuer",
    ],
)
def test_income_corroboration_binds_audited_amount_and_issuer(change):
    from app.ingest.pdf_context import CurrencyNote
    from app.ingest.pdf_income_currency import IncomeCurrency, Witness

    check = IncomeCurrency()
    scope = (
        "我们审计了示例股份有限公司（以下简称示例公司）财务报表，包括2025年12月31日的合并及母公司资产负债表，"
        "2025年度的合并及母公司利润表、合并及母公司现金流量表、合并及母公司所有者权益变动表，以及相关财务报表附注。"
    )
    revenue = "2025年度，示例公司营业收入金额为人民币12.35万元。"
    for variant, old, new in [
        ("foreign", "人民币", "美元"),
        ("wrong_year", "2025", "2024"),
        ("alias", "示例公司", "其他公司"),
        ("rounding", "12.35", "12.34"),
    ]:
        if variant == change:
            revenue = revenue.replace(old, new)
    box = BBox(10, 10, 500, 22)
    check.audit = [
        [
            Witness(1, box, "示例股份有限公司2025年年度报告全文"),
            Witness(1, box, scope + "（一）收入确认" + revenue),
        ]
    ]
    rows = [
        [
            "其他股份有限公司2025年年度报告全文"
            if change == "issuer"
            else "示例股份有限公司2025年年度报告全文"
        ],
        ["母公司利润表" if change == "parent" else "合并利润表"],
        ["单位：万元" if change == "scale" else "单位：元"],
        ["项目", "2025年度", "2024年度"],
        ["一、营业总收入", "123,450.01", "100.00"],
        ["其中：营业收入", "123,450.01", "100.00"],
    ]
    check.income = [
        [
            Witness(3, BBox(100 * j, 30 * i, 100 * j + 90, 30 * i + 10), v)
            for i, row in enumerate(rows)
            for j, v in enumerate(row)
        ]
    ]
    note = CurrencyNote(6, box, "采用人民币为记账本位币。", "本公司", "CNY", False)
    notes = [] if change == "missing" else [note]
    if change == "conflict":
        notes.append(replace(note, currency="USD"))
    proof = check.resolve(notes)
    assert bool(proof) == (change is None)
    if proof:
        assert (proof.year, proof.page) == (2025, 3)
        assert {w.page for w in proof.sources} == {1, 3, 6}


@pytest.mark.parametrize(
    "change", [None, "parent", "wrong_amount", "shift", "interruption", "wrong_page"]
)
def test_fx_support_requires_reconciled_group_note_across_pages(change):
    from app.ingest.pdf_income_currency import Witness, _fx_rows

    def row(page, top, *cells):
        return [
            Witness(page, BBox(100 * i, top, 100 * i + 80, top + 10), text)
            for i, text in enumerate(cells)
        ]

    lines = [
        *row(4, 100, "六、合并财务报表项目注释"),
        *row(6, 100, "七、母公司财务报表项目注释" if change == "parent" else "存货"),
        *row(7, 680, "15、外币货币性项目"),
        *row(7, 700, "（1）外币货币性项目"),
        *row(7, 720, "单位：元"),
        *row(7, 740, "项目", "期末外币余额", "折算汇率", "期末折算人民币余额"),
        *row(8, 30, "某公司2025年年度报告全文"),
        *row(8, 780, "9" if change == "wrong_page" else "8"),
        *row(8, 70, "母公司" if change == "interruption" else "货币资金"),
        *row(
            8,
            90,
            "其中：欧元",
            "100.00",
            "7.5000",
            "751.00" if change == "wrong_amount" else "750.00",
        ),
    ]
    if change == "shift":
        lines[-1] = replace(lines[-1], box=BBox(300, 110, 380, 120))
    assert bool(_fx_rows(lines, "某公司2025年年度报告全文")) == (change is None)


@pytest.mark.parametrize(
    "title,offset", [("合并利润表", 0), ("合并利润表", 40), ("合并现金流量表", 0)]
)
def test_statement_specific_currency_cannot_be_reused_by_another_table(title, offset):
    key = uuid4()
    doc = LoadedDocument(key, "a" * 64, 1)
    table = LoadedTable(uuid4(), key, 1, title, "元", 1, "CNY", 7, None)
    cell = NumericCell(uuid4(), 1, 1, Decimal(1), "1", (), SourceLocator(7, [0, 80, 120, 95]))
    anchor = OriginalPdfRegion(7, (10, 10, 100, 24), title, "line")
    unit = OriginalPdfRegion(7, (10, 30, 100, 46), "单位：元", "line")
    witness = OriginalPdfRegion(7, (10, 10 + offset, 100, 24 + offset), "合并利润表", "currency")
    presentation = ASharePresentation(None, None, None, None, income_currency=(witness,))
    snapshot = HydrationSnapshot(
        {},
        (),
        (),
        {},
        {},
        {},
        original_pages={(key, 7): (anchor, unit)},
        original_a_share_presentation={key: presentation},
    )
    result = _a_share_amount_proof(
        snapshot, doc, HydrationContext(frozenset({key}), "v1"), table, (), (cell,)
    )
    assert bool(result) == (title == "合并利润表" and not offset)


@pytest.mark.parametrize("span", [1, 2])
def test_cash_flow_merged_section_must_cover_label_column(span):
    table = _opening()
    table.label_column = 1
    table.grid = [
        ["一、经营活动产生的现金流量：", None, "", ""],
        ["", "销售商品、提供劳务收到的现金", "12.00", "13.00"],
    ]
    table.spans = {(0, 0): (1, span)}
    table.cell_bboxes = {(1, i + 1): BBox(i * 200, 100, i * 200 + 200, 120) for i in range(3)}
    prior = [
        ("合并现金流量表", BBox(5, 650, 130, 669)),
        ("单位：元", BBox(370, 675, 425, 687)),
        *_columns(710),
    ]
    bind_detached_annual_header([table], prior, 800, [], 800)
    assert bool(table.title) == (span == 2)


@pytest.mark.parametrize(
    "definition,ok",
    [
        ("元人民币、万元人民币、亿元人民币", True),
        ("元人民币、万元美元、亿元人民币", False),
        ("元人民币、亿元人民币、万元人民币", False),
        ("元人民币、万元人民币", False),
    ],
)
def test_currency_suffix_requires_every_unit_in_order(definition, ok):
    from app.ingest.pdf_context import pdf_glossary_defines_cny

    assert pdf_glossary_defines_cny("元、万元、亿元", definition) is ok


@pytest.mark.parametrize("change", [None, "missing", "company", "foreign", "distant"])
def test_group_cross_reference_requires_matching_consolidation(change):
    from app.ingest.pdf_context import paired_pdf_currencies, pdf_currency_notes

    with pymupdf.open() as doc:
        page = doc.new_page()
        for i, text in enumerate(
            [
                "4、记账本位币",
                "本公司以人民币为记账本位币。",
                "本集团下属子公司示例有限公司，根据其经营所处的主要经济环境自行决定其记账本位币，本集团在编制",
                "财务报表时按照五、10所述方法折算为人民币。",
            ]
        ):
            page.insert_text((50, 80 + 20 * i), text, fontname="china-s", fontsize=9)
        notes = list(pdf_currency_notes(page, page.get_text()))
        if change != "missing":
            if change == "distant":
                for _ in range(3):
                    doc.new_page()
            page = doc.new_page()
            page.insert_text((50, 80), "（2）外币财务报表的折算", fontname="china-s", fontsize=9)
            subject = "其他集团" if change == "company" else "本集团"
            currency = "美元" if change == "foreign" else "人民币"
            page.insert_text(
                (50, 100),
                f"{subject}在编制合并财务报表时将境外经营的财务报表折算为{currency}。",
                fontname="china-s",
                fontsize=9,
            )
            notes.extend(pdf_currency_notes(page, page.get_text()))
    currencies = paired_pdf_currencies(notes)
    assert (currencies.keys() == {"CNY"}) == (change is None)
    if change == "foreign":
        assert currencies.keys() == {"CNY", "USD"}


@pytest.mark.parametrize("reference", ["", "注释8", "七、19", "附注六、7"])
@pytest.mark.parametrize("cash", [False, True])
def test_detached_note_header_preserves_physical_period_columns(reference, cash):
    from app.ingest.periods import source_column_roles

    table = _opening()
    title = "合并现金流量表" if cash else "合并利润表"
    label = "销售商品、提供劳务收到的现金" if cash else "一、营业总收入"
    table.grid = [["一、经营活动产生的现金流量：", "", "", ""]] if cash else []
    table.grid.append([label, reference, "128.00", "99.00"])
    table.cell_bboxes = {(int(cash), i): BBox(i * 150, 100, i * 150 + 150, 120) for i in range(4)}
    previous = [
        (title, BBox(5, 650, 120, 669)),
        ("单位：元 币种：人民币", BBox(370, 680, 530, 692)),
        *(
            (v, BBox(150 * i + 30, 710, 150 * i + 100, 721))
            for i, v in enumerate(["项目", "附注八", "2027年度", "2026年度"])
        ),
    ]
    bind_detached_annual_header([table], previous, 800, [], 800)
    assert (table.title, table.preceding_statement_page) == (title, 7)
    assert table.period_labels == {2: "2027年度", 3: "2026年度"}
    assert source_column_roles(table) == {"1": "note_reference"}
    assert table.grid[-1][1] == reference


@pytest.mark.parametrize(
    "defect",
    [
        "shift",
        "unrelated",
        "conflict",
        "ambiguous",
        "foreign",
        "year",
        "fragment",
        "amount",
        "parent",
        "missing",
        "off_row",
    ],
)
def test_detached_note_header_requires_a_unique_aligned_note_cell(defect):
    table = _opening()
    table.grid = [
        [
            "一、营业总收入",
            {"fragment": "注释8收入", "amount": "535.40"}.get(defect, ""),
            "120",
            "100",
        ]
    ]
    table.cell_bboxes = {(0, i): BBox(150 * i, 80, 150 * i + 150, 100) for i in range(4)}
    previous = [
        ("母公司利润表" if defect == "parent" else "合并利润表", BBox(5, 650, 120, 669)),
        ("单位：美元" if defect == "foreign" else "单位：元", BBox(370, 680, 530, 692)),
        ("项目", BBox(30, 710, 95, 721)),
        ("说明" if defect == "unrelated" else "附注", BBox(170, 710, 230, 721)),
        ("2027年度", BBox(330, 710, 395, 721)),
        ("2026年度", BBox(480, 710, 545, 721)),
    ]
    if defect == "shift":
        previous[3] = ("附注", BBox(130, 710, 180, 721))
    if defect == "off_row":
        previous[3] = ("附注", BBox(170, 697, 230, 708))
    if defect == "missing":
        del table.cell_bboxes[0, 1]
    if defect == "ambiguous":
        table.cell_bboxes[0, 0] = BBox(0, 80, 250, 100)
    if defect == "conflict":
        table.note_reference_columns.add(2)
    before = set(table.note_reference_columns)
    current = [("2026年年度报告", BBox(20, 30, 130, 42))] if defect == "year" else []
    bind_detached_annual_header([table], previous, 800, current, 800)
    assert table.title is None and table.preceding_statement_page is None
    assert not table.period_labels and table.note_reference_columns == before
