from __future__ import annotations

import hashlib
import sys
from decimal import Decimal
from pathlib import Path

import pymupdf
import pytest

from app.rag.native_statement import Grid, _grid, _ruled_glossary_currency

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.fintrace_native_statement_audit import (
    CoveredStatement,
    ScanFailure,
    scan_statement,
)


def put(page, x, y, value):
    if value:
        font = "china-s" if any(ord(ch) > 127 for ch in value) else "helv"
        page.insert_text((x, y), value, fontname=font, fontsize=10)


def grid(page, top, rows, *, xs=None):
    xs = xs or ((60, 215, 268, 399, 530) if len(rows[0]) == 4 else (60, 250, 390, 530))
    height = 20
    for x in xs:
        page.draw_line((x, top), (x, top + len(rows) * height), width=0.5)
    for i in range(len(rows) + 1):
        y = top + i * height
        page.draw_line((xs[0], y), (xs[-1], y), width=0.5)
    for i, row in enumerate(rows):
        for x, value in zip(xs, row, strict=False):
            put(page, x + 8, top + i * height + 14, value)


def put_split_title(page, *, year=2025, separator=True, x=420):
    put(page, 110, 52, "某某泵业股份有限公司")
    put(page, x, 52, f"{year}年年度报告全文")
    if separator:
        page.draw_line((55, 58), (545, 58), width=0.6)


def put_header_image(page, mode, *, continuation=False):
    put_split_title(page, separator=not continuation or mode != "missing_separator")
    if not continuation and mode == "missing_anchor":
        return
    if continuation and mode == "image_inside_grid":
        box = pymupdf.Rect(260, 100, 290, 111)
    elif continuation and mode == "shifted_image":
        box = pymupdf.Rect(69, 42, 99, 53)
    else:
        box = pymupdf.Rect(65, 42, 95, 53)
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 2, 2), False)
    pixmap.clear_with(100 if continuation and mode == "changed_image" else 35)
    page.insert_image(box, pixmap=pixmap)
    if continuation and mode == "changed_appearance":
        page.draw_rect(pymupdf.Rect(67, 44, 71, 49), color=None, fill=(1, 0, 0))


def native_report(
    mode="ok", *, pagination=None, running_title=None, image_header=None, split_title=None
):
    columns = ["项目", "2025年12月31日", "2024年12月31日"]
    with pymupdf.open() as document:
        first = document.new_page(width=595, height=842)
        put(first, 210, 677, "合并资产负债表")
        put(first, 210, 697, "2025年12月31日")
        put(first, 340, 718, "单位：元 币种：人民币")
        grid(first, 730, [columns, ["流动资产：", "", ""]])
        title = "某某港务（集团）股份有限公司2025年年度报告"
        if running_title and running_title != "no_anchor":
            put(first, 200, 50, title)
        if image_header:
            put_header_image(first, image_header)
        if split_title and split_title != "no_anchor":
            put_split_title(first)
        if mode == "missing_page":
            document.new_page(width=595, height=842)
        continuation = document.new_page(width=595, height=842)
        if image_header:
            put_header_image(continuation, image_header, continuation=True)
        if split_title:
            put_split_title(
                continuation,
                year=2024 if split_title == "other_year" else 2025,
                separator=split_title != "no_separator",
                x=430 if split_title == "shifted" else 420,
            )
            if split_title == "extra_amount":
                put(continuation, 350, 52, "25.00")
        if running_title:
            peer = title.replace("2025", "2024") if running_title == "other_year" else title
            put(
                continuation,
                210 if running_title == "shifted" else 200,
                72 if running_title == "near_grid" else 50,
                peer,
            )
        if mode == "changed_header":
            columns = ["项目", "2026年12月31日", "2025年12月31日"]
        data = [["货币资金", "" if mode == "blank_amount" else "100.00", "90.00"]]
        if mode in {"same_amount_other_cell", "other_amount"}:
            data.append(
                ["货币资金", "100.00" if mode == "same_amount_other_cell" else "101.00", "90.00"]
            )
        if mode != "no_terminal":
            data.append(["负债和所有者权益总计", "800.00", "700.00"])
        if mode == "table_after_terminal":
            data.append(["货币资金", "100.00", "90.00"])
        grid(continuation, 75, [columns, *data])
        if mode == "signature_after_close":
            put(continuation, 70, 195, "公司负责人：李明")
        if mode == "signature_before_grid":
            put(continuation, 70, 62, "公司负责人：李明")
        if mode == "signature_with_amount":
            put(continuation, 70, 195, "公司负责人：李明 100.00")
        if mode == "hidden_unruled_row":
            put(continuation, 70, 190, "货币资金")
            put(continuation, 260, 190, "102.00")
        if mode == "uncovered_word_in_grid_band":
            put(continuation, 540, 108, "200.00")
        if mode == "image_overlap":
            pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 2, 2), False)
            pix.clear_with(35)
            continuation.insert_image(pymupdf.Rect(260, 100, 310, 110), pixmap=pix)
        if mode != "no_boundary":
            put(continuation, 210, 230, "母公司资产负债表")
            grid(
                continuation,
                250,
                [["货币资金", "900.00", "890.00"], ["负债和所有者权益总计", "990.00", "980.00"]],
            )
        if pagination is not None:
            document.new_page(width=595, height=842)
            if pagination.startswith("mirrored"):
                document.new_page(width=595, height=842)
            for index, page in enumerate(document, 1):
                number = index
                x = 525
                y = 794
                if pagination == "center_offset":
                    number = index + 12
                    x = 290
                elif pagination == "nonconsecutive" and index == 3:
                    number = 8
                elif pagination == "missing_peer" and index == 3:
                    continue
                elif pagination == "moved_peer" and index == 3:
                    x = 500
                elif pagination == "inside_grid" and index == 1:
                    x, y = 542, 765
                elif pagination == "near_grid" and index == 1:
                    y = 784
                if pagination.startswith("mirrored"):
                    total = 21 if pagination == "mirrored_wrong_total" and index == 4 else 20
                    text = f"第{number + 7}页共{total}页"
                    x = 65 if index % 2 else 525 - 10 * len(text)
                    if pagination == "mirrored_shift" and index == 4:
                        x -= 8
                    put(page, x, y, text)
                else:
                    put(page, x, y, str(number))
                if pagination == "two_numbers" and index == 1:
                    put(page, 290, y, str(number))
        return document.tobytes()


