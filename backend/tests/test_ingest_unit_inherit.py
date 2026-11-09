"""TODO 5.6 单位继承的测试（2026-09-22 实现，规则见决策记录）。

守三件事，缺一件这条能力就会静默退化：

1. **闸门**：正文叙述（`billions of people` / `thousands of parts`）不能当单位声明；
   Apple 的 `(In millions, except number of shares, which are reflected in thousands...)`
   必须判成 million 而不是 thousand（差 1000 倍）。
2. **优先级**：表自有单位永不被覆盖；section 换量级要靠"前一张表自有"往后传。
3. **对齐**：`blocks` 的 TABLE 块与 `tables` 不是 1:1（jd-20f 618/102），
   按 ordinal 对齐，被过滤掉的小表不能让后面的表挂到错误的声明上。
"""

from __future__ import annotations

from typing import Literal

import pytest

from app.ingest.models import BlockData, BlockKind, Extractor, TableData
from app.ingest.normalize import detect_unit_declaration, detect_unit_scale
from app.ingest.parser import parse_html_filing, parse_pdf
from app.ingest.unit_inherit import apply_unit_inheritance


def _table(
    *,
    ordinal: int,
    unit: str | None = None,
    scale: int | None = None,
    rows: int = 3,
    currency: str | None = None,
) -> TableData:
    grid: list[list[str | None]] = [["label", "2025", "2024"]]
    grid += [[f"item {i}", "1,234", "1,100"] for i in range(rows - 1)]
    return TableData(
        grid=grid,
        ordinal=ordinal,
        unit=unit,
        scale=scale,
        currency=currency,
        extractor=Extractor.HTML_TABLE,
    )


def _block(kind: BlockKind, text: str = "", *, order: int = 0) -> BlockData:
    return BlockData(block_type=kind, order_index=order, text=text)


class TestDetectUnitDeclaration:
    """读取端的两道闸门（`normalize.detect_unit_declaration`）。"""

    def test_plain_declaration(self):
        assert detect_unit_declaration("(in millions)") == ("million", 1_000_000, "declaration")

    def test_dollars_in_and_per_are_guides(self):
        assert detect_unit_declaration("dollars in millions")[0] == "million"
        assert detect_unit_declaration("$ in millions of shares")[0] == "million"
        assert detect_unit_declaration("per share in thousands")[0] == "thousand"

    def test_no_unit_word_at_all(self):
        assert detect_unit_declaration("Total revenue and net income") == (None, None, "none")

    def test_empty_and_none(self):
        assert detect_unit_declaration(None) == (None, None, "none")
        assert detect_unit_declaration("") == (None, None, "none")

    def test_apple_eps_multi_unit_sentence_picks_millions(self):
        """闸门 B：Apple 的固定句式里 thousands 出现在 millions 之后，但数字单位是 millions。

        按 `_UNIT_PATTERNS` 的模式表顺序会返回 thousand（差 1000 倍）。
        """
        text = (
            "The following table sets forth ... (In millions, except number of shares, "
            "which are reflected in thousands, and per-share amounts)"
        )
        assert detect_unit_declaration(text) == ("million", 1_000_000, "declaration")

    def test_prose_billions_of_people_is_not_a_declaration(self):
        """闸门 A：真实样本里这句把 jpm 的表误标成 billion。"""
        text = (
            "Microsoft is expanding how billions of people globally access and play video "
            "games on PC, console, mobile, and cloud."
        )
        assert detect_unit_declaration(text)[2] == "prose"

    def test_prose_thousands_of_parts_is_not_a_declaration(self):
        text = (
            "Our products contain thousands of parts purchased globally from hundreds of "
            "suppliers, including single-source direct suppliers"
        )
        assert detect_unit_declaration(text)[2] == "prose"

    def test_prose_still_reports_the_word_it_saw(self):
        """判成 prose 时也要给出看到的单位词：调用方（与将来排查）需要知道它看见了什么。"""
        _label, scale, kind = detect_unit_declaration("how billions of people")
        assert kind == "prose"
        assert scale == 1_000_000_000

    def test_chinese_declaration_is_recognized(self):
        """中文引导词（`单位：` / 币种名）让 A 股段落的继承有入口。

        这一条**尚未在真实 A 股样本上验证**（TODO 5.1 复测时要连它一起复核）——
        测试在这里钉的是意图，不是已验证的行为。
        """
        assert detect_unit_declaration("单位：人民币千元")[0] == "千"
        assert detect_unit_declaration("（单位：人民币百万元）")[0] == "百万"

    def test_chinese_prose_is_rejected(self):
        """中文正文里出现真单位词也不算声明（"数百万元存款"是叙述，不是口径声明）。"""
        assert detect_unit_declaration("公司账面上有数百万元存款")[2] == "prose"
        assert (
            detect_unit_declaration("数百万活跃用户")[2] == "none"
        )  # 数百万不带"元"，本就不是单位词

    def test_detect_unit_scale_keeps_pattern_order_contract(self):
        """两个函数的差别是刻意的：表内 hint 行用 detect_unit_scale（模式表顺序），
        段落继承用 detect_unit_declaration（位置优先 + 句式闸门）。这里把差别钉住，
        免得后人"统一"成一个而不知道另一个的适用面。"""
        sentence = "(In millions, except number of shares, which are reflected in thousands)"
        assert detect_unit_scale(sentence)[0] == "thousand"
        assert detect_unit_declaration(sentence)[0] == "million"


