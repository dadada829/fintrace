"""PDF 回退路径的测试（用假 page 对象，不依赖 pymupdf 与真实 PDF 文件）。

守一条**契约型**规则：`TableData.ordinal` 是"该表在**源文档**中的序号"。
它曾经在 PDF 路径上按页重置（`ordinal = 0` 写在页循环里），于是"第 3 张表"
在整份文档里会指向多个位置 —— 而它是无坐标源做引用高亮的寻址键，
重复即失效。HTML 路径一直是文档级序号，两条路径必须一致。
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar, Literal

import pytest

from app.ingest.models import BBox, BlockKind, Extractor, TableData
from app.ingest.pdf_tables import _table_from_pymupdf, extract_pages


class _FakeTable:
    """pymupdf 的 Table 只被用到两个成员：`extract()` 与 `rows[].cells`。"""

    def __init__(self, rows: list[list[str]]) -> None:
        self._rows = rows

    def extract(self) -> list[list[str]]:
        return self._rows

    @property
    def rows(self) -> list[object]:
        # 空 rows → 没有 bbox → 不产生 covered 语义（本测试只关心 ordinal）
        return []


class _FakeTableWithBboxes:
    def extract(self) -> list[list[str]]:
        return [["Cash", "1,234"]]

    @property
    def rows(self) -> list[object]:
        class _Row:
            cells: ClassVar[list[tuple[int, int, int, int] | None]] = [
                (1, 2, 3, 4),
                None,
            ]

        return [_Row()]


class _FakeFinder:
    def __init__(self, count: int) -> None:
        self.tables = [_FakeTable([["Cash", "1,234"], ["Total assets", "5,000"]])] * count


class _FakePage:
    class _Rect:
        width = 612.0
        height = 792.0

    def __init__(self, tables_per_strategy: int) -> None:
        self._count = tables_per_strategy
        self.rect = self._Rect()

    def get_text(self, kind: str = "text") -> str | dict | list:
        # 生产实现会调 get_text("dict") 取版式块（blocks 层输入）；
        # 本测试只关心表格与文本，dict 形态给空 blocks 即可
        if kind == "dict":
            return {"blocks": []}
        if kind == "words":
            return []
        return "page text with 1,234"

    def find_tables(self, strategy: str) -> _FakeFinder:
        # 两个策略各返回同样多的表：真实路径会把两者的结果都保留
        return _FakeFinder(0 if strategy == "lines_strict" else self._count)


class _FakeDoc:
    page_count = 2

    def __init__(self) -> None:
        self._pages = [_FakePage(1), _FakePage(1)]

    def __getitem__(self, index: int) -> _FakePage:
        return self._pages[index]

    def __enter__(self) -> _FakeDoc:
        return self

    def __exit__(self, *exc: object) -> Literal[False]:
        return False


class _FakePymupdf:
    @staticmethod
    def open(stream: bytes | None = None, filetype: str | None = None) -> _FakeDoc:
        return _FakeDoc()


def test_extract_pages_keeps_paragraph_sharing_a_pdf_block_with_table_rows(monkeypatch):
    bbox = BBox(90, 200, 420, 300)

    def table_on_page(page, page_no, *, start_ordinal):
        table = TableData(
            grid=[["Operating cash flow", "120", "100"]],
            page_no=page_no,
            ordinal=start_ordinal,
            extractor=Extractor.PDF_LINES,
            table_bbox=bbox,
        )
        return [table], [bbox]

    def get_text(page, kind="text"):
        if kind == "words":
            return []
        if kind == "dict":
            return {
                "blocks": [
                    {
                        "type": 0,
                        "bbox": [100, 215, 400, 330],
                        "lines": [
                            {
                                "spans": [
                                    {
                                        "text": "Operating cash flow 120 100",
                                        "size": 9,
                                        "bbox": [100, 215, 400, 235],
                                    }
                                ]
                            },
                            {
                                "spans": [
                                    {
                                        "text": "Collections improved during the year.",
                                        "size": 9,
                                        "bbox": [100, 315, 400, 330],
                                    }
                                ]
                            },
                        ],
                    },
                ],
            }
        return "Operating cash flow 120 100\nCollections improved during the year."

    monkeypatch.setattr("app.ingest.pdf_tables._import_pymupdf", lambda: _FakePymupdf)
    monkeypatch.setattr("app.ingest.pdf_tables._extract_page_tables", table_on_page)
    monkeypatch.setattr(_FakePage, "get_text", get_text)

    result = extract_pages(b"%PDF-1.7", filename="stub.pdf", page_numbers={1})

    assert [(block.block_type, block.text) for block in result.blocks] == [
        (BlockKind.TABLE, ""),
        (BlockKind.PARA, "Collections improved during the year."),
    ]
    assert result.blocks[1].bbox == BBox(100, 315, 400, 330)


class TestOrdinalIsDocumentScoped:
    def test_ordinals_continue_across_pages(self, monkeypatch):
        monkeypatch.setattr("app.ingest.pdf_tables._import_pymupdf", lambda: _FakePymupdf)
        result = extract_pages(b"%PDF-1.7", filename="stub.pdf")

        # 每页两个策略各 1 张表 → 第 1 页 ordinal 0/1，第 2 页接着 2/3（不是重新从 0 开始）
        assert [table.ordinal for table in result.tables] == [0, 1, 2, 3]

    def test_page_no_and_extractor_are_recorded(self, monkeypatch):
        monkeypatch.setattr("app.ingest.pdf_tables._import_pymupdf", lambda: _FakePymupdf)
        result = extract_pages(b"%PDF-1.7", filename="stub.pdf")

        assert [table.page_no for table in result.tables] == [1, 1, 2, 2]
        # 两个策略的结果都保留，且来源可区分（ADR-0014：必须能按来源统计质量）
        assert [table.extractor for table in result.tables] == [
            Extractor.PDF_LINES,
            Extractor.PDF_TEXT,
            Extractor.PDF_LINES,
            Extractor.PDF_TEXT,
        ]

    def test_pages_carry_text_layer_flag(self, monkeypatch):
        monkeypatch.setattr("app.ingest.pdf_tables._import_pymupdf", lambda: _FakePymupdf)
        result = extract_pages(b"%PDF-1.7", filename="stub.pdf")

        assert result.pages[0].text_layer_ok
        assert result.pages[0].width == 612.0


def test_pdf_table_records_row_source_pages_and_cell_bboxes():
    table = _table_from_pymupdf(
        _FakeTableWithBboxes(), page_no=7, ordinal=0, extractor=Extractor.PDF_TEXT
    )

    assert table.row_pages == [[7]]
    assert table.row_bboxes == [[BBox(1, 2, 3, 4), None]]


@pytest.mark.parametrize(
    ("local_currency_hint", "expected_currency"),
    [("Amounts in US dollars", "USD"), (None, "HKD")],
)
def test_report_currency_preserves_nearer_local_currency_hint(
    monkeypatch, local_currency_hint: str | None, expected_currency: str
) -> None:
    report_hint = (
        "Financial figures in this Annual Report are expressed in HKD unless otherwise stated"
    )
    report_line = {
        "spans": [{"text": report_hint, "size": 10.0}],
        "bbox": [10, 40, 450, 55],
    }
    unit_line = {"spans": [{"text": "2024 $m", "size": 10.0}], "bbox": [10, 90, 150, 105]}
    local_lines = [unit_line]
    page_text = ["2024 $m"]
    if local_currency_hint is not None:
        local_lines.append(
            {
                "spans": [{"text": local_currency_hint, "size": 10.0}],
                "bbox": [10, 70, 300, 85],
            }
        )
        page_text.append(local_currency_hint)

    class _Page:
        rect = SimpleNamespace(width=612.0, height=792.0)

        def __init__(self, text: str, lines: list[dict]) -> None:
            self._text = text
            self._lines = lines

        def get_text(self, kind: str = "text") -> str | dict | list:
            if kind == "words":
                return []
            if kind == "dict":
                return {
                    "blocks": [
                        {"type": 0, "bbox": line["bbox"], "lines": [line]} for line in self._lines
                    ]
                }
            return self._text

    pages = [
        _Page(report_hint, [report_line]),
        _Page("\n".join(page_text), local_lines),
    ]

    class _Doc:
        page_count = len(pages)

        def __getitem__(self, index: int) -> _Page:
            return pages[index]

        def __enter__(self) -> _Doc:
            return self

        def __exit__(self, *exc: object) -> Literal[False]:
            return False

    class _Pymupdf:
        @staticmethod
        def open(stream: bytes | None = None, filetype: str | None = None) -> _Doc:
            return _Doc()

    table = TableData(
        grid=[["", "2024 $m"], ["Revenue", "1,234"]],
        table_bbox=BBox(0, 110, 500, 300),
    )
    monkeypatch.setattr("app.ingest.pdf_tables._import_pymupdf", lambda: _Pymupdf)
    monkeypatch.setattr(
        "app.ingest.pdf_tables._extract_page_tables",
        lambda _page, page_no, *, start_ordinal: (
            ([table], [table.table_bbox]) if page_no == 2 else ([], [])
        ),
    )

    result = extract_pages(b"%PDF-1.7", filename="currency-context.pdf")

    assert result.tables[0].currency == expected_currency


def test_strict_lines_recovers_original_income_cells_and_coordinates():
    pytest.importorskip("pymupdf")
    from app.ingest import parse_pdf

    raw = (
        Path(__file__).parent / "fixtures/acquisition/832885-income-pages5-70-71.pdf"
    ).read_bytes()
    result = parse_pdf(raw)
    tables = [
        table
        for table in result.tables
        if table.quality.extraction_parameters.get("strategy") == "lines_strict"
        and table.title == "合并利润表"
    ]
    assert len(tables) == 1
    table = tables[0]
    row_index, row = next(
        (i, row) for i, row in enumerate(table.grid) if row[0] == "其中：营业收入"
    )
    assert row[2:] == ["147,159,277.43", "135,067,945.88"]
    assert (table.unit, table.scale) == ("元", 1)
    assert table.pages == [2, 3]
    assert table.row_pages[row_index] == [2]
    assert table.row_bboxes[row_index][2] is not None
    assert table.extractor is Extractor.PDF_LINES
    assert not table.quality.needs_review
    from app.facts.extractor import extract_facts

    candidates, _gaps = extract_facts(result.tables, result.blocks)
    current = [
        c
        for c in candidates
        if c.metric_code == "total_revenue" and str(c.period_end) == "2024-12-31"
    ]
    assert len(current) == 1
    assert str(current[0].value) == "147159277.43"
    assert (str(current[0].period_start), current[0].currency) == ("2024-01-01", "CNY")
    # The wider grid now survives the density check. Its fragmented words
    # must still be flagged independently of the clean strict-lines view.
    fragmented = [t for t in result.tables if t.title == table.title and t.n_cols > table.n_cols]
    assert len(fragmented) == 1
    assert "source_word_fragment" in fragmented[0].quality.rejection_reasons


@pytest.mark.parametrize("case", ["missing", "different_year", "interim", "unqualified_title"])
def test_bare_year_needs_the_matching_full_report_period_and_primary_statement(case):
    pytest.importorskip("pymupdf")
    from app.ingest import parse_pdf
    from app.ingest.periods import detect_period_columns

    raw = (
        Path(__file__).parent / "fixtures/acquisition/832885-income-pages5-70-71.pdf"
    ).read_bytes()
    tables = [t for t in parse_pdf(raw).tables if t.title == "合并利润表"]
    assert {tuple(sorted(t.period_labels)) for t in tables} == {(2, 3), (6, 9)}
    for table in tables:
        current = next(col for col, label in table.period_labels.items() if label == "2024年")
        assert str(detect_period_columns(table)[current].period_start) == "2024-01-01"
        if case == "missing":
            table.quality.extraction_parameters.clear()
        elif case == "different_year":
            table.quality.extraction_parameters.update(
                report_period_start="2025-01-01", report_period_end="2025-12-31"
            )
        elif case == "interim":
            table.grid[0][table.grid[0].index("项目")] = "项目 第一季度"
        else:
            table.title = "利润分析"
        assert detect_period_columns(table)[current].period_start is None


def test_strict_lines_is_supplementary_and_keeps_quality_gate():
    pymupdf = pytest.importorskip("pymupdf")
    from app.ingest import parse_pdf

    with pymupdf.open() as document:
        page = document.new_page()
        # A low-density text-only grid must still be rejected by every view.
        for y in (80, 110, 140):
            page.draw_line((40, y), (350, y))
        for x in (40, 240, 350):
            page.draw_line((x, 80), (x, 140))
        for y, label, value in ((100, "Label", "Text"), (130, "Other label", "More text")):
            page.insert_text((50, y), label)
            page.insert_text((250, y), value)
        raw = document.tobytes()
    extracted = extract_pages(raw)
    assert any(
        t.quality.extraction_parameters == {"strategy": "lines_strict"} for t in extracted.tables
    )
    parsed = parse_pdf(raw)
    assert not parsed.tables
    assert any("Label" in (b.text or "") for b in parsed.blocks)


def test_numbered_original_statement_and_glossary_keep_both_revenue_periods():
    from decimal import Decimal

    pytest.importorskip("pymupdf")
    from app.facts.extractor import extract_facts
    from app.ingest import parse_pdf

    raw = (
        Path(__file__).parent / "fixtures/acquisition/002353-income-pages5-110-111.pdf"
    ).read_bytes()
    parsed = parse_pdf(raw)
    candidates, _gaps = extract_facts(parsed.tables, parsed.blocks)
    revenue = [candidate for candidate in candidates if candidate.metric_code == "total_revenue"]
    assert {(str(c.period_end), c.value) for c in revenue} == {
        ("2024-12-31", Decimal("13354918639.62")),
        ("2023-12-31", Decimal("13912093668.10")),
    }
    assert all(
        (c.currency, c.unit, c.scale, c.scope) == ("CNY", "元", 1, "consolidated") for c in revenue
    )
    assert all(c.source_authority == "statement" for c in revenue)
    assert all(c.source_cell is not None for c in revenue)


def test_spaced_number_and_single_unit_glossary_keep_original_revenue():
    from decimal import Decimal

    pytest.importorskip("pymupdf")
    from app.facts.extractor import extract_facts
    from app.ingest import parse_pdf

    raw = (
        Path(__file__).parent / "fixtures/acquisition/002050-income-pages5-90-91.pdf"
    ).read_bytes()
    parsed = parse_pdf(raw)
    candidates, _gaps = extract_facts(parsed.tables, parsed.blocks)
    revenue = [candidate for candidate in candidates if candidate.metric_code == "total_revenue"]
    assert {(str(c.period_end), c.value) for c in revenue} == {
        ("2024-12-31", Decimal("27947164515.93")),
        ("2023-12-31", Decimal("24557802066.59")),
    }
    assert all(
        (c.currency, c.unit, c.scale, c.scope) == ("CNY", "元", 1, "consolidated") for c in revenue
    )
    assert all(c.source_authority == "statement" for c in revenue)
    assert all(c.source_cell is not None for c in revenue)


def test_repeated_unit_prefix_in_original_glossary_keeps_currency():
    from decimal import Decimal

    pytest.importorskip("pymupdf")
    from app.facts.extractor import extract_facts
    from app.ingest import parse_pdf

    raw = (
        Path(__file__).parent / "fixtures/acquisition/002008-income-pages5-77-78.pdf"
    ).read_bytes()
    parsed = parse_pdf(raw)
    candidates, _gaps = extract_facts(parsed.tables, parsed.blocks)
    revenue = [candidate for candidate in candidates if candidate.metric_code == "total_revenue"]
    assert {(str(c.period_end), c.value) for c in revenue} == {
        ("2024-12-31", Decimal("14771215354.04")),
        ("2023-12-31", Decimal("14091101814.42")),
    }
    assert all(
        (c.currency, c.unit, c.scale, c.scope) == ("CNY", "元", 1, "consolidated") for c in revenue
    )
    assert all(c.source_authority == "statement" for c in revenue)
    assert all(c.source_cell is not None for c in revenue)


def test_explicit_presentation_currency_in_original_accounting_policy():
    from decimal import Decimal

    pytest.importorskip("pymupdf")
    from app.facts.extractor import extract_facts
    from app.ingest import parse_pdf

    raw = (
        Path(__file__).parent / "fixtures/acquisition/002236-income-pages147-148-164.pdf"
    ).read_bytes()
    parsed = parse_pdf(raw)
    candidates, _gaps = extract_facts(parsed.tables, parsed.blocks)
    revenue = [candidate for candidate in candidates if candidate.metric_code == "total_revenue"]
    assert {(str(c.period_end), c.value) for c in revenue} == {
        ("2024-12-31", Decimal("32180931827.17")),
        ("2023-12-31", Decimal("32218317636.77")),
    }
    assert all(
        (c.currency, c.unit, c.scale, c.scope) == ("CNY", "元", 1, "consolidated") for c in revenue
    )
    assert all(c.source_authority == "statement" for c in revenue)
    assert all(c.source_cell is not None for c in revenue)