def scan(data):
    return scan_statement(data, digest=hashlib.sha256(data).hexdigest(), kind="balance_sheet")


@pytest.mark.parametrize("variant", ["verified", "tail_amount", "wrong_closing", "truncated"])
def test_equity_total_label_crosses_pages_but_the_amount_does_not(variant):
    header = ["项目", "2025年12月31日", "2024年12月31日"]
    with pymupdf.open() as document:
        first = document.new_page(width=595, height=842)
        put(first, 210, 675, "合并资产负债表")
        put(first, 210, 695, "2025年12月31日")
        put(first, 340, 720, "单位：元 币种：人民币")
        grid(
            first,
            730,
            [header, ["流动资产：", "", ""], ["所有者权益（或股东权益）合", "100.00", "90.00"]],
        )
        continuation = document.new_page(width=595, height=842)
        closing = "负债和所有者权益（或股东权益）总计" if variant != "wrong_closing" else "负债合计"
        tail = [
            "计" if variant != "truncated" else "",
            "10.00" if variant == "tail_amount" else "",
            "",
        ]
        grid(continuation, 70, [header, tail, [closing, "800.00", "700.00"]])
        put(continuation, 210, 175, "母公司资产负债表")
        result = scan(document.tobytes())
    if variant != "verified":
        assert isinstance(result, ScanFailure)
        assert result.reason == "unproven_split_equity_total"
        return
    assert isinstance(result, CoveredStatement)
    decision = result.inspect(("所有者权益（或股东权益）合计",), 2025)
    assert decision.status == "unique_native_cell"
    assert [(cell.page, cell.yuan) for cell in decision.cells] == [(1, Decimal("100.00"))]
    assert [(region.page_no, region.quote) for region in decision.label_fragments] == [
        (1, "所有者权益（或股东权益）合"),
        (2, "计"),
    ]


@pytest.mark.parametrize(
    ("tail_label", "tail_amount"),
    [
        ("股东权益）总计", ""),
        ("股东权益）合计", ""),
        ("股东权益）总计", "5.00"),
    ],
)
def test_split_terminal_balance_label_proves_signature_position(tail_label, tail_amount):
    with pymupdf.open() as document:
        first = document.new_page(width=595, height=842)
        put(first, 210, 675, "合并资产负债表")
        put(first, 210, 695, "2025年12月31日")
        put(first, 340, 720, "单位：元 币种：人民币")
        grid(
            first,
            730,
            [
                ["项目", "2025年12月31日", "2024年12月31日"],
                ["流动资产：", "", ""],
                ["负债和所有者权益（或", "800.00", "700.00"],
            ],
        )
        second = document.new_page(width=595, height=842)
        grid(second, 76, [[tail_label, tail_amount, ""]])
        put(second, 65, 114, "公司负责人：李明")
        put(second, 210, 143, "母公司资产负债表")
        result = scan(document.tobytes())
    if tail_amount or tail_label.endswith("合计"):
        assert isinstance(result, ScanFailure)
        return
    assert isinstance(result, CoveredStatement)
    decision = result.inspect(["负债和所有者权益（或股东权益）总计"], 2025)
    assert [(cell.page, cell.yuan) for cell in decision.cells] == [(1, Decimal("800.00"))]
    assert [fragment.page_no for fragment in decision.label_fragments] == [1, 2]