class TestApplyUnitInheritance:
    """阅读顺序上的三级规则。"""

    @pytest.mark.parametrize(
        "text", ["单位：元币种：人民币", "单位:元币种:人民币", "单位： 元币种：人民币"]
    )
    def test_adjacent_currency_field_resets_previous_scale(self, text):
        # Actual public-report page 95 has no space between 元 and 币种.
        table = _table(ordinal=0)
        blocks = [
            _block(BlockKind.PARA, "单位：万元"),
            _block(BlockKind.PARA, text),
            _block(BlockKind.TABLE, order=2),
        ]
        apply_unit_inheritance([table], blocks)
        assert (table.unit, table.scale) == ("元", 1)
        assert table.currency is None  # Currency is intentionally not inherited here.

    @pytest.mark.parametrize("text", ["单位：元器件", "元气", "公司有数百万元存款"])
    def test_adjacent_currency_fix_does_not_turn_prose_into_declaration(self, text):
        assert detect_unit_declaration(text)[2] != "declaration"

    def test_inherits_from_preceding_title_block(self):
        table = _table(ordinal=0)
        blocks = [
            _block(BlockKind.TITLE, "Consolidated Balance Sheets"),
            _block(BlockKind.PARA, "(In millions, except per share amounts)"),
            _block(BlockKind.TABLE, order=2),
        ]
        assert apply_unit_inheritance([table], blocks) == 1
        assert (table.unit, table.scale) == ("million", 1_000_000)

    def test_own_unit_is_never_overridden(self):
        table = _table(ordinal=0, unit="thousand", scale=1_000)
        blocks = [_block(BlockKind.PARA, "(in millions)"), _block(BlockKind.TABLE, order=1)]
        assert apply_unit_inheritance([table], blocks) == 0
        assert (table.unit, table.scale) == ("thousand", 1_000)
        assert table.unit_source == "table"  # 自有的，不是继承的

    def test_inherited_tables_are_marked(self):
        """F-06：被补单位的表打 `inherited`，自有的保持 `table`。

        修复前这个区分是 committer 用 confidence<0.8 反推的 —— 表自有单位 +
        只写年份（月份兜底）的表会被错标成 inherited。
        """
        own = _table(ordinal=0, unit="thousand", scale=1_000)
        filled = _table(ordinal=1)
        blocks = [
            _block(BlockKind.TABLE, order=1),
            _block(BlockKind.PARA, "(in millions)"),
            _block(BlockKind.TABLE, order=2),
        ]
        assert apply_unit_inheritance([own, filled], blocks) == 1
        assert own.unit_source == "table"
        assert filled.unit_source == "inherited"

    def test_unfilled_table_keeps_default_marking(self):
        """拿不到单位的表 unit_source 仍是默认（unit 为 None，候选进 gaps）。"""
        table = _table(ordinal=0)
        blocks = [_block(BlockKind.TITLE, "Notes"), _block(BlockKind.TABLE, order=1)]
        apply_unit_inheritance([table], blocks)
        assert table.unit is None
        assert table.unit_source == "table"

    def test_preceding_table_own_unit_propagates_section_switch(self):
        """jpm 一份申报里 billion ↔ million 切 25 次：换量级的信号必须来自表自己。"""
        first = _table(ordinal=0, unit="billion", scale=1_000_000_000)
        second = _table(ordinal=1)
        blocks = [
            _block(BlockKind.PARA, "(in millions, except where otherwise noted)"),
            _block(BlockKind.TABLE, order=1),
            _block(BlockKind.TABLE, order=2),
        ]
        apply_unit_inheritance([first, second], blocks)
        assert (first.unit, first.scale) == ("billion", 1_000_000_000)
        assert (second.unit, second.scale) == ("billion", 1_000_000_000)

    def test_no_declaration_anywhere_stays_none(self):
        """fail-closed：给不出单位就留着 None，让 P2 触发口径校验。绝不默认 scale=1。"""
        table = _table(ordinal=0)
        blocks = [
            _block(BlockKind.TITLE, "Consolidated Balance Sheets"),
            _block(BlockKind.TABLE, order=1),
        ]
        assert apply_unit_inheritance([table], blocks) == 0
        assert table.unit is None
        assert table.scale is None

    def test_prose_block_is_not_a_source(self):
        table = _table(ordinal=0)
        blocks = [
            _block(BlockKind.PARA, "how billions of people globally access our platform"),
            _block(BlockKind.TABLE, order=1),
        ]
        assert apply_unit_inheritance([table], blocks) == 0
        assert table.unit is None

    def test_currency_is_not_inherited(self):
        """只继承 unit/scale；币种误判后果不同，等单独实测（决策记录 §5）。"""
        table = _table(ordinal=0)
        blocks = [
            _block(BlockKind.PARA, "(in millions of US dollars)"),
            _block(BlockKind.TABLE, order=1),
        ]
        apply_unit_inheritance([table], blocks)
        assert table.unit == "million"
        assert table.currency is None

    def test_header_footer_figure_blocks_are_ignored(self):
        """页眉页脚与图注里的单位字样不能污染整页（这三类不是声明来源）。"""
        table = _table(ordinal=0)
        blocks = [
            _block(BlockKind.HEADER, "in millions of dollars"),
            _block(BlockKind.FOOTER, "in millions of dollars"),
            _block(BlockKind.FIGURE, "in millions of dollars"),
            _block(BlockKind.TABLE, order=3),
        ]
        assert apply_unit_inheritance([table], blocks) == 0
        assert table.unit is None

    def test_filtered_table_does_not_shift_alignment(self):
        """被 MIN_ROWS/MIN_COLS 过滤掉的小表：它的 TABLE 块仍在，但 ordinal 不连续。

        声明刻意放在**孤儿块之后**：按"第 k 块配第 k 张表"对齐时，目标表会被
        提前一个块消费，从而看不到这条声明（两种对齐在别的位置上会给出一致结果，
        只有这一处能把它们区分开 —— 这条测试就是为此设计的）。
        """
        first = _table(ordinal=0)  # 声明之前 → 保持 None
        second = _table(ordinal=2)  # ordinal 1 是被过滤掉的小表
        blocks = [
            _block(BlockKind.TABLE, order=0),  # ordinal 0
            _block(BlockKind.TABLE, order=1),  # 被过滤的小表（ordinal 1）
            _block(BlockKind.PARA, "(in millions)"),  # 声明落在孤儿块之后
            _block(BlockKind.TABLE, order=3),  # ordinal 2
        ]
        apply_unit_inheritance([first, second], blocks)
        assert first.unit is None
        assert (second.unit, second.scale) == ("million", 1_000_000)

    def test_empty_inputs(self):
        assert apply_unit_inheritance([], []) == 0
        table = _table(ordinal=0)
        assert apply_unit_inheritance([table], []) == 0

    def test_idempotent(self):
        table = _table(ordinal=0)
        blocks = [_block(BlockKind.PARA, "(in millions)"), _block(BlockKind.TABLE, order=1)]
        assert apply_unit_inheritance([table], blocks) == 1
        assert apply_unit_inheritance([table], blocks) == 0
        assert (table.unit, table.scale) == ("million", 1_000_000)


