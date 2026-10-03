"""PDF 回退路径的测试（用假 page 对象，不依赖 pymupdf 与真实 PDF 文件）。

守一条**契约型**规则：`TableData.ordinal` 是"该表在**源文档**中的序号"。
它曾经在 PDF 路径上按页重置（`ordinal = 0` 写在页循环里），于是"第 3 张表"
在整份文档里会指向多个位置 —— 而它是无坐标源做引用高亮的寻址键，
重复即失效。HTML 路径一直是文档级序号，两条路径必须一致。
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import ClassVar, Literal

import pytest

from app.ingest.models import BBox, Extractor, TableData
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
        return _FakeFinder(self._count)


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