def test_parenthesized_running_title_has_a_matching_heading_page_witness():
    result = scan(native_report(running_title="matching"))
    assert isinstance(result, CoveredStatement)
    assert [r.page_no for r in result.running_title_witnesses] == [1, 2]
    assert result.inspect(("货币资金",), 2025).status == "unique_native_cell"


def test_text_only_split_title_is_proven_by_repeated_header_and_separator():
    result = scan(native_report(split_title="matching"))
    assert isinstance(result, CoveredStatement)
    assert [w.title[0].page_no for w in result.separated_title_witnesses] == [1, 2]
    assert result.inspect(("货币资金",), 2025).status == "unique_native_cell"


@pytest.mark.parametrize(
    "split_title", ["no_anchor", "no_separator", "other_year", "shifted", "extra_amount"]
)
def test_unproven_split_title_remains_outside_statement_content(split_title):
    result = scan(native_report(split_title=split_title))
    assert isinstance(result, ScanFailure)
    assert result.reason == "uncovered_native_text_between_boundaries"


def test_split_running_title_and_separator_corroborate_repeated_header_image():
    result = scan(native_report(image_header="matching"))
    assert isinstance(result, CoveredStatement)
    first, continuation = result.image_header_witnesses
    assert (first.page, continuation.page) == (1, 2)
    assert first.rendered_sha256 == continuation.rendered_sha256
    assert result.inspect(("货币资金",), 2025).status == "unique_native_cell"


@pytest.mark.parametrize(
    "image_header",
    [
        "missing_anchor",
        "missing_separator",
        "image_inside_grid",
        "shifted_image",
        "changed_image",
        "changed_appearance",
    ],
)
def test_unproven_or_in_grid_image_keeps_the_scan_incomplete(image_header):
    result = scan(native_report(image_header=image_header))
    assert isinstance(result, ScanFailure)
    assert result.reason == "image_intersects_statement"


@pytest.mark.parametrize("running_title", ["no_anchor", "other_year", "shifted", "near_grid"])
def test_unproven_parenthesized_running_title_keeps_the_scan_incomplete(running_title):
    result = scan(native_report(running_title=running_title))
    assert isinstance(result, ScanFailure)
    assert result.reason == "uncovered_native_text_between_boundaries"


def test_matching_running_title_does_not_hide_other_native_text():
    result = scan(native_report("hidden_unruled_row", running_title="matching"))
    assert isinstance(result, ScanFailure)
    assert result.reason == "uncovered_native_text_between_boundaries"
    assert result.native_quote in {"货币资金", "102.00"}


def balance_with_note_and_glossary(
    note_header, *, heading="释义", entry="元/万元 指 人民币元/万元", units="万元", conflict=None
):
    with pymupdf.open() as document:
        glossary = document.new_page()
        put(glossary, 60, 75, heading)
        put(glossary, 60, 100, entry)
        if conflict:
            put(glossary, 60, 125, conflict)
        statement = document.new_page()
        put(statement, 210, 75, "合并资产负债表")
        put(statement, 210, 95, "2025年12月31日")
        put(statement, 360, 115, f"单位：{units}")
        grid(
            statement,
            130,
            [
                ["项目", note_header, "2025年12月31日", "2024年12月31日"],
                ["货币资金", "7", "100.00", "90.00"],
                ["负债和所有者权益总计", "", "800.00", "700.00"],
            ],
        )
        put(statement, 210, 230, "母公司资产负债表")
        return document.tobytes()


@pytest.mark.parametrize("note_header", ["附注", "附注七", "注"])
def test_note_header_does_not_supply_an_amount_and_glossary_does_not_set_scale(note_header):
    result = scan(balance_with_note_and_glossary(note_header))
    assert isinstance(result, CoveredStatement)
    assert result.currency_witness.page_no == 1
    assert result.scale == 10_000
    outcome = result.inspect(("货币资金",), 2025)
    assert outcome.status == "unique_native_cell"
    (cell,) = outcome.cells
    assert (cell.page, cell.raw, cell.yuan) == (2, "100.00", Decimal("1000000"))


def test_unrelated_extra_header_fails_closed():
    assert scan(balance_with_note_and_glossary("金额")).reason == "missing_or_unsupported_header"