class _FakeCell:
    def __init__(self, x0: float, y0: float, x1: float, y1: float) -> None:
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1


class _FakeRow:
    def __init__(self, cells) -> None:
        self.cells = cells


class _FakeTable:
    """pymupdf 的 Table 只被用到 `extract()`、`rows[].cells` 与 `bbox`。

    `bbox` 不能省：`_extract_page_tables` 靠它给 blocks 层发 `BlockKind.TABLE` 块，
    没有它一个 TABLE 块都不发，`apply_unit_inheritance` 的对齐就无从发生
    （这正是"第 k 个 TABLE 块 ↔ ordinal k"这条契约的另一半）。刻意放在页面上方
    单位声明块的**下方**，否则文字块会被当成表格区域内内容而抑制掉。
    """

    bbox = (0, 200, 300, 320)

    def __init__(self, rows: list[list[str]]) -> None:
        self._rows = rows

    def extract(self) -> list[list[str]]:
        return self._rows

    @property
    def rows(self) -> list[object]:
        return [_FakeRow([_FakeCell(0, 0, 10, 10) for _ in row]) for row in self._rows]


class _FakeFinder:
    def __init__(self, count: int) -> None:
        self.tables = [
            _FakeTable([["Total assets", "1,234"], ["Total liabilities", "5,000"]])
        ] * count