@pytest.mark.parametrize(
    "options",
    [
        {"heading": "其他说明"},
        {"entry": "元/万元 指 人民币元/美元万元"},
        {"units": "千元"},
        {"conflict": "元/万元 指 美元元/万元"},
        {"conflict": "本财务报表的列报货币为美元"},
    ],
)
def test_slash_glossary_requires_matching_units_and_unambiguous_cny(options):
    result = scan(balance_with_note_and_glossary("附注七", **options))
    assert isinstance(result, ScanFailure)
    assert result.reason == "missing_cny_witness"


def test_complete_native_grid_binds_columns_and_stops_before_parent():
    result = scan(native_report())
    assert isinstance(result, CoveredStatement)
    assert (result.heading.page_no, result.closing_page, result.next_boundary.page_no) == (1, 2, 2)
    assert result.grid_pages == (1, 2)
    assert result.years == (2025, 2024)
    decision = result.inspect(["货币资金"], 2025)
    assert decision.status == "unique_native_cell"
    (evidence,) = decision.cells
    assert (evidence.page, evidence.raw, evidence.yuan) == (2, "100.00", Decimal("100.00"))
    assert result.inspect(["货币资金"], 2024).cells[0].yuan == Decimal("90.00")
    assert result.inspect(["货币资金"], 2023).status == "period_outside_columns"


@pytest.mark.parametrize(
    ("mode", "status"),
    [
        ("same_amount_other_cell", "multiple_source_rows"),
        ("other_amount", "conflicting_amounts"),
        ("blank_amount", "amount_unresolved"),
    ],
)
def test_multiple_physical_rows_and_blank_are_never_unique(mode, status):
    result = scan(native_report(mode))
    assert isinstance(result, CoveredStatement)
    decision = result.inspect(["货币资金"], 2025)
    assert decision.status == status
    if mode == "same_amount_other_cell":
        assert len({c.yuan for c in decision.cells}) == 1
        assert len({c.bbox for c in decision.cells}) == 2


@pytest.mark.parametrize(
    ("mode", "reason"),
    [
        ("missing_page", "missing_or_rotated_page"),
        ("changed_header", "period_header_changed"),
        ("no_terminal", "missing_repeated_or_nonterminal_closing"),
        ("no_boundary", "missing_or_ambiguous_boundary"),
        ("table_after_terminal", "missing_repeated_or_nonterminal_closing"),
        ("hidden_unruled_row", "uncovered_native_text_between_boundaries"),
        ("signature_before_grid", "uncovered_native_text_between_boundaries"),
        ("signature_with_amount", "uncovered_native_text_between_boundaries"),
        ("uncovered_word_in_grid_band", "uncovered_native_word_in_table_band"),
        ("image_overlap", "image_intersects_statement"),
    ],
)
def test_incomplete_statement_fails_closed(mode, reason):
    result = scan(native_report(mode))
    assert isinstance(result, ScanFailure)
    assert result.reason == reason


def test_wrong_version_is_refused_before_pdf_scan():
    result = scan_statement(native_report(), digest="0" * 64, kind="balance_sheet")
    assert result == ScanFailure("source_digest_mismatch")


@pytest.mark.parametrize(
    ("pagination", "numbered"),
    [
        ("right", ["1", "2", "3"]),
        ("center_offset", ["13", "14", "15"]),
        ("mirrored", [f"第{i}页共20页" for i in range(8, 12)]),
    ],
)
def test_isolated_footer_is_trusted_only_with_consecutive_original_pages(pagination, numbered):
    result = scan(native_report(pagination=pagination))
    assert isinstance(result, CoveredStatement)
    assert [[line.quote for line in proof] for proof in result.footer_witnesses] == [numbered]
    assert result.inspect(["货币资金"], 2025).status == "unique_native_cell"


@pytest.mark.parametrize(
    "pagination",
    [
        "nonconsecutive",
        "missing_peer",
        "moved_peer",
        "two_numbers",
        "near_grid",
        "mirrored_shift",
        "mirrored_wrong_total",
    ],
)
def test_footer_like_number_is_not_ignored_without_physical_proof(pagination):
    result = scan(native_report(pagination=pagination))
    assert isinstance(result, ScanFailure)
    assert result.reason == "uncovered_native_text_between_boundaries"


def test_number_inside_ruled_amount_row_is_not_a_footer():
    result = scan(native_report(pagination="inside_grid"))
    assert isinstance(result, ScanFailure)
    assert result.reason == "uncovered_native_word_in_table_band"


def test_complete_signature_is_only_excluded_after_the_closed_grid():
    result = scan(native_report("signature_after_close"))
    assert isinstance(result, CoveredStatement)
    assert result.rows[-1].label == "负债和所有者权益总计"


@pytest.mark.parametrize("note", ["（六十八）", "（金额）"])
def test_native_word_can_span_only_the_label_and_verified_note_reference(note):
    with pymupdf.open() as document:
        page = document.new_page(width=595, height=842)
        grid(page, 70, [["项目", "附注", "2025年度", "2024年度"], ["", "", "100.00", "90.00"]])
        put(page, 195, 103, f"收益{note}")
        result = _grid(page, 0, page.rect.height)
    if note == "（金额）":
        assert isinstance(result, ScanFailure)
        assert result.reason == "grid_text_differs_from_native_words"
        return
    assert isinstance(result, Grid)
    assert result.rows[1].texts == ("收益", "(六十八)", "100.00", "90.00")
    assert len(result.rows[1].tokens[-2]) == 1


@pytest.mark.parametrize("variant", ["valid", "wrong_currency", "unanchored"])
def test_report_currency_requires_a_ruled_glossary_and_local_cells(variant):
    with pymupdf.open() as document:
        first = document.new_page(width=595, height=842)
        header = ["释义项", "指", "释义内容"] if variant != "unanchored" else ["定义", "指", "含义"]
        xs = (60, 190, 230, 570)
        grid(first, 730, [header, ["报告期", "指", "2025年度"]], xs=xs)
        second = document.new_page(width=595, height=842)
        unit = "外币" if variant == "wrong_currency" else "人民币"
        grid(
            second,
            75,
            [
                ["元、万元、亿元", "指", f"若无特别说明，均以{unit}为度量货币"],
            ],
            xs=xs,
        )
        document.new_page()
        result = _ruled_glossary_currency(document, 3)
    if variant != "valid":
        assert result is None
        return
    assert result is not None and result.page_no == 2
    assert result.quote == "元、万元、亿元\n指\n若无特别说明，均以人民币为度量货币"


_COMMON_CONTROL_HEAD = "本期发生同一控制下企业合并的，被合并方在合并前实现的净利润为："
_COMMON_CONTROL_TAIL = "上期被合并方实现的净利润为："


def income_with_note(mode):
    with pymupdf.open() as document:
        page = document.new_page(width=595, height=842)
        put(page, 210, 80, "合并利润表")
        put(page, 250, 100, "2025年1—12月")
        put(page, 340, 119, "单位：元 币种：人民币")
        last_row = "每股收益" if mode == "open_grid" else "（二）稀释每股收益"
        grid(
            page,
            132,
            [
                ["项目", "2025年度", "2024年度"],
                ["营业收入", "250.00", "225.00"],
                ["净利润", "100.00", "90.00"],
                [last_row, "1.00", "0.90"],
            ],
        )
        note_y = 200 if mode == "inside_grid" else 234 if mode != "detached_note" else 280
        if mode == "blank_note":
            first_amount, second_amount = "", ""
        else:
            first_amount, second_amount = "1,235.00", "-35.00"
        put(page, 62, note_y, f"{_COMMON_CONTROL_HEAD}{first_amount}元，")
        tail_offset = (
            22 if mode in {"spaced_note", "touching_signature", "same_line_signature"} else 14
        )
        if mode != "truncated_note":
            tail = f"{_COMMON_CONTROL_TAIL}{second_amount}元。"
            if mode == "extra_text":
                tail += " 净利润：100.00"
            put(page, 62, note_y + tail_offset, tail)
        if mode in {"touching_signature", "same_line_signature"}:
            put(
                page,
                330,
                note_y + tail_offset + (11 if mode == "touching_signature" else 0),
                "公司负责人：李明",
            )
        if mode == "side_amount":
            put(page, 470, note_y + 14, "100.00")
        if mode == "extra_amount_row":
            put(page, 62, note_y + 38, "净利润")
            put(page, 330, note_y + 38, "100.00")
        if mode == "next_page_boundary":
            page = document.new_page(width=595, height=842)
            put(page, 200, 95, "母公司利润表")
        else:
            title = "母公司现金流量表" if mode == "wrong_boundary" else "母公司利润表"
            put(page, 200, 350, title)
        return document.tobytes()


def scan_income(data):
    return scan_statement(data, digest=hashlib.sha256(data).hexdigest(), kind="income_statement")


@pytest.mark.parametrize(
    "mode",
    ["signed_amount_note", "blank_note", "next_page_boundary", "spaced_note", "touching_signature"],
)
def test_common_control_note_after_terminal_income_row_is_not_an_amount_candidate(mode):
    result = scan_income(income_with_note(mode))
    assert isinstance(result, CoveredStatement)
    assert len(result.common_control_note) == 2
    assert result.rows[-1].label.endswith("稀释每股收益")
    assert len(result.rows) == 3
    decision = result.inspect(["净利润"], 2025)
    assert decision.status == "unique_native_cell"
    assert decision.cells[0].yuan == Decimal("100.00")