class _FakePage:
    class _Rect:
        width = 612.0
        height = 792.0

    def __init__(self, tables_per_strategy: int) -> None:
        self._count = tables_per_strategy
        self.rect = self._Rect()

    def get_text(self, kind: str = "text") -> str | dict | list:
        if kind == "words":
            return []
        if kind == "dict":
            # bbox 刻意放在页眉区（y1 ≤ 8% 页高）**之外**：页眉块不是单位声明的来源，
            # 放进去会测不到继承。字号取 14 会让它落到 PARA（body_size 中位数就是它自己）。
            return {
                "blocks": [
                    {
                        "type": 0,
                        "bbox": [10, 80, 300, 105],
                        "lines": [
                            {
                                "spans": [
                                    {
                                        "text": "CONSOLIDATED BALANCE SHEETS (in millions)",
                                        "size": 14.0,
                                        "flags": 0,
                                    }
                                ]
                            }
                        ],
                    }
                ]
            }
        return "page text"

    def find_tables(self, strategy: str) -> _FakeFinder:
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


class TestWiringInParser:
    """生产路径（HTML 与 PDF）都走到继承。"""

    def test_html_path_inherits_from_paragraph(self):
        html = (
            b"<html><body><h1>Consolidated Balance Sheets</h1>"
            b"<p>All amounts (in millions, except per share data)</p>"
            b"<table><tr><td>Assets</td><td>2025</td></tr>"
            b"<tr><td>Total assets</td><td>1,234</td></tr></table></body></html>"
        )
        result = parse_html_filing(html)
        assert len(result.tables) == 1
        assert (result.tables[0].unit, result.tables[0].scale) == ("million", 1_000_000)

    def test_html_path_apple_sentence_gives_millions_not_thousands(self):
        html = (
            b"<html><body><h1>Earnings per Share</h1>"
            b"<p>(In millions, except number of shares, which are reflected in thousands)</p>"
            b"<table><tr><td>Net income</td><td>2025</td></tr>"
            b"<tr><td>Basic</td><td>1,234</td></tr></table></body></html>"
        )
        result = parse_html_filing(html)
        assert (result.tables[0].unit, result.tables[0].scale) == ("million", 1_000_000)

    def test_html_path_without_declaration_stays_none(self):
        html = (
            b"<html><body><h1>Segment Data</h1>"
            b"<table><tr><td>Region</td><td>Revenue</td></tr>"
            b"<tr><td>Americas</td><td>1,234</td></tr></table></body></html>"
        )
        result = parse_html_filing(html)
        assert result.tables[0].unit is None
        assert result.tables[0].scale is None

    def test_pdf_path_inherits_from_page_text(self, monkeypatch):
        """PDF 的 ordinal 文档级连续、表格区域与表格同一迭代顺序 → 对齐同样成立。"""
        from app.ingest import pdf_demote

        monkeypatch.setattr("app.ingest.pdf_tables._import_pymupdf", lambda: _FakePymupdf)
        monkeypatch.setattr(pdf_demote, "_import_pymupdf", lambda: _FakePymupdf)
        result = parse_pdf(b"%PDF-1.7", filename="stub.pdf")
        assert result.tables
        # 每页 lines/text 两策略各一张表，共 4 张；单位来自页首标题的 (in millions)
        assert [t.unit for t in result.tables] == ["million"] * 4
        assert [t.scale for t in result.tables] == [1_000_000] * 4