@pytest.mark.parametrize(
    "mode",
    [
        "open_grid",
        "inside_grid",
        "detached_note",
        "truncated_note",
        "extra_text",
        "extra_amount_row",
        "side_amount",
        "same_line_signature",
        "wrong_boundary",
    ],
)
def test_common_control_words_do_not_authorize_an_incomplete_or_ambiguous_scan(mode):
    result = scan_income(income_with_note(mode))
    assert isinstance(result, ScanFailure), mode


@pytest.mark.parametrize(
    ("declaration", "status"),
    [
        ("报告期，本报告期，本期\n指\n2025年1月1日至2025年12月31\n日，2025年度", "pass"),
        ("报告期、本报告期\n指\n2025年1月1日--2025年12月31日", "pass"),
        ("报告期、本报告期\n指\n2025年1月1日—2025年12月31日", "pass"),
        ("报告期、本报告期\n指\n2024年1月1日至2024年12月31日", "unproven_calendar_columns"),
        ("报告期指2025年度", "unproven_calendar_columns"),
        ("公告日\n指\n2025年1月1日至2025年12月31日", "unproven_calendar_columns"),
        (
            "报告期、本报告期\n指\n2025年4月1日至2025年12月31日",
            "unproven_report_period_declaration",
        ),
        (
            "报告期、本报告期\n指\n2025年1月1日至2026年12月31日",
            "unproven_report_period_declaration",
        ),
        (
            "报告期、本报告期\n指\n2025年1月1日至2025年12月31日，2024年度",
            "unproven_report_period_declaration",
        ),
    ],
)
def test_only_full_year_report_declaration_can_supply_a_missing_caption(declaration, status):
    result = scan_income(income_with_glossary(declaration))
    if status == "pass":
        assert isinstance(result, CoveredStatement)
        assert result.years == (2025, 2024)
        assert result.period_witness.quote.startswith("报告期")
        assert result.period_witness.page_no == 1
        assert result.inspect(["净利润"], 2023).status == "period_outside_columns"
    else:
        assert isinstance(result, ScanFailure)
        assert result.reason == status


def income_with_glossary(
    declaration="",
    *,
    conflicting=False,
    local_caption=False,
    local_caption_y=100,
    glossary_rows=None,
    ruled=True,
    glossary_title="释义",
):
    with pymupdf.open() as document:
        page = document.new_page(width=595, height=842)
        if glossary_rows is None:
            page.insert_text((65, 73), declaration, fontname="china-s", fontsize=10)
        else:
            put(page, 65, 70, glossary_title)
            edges = (58, 136, 157, 500)
            if ruled:
                for x in edges:
                    page.draw_line((x, 100), (x, 100 + 14.5 * len(glossary_rows)), width=0.5)
                for i in range(len(glossary_rows) + 1):
                    y = 100 + 14.5 * i
                    page.draw_line((edges[0], y), (edges[-1], y), width=0.5)
            for i, row in enumerate(glossary_rows):
                for x, value in zip((63, 141, 162), row, strict=True):
                    put(page, x, 111 + 14.5 * i, value)
        if conflicting:
            put(page, 65, 170, "报告期、本报告期指2024年1月1日—2024年12月31日")
        page = document.new_page(width=595, height=842)
        put(page, 210, 80, "合并利润表")
        if local_caption:
            put(page, 250, local_caption_y, "2025年1—12月")
        put(page, 340, 119, "单位：元 币种：人民币")
        grid(
            page,
            132,
            [
                ["项目", "2025年度", "2024年度"],
                ["营业收入", "250.00", "225.00"],
                ["净利润", "100.00", "90.00"],
                ["（二）稀释每股收益", "1.00", "0.90"],
            ],
        )
        put(page, 210, 350, "母公司利润表")
        return document.tobytes()


def test_year_only_glossary_does_not_override_explicit_local_caption():
    result = scan_income(income_with_glossary("报告期指2025年度", local_caption=True))
    assert isinstance(result, CoveredStatement)
    assert result.period_witness.page_no == 2


def test_native_calendar_caption_with_slight_heading_overlap_is_preserved():
    result = scan_income(
        income_with_glossary("报告期指2025年度", local_caption=True, local_caption_y=91)
    )
    assert isinstance(result, CoveredStatement)
    assert result.period_witness.quote == "2025年1—12月"
    assert result.period_witness.bbox[1] < result.heading.bbox[3]
    assert result.period_report_title_witness is None


_GROUP_CALENDAR_POLICY = "本集团会计年度自公历1月1日起至12月31日止。"


def income_with_calendar_policy(
    *,
    cover="2025年年度报告",
    cover_image=False,
    front_title="",
    policies=(_GROUP_CALENDAR_POLICY,),
    subsection="2、会计期间",
    report_period_label="",
    headers=("2025年度", "2024年度"),
):
    with pymupdf.open() as document:
        page = document.new_page(width=595, height=842)
        put(page, 210, 250, cover)
        put(page, 80, 310, report_period_label)
        if cover_image:
            image = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 2, 2), False)
            image.clear_with(200)
            page.insert_image(pymupdf.Rect(0, 0, 595, 842), pixmap=image)
        if front_title:
            page = document.new_page(width=595, height=842)
            put(page, 210, 80, front_title)
        page = document.new_page(width=595, height=842)
        put(page, 210, 80, "合并利润表")
        put(page, 340, 119, "单位：元 币种：人民币")
        grid(
            page,
            132,
            [
                ["项目", *headers],
                ["营业收入", "250.00", "225.00"],
                ["净利润", "100.00", "90.00"],
                ["（二）稀释每股收益", "1.00", "0.90"],
            ],
        )
        put(page, 210, 350, "母公司利润表")
        page = document.new_page(width=595, height=842)
        put(page, 60, 80, "五、重要会计政策及会计估计")
        put(page, 60, 105, subsection)
        for index, policy in enumerate(policies):
            put(page, 75, 130 + index * 25, policy)
        return document.tobytes()


@pytest.mark.parametrize(
    "policy",
    [_GROUP_CALENDAR_POLICY, "本集团会计年度采用公历年度，即每年自1月1日起至12月31日止。"],
)
def test_annual_columns_bind_cover_to_group_calendar_policy(policy):
    result = scan_income(income_with_calendar_policy(policies=(policy,)))
    assert isinstance(result, CoveredStatement)
    assert result.period_witness.quote == policy
    assert result.period_witness.page_no == 3
    assert result.period_report_title_witness.quote == "2025年年度报告"
    assert result.period_report_title_witness.page_no == 1
    assert result.inspect(["净利润"], 2025).cells[0].yuan == Decimal("100.00")
    assert result.inspect(["净利润"], 2024).cells[0].yuan == Decimal("90.00")
    assert result.inspect(["净利润"], 2023).status == "period_outside_columns"


@pytest.mark.parametrize(
    "options",
    [
        {"cover": ""},
        {"cover": "2024年年度报告"},
        {"cover_image": True},
        {"front_title": "2024年年度报告"},
        {"subsection": "2、营业周期"},
        {"policies": ("本公司会计年度自公历1月1日起至12月31日止。",)},
        {"policies": ("本集团会计年度自公历4月1日起至次年3月31日止。",)},
        {"policies": (_GROUP_CALENDAR_POLICY, "本集团会计年度自公历4月1日起至次年3月31日止。")},
        {"report_period_label": "报告期指2024年度"},
        {"headers": ("2025年度", "2023年度")},
        {"headers": ("2024年度", "2025年度")},
    ],
)
def test_calendar_policy_fallback_rejects_mismatched_or_unproven_years(options):
    result = scan_income(income_with_calendar_policy(**options))
    assert isinstance(result, ScanFailure)
    assert result.reason == "unproven_calendar_columns"


def test_title_behind_cover_image_cannot_override_visible_front_matter():
    result = scan_income(
        income_with_calendar_policy(
            cover="2024年年度报告", cover_image=True, front_title="2025年年度报告"
        )
    )
    assert isinstance(result, CoveredStatement)
    assert result.period_report_title_witness.page_no == 2
    assert result.period_report_title_witness.quote == "2025年年度报告"


def test_conflicting_full_year_declarations_fail_closed():
    result = scan_income(
        income_with_glossary("报告期、本报告期指2025年1月1日—2025年12月31日", conflicting=True)
    )
    assert result == ScanFailure("conflicting_report_period_declarations")


_FULL_PERIOD_ROW = ("报告期", "指", "2025 年1 月1 日至2025 年12 月31 日")
_PERIOD_END_ROW = ("报告期末", "指", "2025 年12 月31 日")
_OTHER_GLOSSARY_ROW = ("公司", "指", "某公司")


@pytest.mark.parametrize("period_first", [True, False])
def test_ruled_glossary_recovers_only_the_period_row_from_a_merged_block(period_first):
    rows = (
        [_FULL_PERIOD_ROW, _PERIOD_END_ROW, _OTHER_GLOSSARY_ROW]
        if period_first
        else [_OTHER_GLOSSARY_ROW, _FULL_PERIOD_ROW, _PERIOD_END_ROW]
    )
    data = income_with_glossary(glossary_rows=rows)
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        assert any(
            "报告期\n" in block[4] and "报告期末\n" in block[4]
            for block in doc[0].get_text("blocks")
        )
    result = scan_income(data)
    assert isinstance(result, CoveredStatement)
    assert result.period_witness.quote.splitlines() == list(_FULL_PERIOD_ROW)
    assert result.period_witness.bbox[3] - result.period_witness.bbox[1] < 14.5


@pytest.mark.parametrize(
    ("period_row", "adjacent_row", "ruled", "title", "reason"),
    [
        (_FULL_PERIOD_ROW, _PERIOD_END_ROW, False, "释义", "unproven_report_period_declaration"),
        (_FULL_PERIOD_ROW, _PERIOD_END_ROW, True, "一般说明", "unproven_report_period_declaration"),
        (
            ("报告期", "指", "2025年1月1日至"),
            _PERIOD_END_ROW,
            True,
            "释义",
            "unproven_report_period_declaration",
        ),
        (
            ("报告期", "指", "2025年1月1日至2025年12月31日除外"),
            _PERIOD_END_ROW,
            True,
            "释义",
            "unproven_report_period_declaration",
        ),
        (
            _FULL_PERIOD_ROW,
            ("报告期", "指", "2024年1月1日至2024年12月31日"),
            True,
            "释义",
            "conflicting_report_period_declarations",
        ),
    ],
)
def test_merged_glossary_keeps_missing_boundaries_and_conflicting_dates_fail_closed(
    period_row, adjacent_row, ruled, title, reason
):
    result = scan_income(
        income_with_glossary(
            glossary_rows=[period_row, adjacent_row, _OTHER_GLOSSARY_ROW],
            ruled=ruled,
            glossary_title=title,
        )
    )
    assert isinstance(result, ScanFailure)
    assert result.reason == reason


def test_unruled_later_mention_does_not_displace_a_native_statement_caption():
    result = scan_income(
        income_with_glossary(
            glossary_rows=[
                _OTHER_GLOSSARY_ROW,
                ("报告期", "指", "2025年1月1日至"),
                _PERIOD_END_ROW,
            ],
            ruled=False,
            local_caption=True,
        )
    )
    assert isinstance(result, CoveredStatement)
    assert result.period_witness.page_no == 2


def income_with_clipped_signature(mode):
    with pymupdf.open() as document:
        page = document.new_page(width=595, height=842)
        put(page, 210, 80, "合并利润表")
        put(page, 250, 100, "2025年1—12月")
        put(page, 340, 119, "单位：元 币种：人民币")
        grid(
            page,
            132,
            [
                ["项目", "2025年度", "2024年度"],
                ["营业收入", "250.00", "225.00"],
                ["净利润", "100.00", "90.00"],
                ["（二）稀释每股收益", "1.00", "0.90"],
            ],
        )
        put(page, 64, 229, "司负责人：李明")
        put(page, 212, 229, "主管会计工作负责人：王红")
        if mode != "missing_role":
            put(page, 378, 229, "会计机构负责人：张青")
        if mode == "extra_number":
            put(page, 326, 229, "100.00")
        put(page, 210, 263, "母公司利润表")
        page = document.new_page(width=595, height=842)
        if mode == "peer_after_boundary":
            put(page, 215, 100, "合并现金流量表")
        if mode != "no_peer":
            put(page, 64, 147, "公司负责人：" + ("李强" if mode == "wrong_name" else "李明"))
            put(page, 212, 147, "主管会计工作负责人：王红")
            put(page, 378, 147, "会计机构负责人：张青")
        return document.tobytes()


def test_clipped_signature_requires_original_confirmation_and_keeps_text_unchanged():
    result = scan_income(income_with_clipped_signature("ok"))
    assert isinstance(result, CoveredStatement)
    assert [w.page_no for w in result.clipped_signature_witnesses] == [1, 1, 1, 2, 2, 2]
    assert result.clipped_signature_witnesses[0].quote == "司负责人：李明"
    assert result.inspect(["净利润"], 2025).cells[0].yuan == Decimal("100.00")


@pytest.mark.parametrize(
    "mode", ["missing_role", "no_peer", "wrong_name", "peer_after_boundary", "extra_number"]
)
def test_clipped_signature_is_not_a_generic_ignore_rule(mode):
    result = scan_income(income_with_clipped_signature(mode))
    assert isinstance(result, ScanFailure)
    assert result.reason == "uncovered_native_text_between_boundaries"
