from __future__ import annotations

import hashlib
import sys
from collections import OrderedDict
from decimal import Decimal
from pathlib import Path

import pymupdf
import pytest

from app.ingest.pdf_context import pdf_glossary_defines_cny
from app.rag import native_statement
from app.rag.native_statement import (
    Grid,
    _cell_quote_box,
    _GlyphQuotes,
    _grid,
    _ruled_glossary_currency,
)
from app.rag.original_pdf import read_pdf_boxes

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
                x={"shifted": 430, "slight_shift": 420.3}.get(split_title, 420),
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


@pytest.mark.parametrize(
    "variant",
    [
        "verified",
        "wrong_opening_year",
        "restated",
        "missing_restatement",
        "missing_policy",
        "adjusted",
        "adjusted_continuation",
        "different_continuation_grid",
        "opening_adjustment_disclosure",
    ],
)
def test_explicit_opening_date_requires_no_restatement_and_zero_policy_effect(variant):
    with pymupdf.open() as document:
        summary = document.new_page(width=595, height=842)
        if variant != "missing_restatement":
            put(summary, 60, 150, "公司是否需追溯调整或重述以前年度会计数据")
            put(summary, 60, 168, "√是 □否" if variant == "restated" else "□是 √否")
        statement = document.new_page(width=595, height=842)
        put(statement, 210, 80, "合并资产负债表")
        put(statement, 210, 100, "2025年12月31日")
        put(statement, 340, 120, "单位：元 币种：人民币")
        opening = "2024年1月1日" if variant == "wrong_opening_year" else "2025年1月1日"
        grid(
            statement,
            147,
            [
                ["项目", "2025年12月31日", opening],
                ["流动资产：", "", ""],
                ["货币资金", "100.00", "90.00"],
                ["负债和所有者权益总计", "800.00", "700.00"],
            ],
        )
        put(statement, 210, 248, "母公司资产负债表")
        if variant != "missing_policy":
            notes = document.new_page(width=595, height=842)
            put(notes, 60, 650, "（1）重要会计政策变更")
            if variant == "opening_adjustment_disclosure":
                put(notes, 60, 180, "首次执行新会计准则调整当年年初财务报表相关项目")
            columns = ["会计政策变更的内容和原因", "受重要影响的报表项目名称", "影响金额"]
            affected = ["资产总计", "1.00"] if variant == "adjusted" else ["无", "0.00"]
            grid(notes, 670, [columns, ["会计政策说明", *affected]], xs=(55, 233, 431, 546))
            continuation = document.new_page(width=595, height=842)
            effect = ["资产总计", "1.00"] if variant == "adjusted_continuation" else ["", ""]
            divider = 242 if variant == "different_continuation_grid" else 233
            edges = (55, divider, 431, 546)
            grid(continuation, 70, [columns, ["会计政策说明（续）", *effect]], xs=edges)
            grid(continuation, 210, [["税种", "计税依据", "税率"], ["增值税", "销售额", "13%"]])
        result = scan(document.tobytes())
    if variant != "verified":
        if variant == "wrong_opening_year":
            assert result == ScanFailure("unproven_opening_balance_equivalence", 2)
        else:
            assert isinstance(result, CoveredStatement)
            assert result.inspect(("货币资金",), 2025).cells[0].yuan == Decimal("100.00")
            prior = result.inspect(("货币资金",), 2024)
            assert prior.status == "unproven_opening_balance_equivalence" and not prior.cells
        return
    assert isinstance(result, CoveredStatement)
    assert result.headers == ("2025年12月31日", "2025年1月1日")
    assert [region.page_no for region in result.opening_balance_witnesses] == [2, 1, 1, 3, 4]
    assert result.inspect(("货币资金",), 2025).cells[0].yuan == Decimal("100.00")
    assert result.inspect(("货币资金",), 2024).cells[0].yuan == Decimal("90.00")


@pytest.mark.parametrize("variant", ["no_change", "applies", "other_year", "conflicting_text"])
def test_explicit_opening_date_checks_each_disclosed_applicability_choice(variant):
    with pymupdf.open() as document:
        summary = document.new_page()
        put(summary, 60, 83, "公司是否需追溯调整或重述以前年度会计数据")
        put(summary, 60, 101, "□是 √否")
        statement = document.new_page()
        put(statement, 210, 80, "合并资产负债表")
        put(statement, 210, 100, "2025年12月31日")
        put(statement, 340, 120, "单位：元 币种：人民币")
        grid(
            statement,
            145,
            [
                ["项目", "2025年12月31日", "2025年1月1日"],
                ["货币资金", "100.00", "90.00"],
                ["负债和所有者权益总计", "800.00", "700.00"],
            ],
        )
        put(statement, 210, 240, "母公司资产负债表")
        notes = document.new_page()
        year = 2024 if variant == "other_year" else 2025
        answer = "√适用 □不适用" if variant == "applies" else "□适用 √不适用"
        entries = (
            "29、重要会计政策和会计估计变更",
            "（1）重要会计政策变更",
            "□适用 √不适用",
            "（2）重要会计估计变更",
            "□适用 √不适用",
            f"（3）{year}年起首次执行新会计准则调整首次执行当年年初财务报表相关项目情况",
            answer,
        )
        for index, text in enumerate(entries):
            put(notes, 60, 70 + index * 24, text)
        if variant == "conflicting_text":
            put(notes, 60, 235, "调整期初未分配利润100.00元")
        put(notes, 60, 256, "六、税项")
        result = scan(document.tobytes())
    if variant == "no_change":
        assert isinstance(result, CoveredStatement)
        assert len(result.opening_balance_witnesses) == 10
        assert result.inspect(("货币资金",), 2024).cells[0].yuan == Decimal("90.00")
    else:
        assert isinstance(result, CoveredStatement)
        assert result.inspect(("货币资金",), 2025).cells[0].yuan == Decimal("100.00")
        assert result.inspect(("货币资金",), 2024).status == "unproven_opening_balance_equivalence"


@pytest.mark.parametrize(
    "variant", ["reconciled", "different_year", "policy_amount", "offsetting_changes", "late_note"]
)
def test_declarative_no_restatement_needs_a_clean_consolidated_equity_bridge(variant):
    with pymupdf.open() as doc:
        summary = doc.new_page()
        put(summary, 60, 70, "六、主要会计数据和财务指标")
        put(summary, 60, 90, "公司未因会计政策变更及会计差错更正等追溯调整或重述以前年度会计数据")
        put(summary, 60, 108, "项目")
        statement = doc.new_page()
        put(statement, 210, 80, "合并资产负债表")
        put(statement, 210, 100, "2024年12月31日")
        put(statement, 340, 120, "单位：元 币种：人民币")
        grid(
            statement,
            150,
            [
                ["项目", "2024年12月31日", "2024年1月1日"],
                ["货币资金", "100.00", "90.00"],
                ["负债和所有者权益总计", "800.00", "700.00"],
            ],
        )
        put(statement, 210, 238, "母公司资产负债表")
        equity = doc.new_page()
        put(equity, 60, 70, "7、合并所有者权益变动表")
        first = ["30.00", "50.00", "80.00"]
        second = ["31.00", "50.00", "81.00"] if variant == "policy_amount" else first
        has_adjustment = variant in {"policy_amount", "offsetting_changes"}
        delta = ["1.00", "", "1.00"] if has_adjustment else [""] * 3
        error = ["-1.00", "", "-1.00"] if variant == "offsetting_changes" else [""] * 3
        grid(
            equity,
            94,
            [
                ["项目", "2023年度" if variant == "different_year" else "2024年度", "", ""],
                ["", "归属于母公司所有者权益", "少数股东权益", "所有者权益合计"],
                ["一、上年年末余额", *first],
                ["加：会计政策变更", *delta],
                ["前期差错更正", *error],
                ["其他", "", "", ""],
                ["二、本年期初余额", *second],
            ],
            xs=(60, 210, 350, 440, 535),
        )
        if variant == "late_note":
            note = doc.new_page()
            put(note, 60, 75, "执行新制度，调整期初负债2.00元。")
        result = scan(doc.tobytes())
    if variant == "reconciled":
        assert isinstance(result, CoveredStatement)
        assert result.inspect(["货币资金"], 2023).cells[0].yuan == Decimal("90.00")
        assert any("上年年末余额" in proof.quote for proof in result.opening_balance_witnesses)
    else:
        assert isinstance(result, CoveredStatement)
        assert result.inspect(["货币资金"], 2024).cells[0].yuan == Decimal("100.00")
        assert result.inspect(["货币资金"], 2023).status == "unproven_opening_balance_equivalence"


@pytest.mark.parametrize(
    "variant", ["corroborated", "wrong_amount", "foreign", "wrong_scope", "foreign_glossary"]
)
def test_bare_yuan_unit_needs_matching_audited_consolidated_revenue(variant):
    with pymupdf.open() as document:
        opinion = document.new_page()
        issuer = "某某电器股份有限公司"
        put(opinion, 60, 70, "一、审计意见")
        put(opinion, 60, 104, f"我们审计了{issuer}（以下简称某某电器）财务报表，包括2025")
        put(opinion, 60, 122, "年12月31日的合并及母公司资产负债表，2025年度的合并及母公司利润表、")
        put(
            opinion,
            60,
            140,
            "合并及母公司现金流量表、合并及母公司所有者权益变动表，以及相关财务报表附注。",
        )
        if variant == "foreign_glossary":
            put(opinion, 60, 185, "释义")
            put(opinion, 60, 208, "元、万元指美元、万美元")
        narrative = document.new_page()
        put(narrative, 60, 80, "（一）收入确认")
        put(narrative, 60, 104, "1.事项描述")
        put(narrative, 60, 128, "相关信息披露详见财务报表附注七。")
        currency = "美元" if variant == "foreign" else "人民币"
        put(narrative, 60, 152, f"2025年度，某某电器的主营业务收入为{currency}250.00元。")
        statement = document.new_page()
        put(statement, 60, 63, "财务附注中报表的单位为：元")
        put(statement, 210, 83, "合并资产负债表")
        put(statement, 210, 107, "2025年12月31日")
        put(statement, 340, 127, "单位：元")
        grid(
            statement,
            145,
            [
                ["项目", "2025年12月31日", "2024年12月31日"],
                ["货币资金", "100.00", "90.00"],
                ["负债和所有者权益总计", "800.00", "700.00"],
            ],
        )
        put(statement, 210, 240, "母公司资产负债表")
        notes = document.new_page()
        scope = "母公司" if variant == "wrong_scope" else "合并财务报表"
        put(notes, 60, 70, f"七、{scope}项目注释")
        put(notes, 60, 100, "41、营业收入和营业成本")
        amount = "250.10" if variant == "wrong_amount" else "250.00"
        grid(
            notes,
            120,
            [
                ["项目", "本期发生额", "", "上期发生额", ""],
                ["", "收入", "成本", "收入", "成本"],
                ["主营业务", amount, "230.00", "220.00", "200.00"],
            ],
            xs=(60, 202, 289, 368, 449, 536),
        )
        result = scan(document.tobytes())
    if variant == "corroborated":
        assert isinstance(result, CoveredStatement)
        assert result.currency_witness.page_no == 2
        assert [r.page_no for r in result.currency_support] == [1, 1, 1, 3, 4]
    else:
        assert isinstance(result, ScanFailure)
        assert result.reason == "missing_cny_witness"


@pytest.mark.parametrize(
    "mode",
    [
        "report_period",
        "adjustment",
        "continued_adjustment",
        "wrapped_adjustment",
        "ordinary_duplicate",
    ],
)
def test_period_end_can_be_proven_without_certifying_opening_as_prior_close(mode):
    with pymupdf.open() as document:
        front = document.new_page()
        front.insert_text(
            (65, 73),
            "报告期\n指\n2025年1月1日至2025年12月31日",
            fontname="china-s",
            fontsize=10,
        )
        statement = document.new_page()
        put(statement, 210, 80, "1、合并资产负债表")
        if mode != "report_period":
            put(statement, 210, 100, "2025年12月31日")
        put(statement, 340, 120, "单位：元 币种：人民币")
        grid(
            statement,
            140,
            [
                ["项目", "期末余额", "期初余额"],
                ["货币资金", "100.00", "92.00"],
                ["负债和所有者权益总计", "800.00", "700.00"],
            ],
        )
        put(statement, 210, 240, "2、母公司资产负债表")
        if mode != "report_period":
            note = document.new_page()
            if mode in {"continued_adjustment", "wrapped_adjustment"}:
                adjustment_title = (
                    "2025年起首次执行新会计准则或准则解释等涉及调整首次执行当年年初的财务报表"
                )
                wrapped = mode == "wrapped_adjustment"
                put(
                    note,
                    65,
                    80,
                    adjustment_title[:-3] if wrapped else adjustment_title,
                )
                if wrapped:
                    put(note, 65, 99, adjustment_title[-3:])
                selection = 128 if wrapped else 110
                put(note, 65, selection, "√适用 □不适用")
                put(note, 65, selection + 23, "调整当年年初财务报表的原因说明")
                row = ["货币资金", "90.00", "90.00", ""]
            else:
                put(note, 65, 80, "首次执行新会计准则调整当年年初财务报表相关项目")
                put(note, 65, 101, "√适用 □不适用")
                if mode == "adjustment":
                    put(note, 65, 122, "调整情况说明：")
                row = ["货币资金", "90.00", "92.00", "2.00"]
            put(note, 95, 175 if mode == "wrapped_adjustment" else 153, "合并资产负债表")
            grid(
                note,
                200 if mode == "wrapped_adjustment" else 175,
                [
                    ["项目", "2024年12月31日", "2025年1月1日", "调整数"],
                    row,
                ],
                xs=(60, 175, 330, 465, 550),
            )
        result = scan(document.tobytes())
    if mode == "ordinary_duplicate":
        assert result == ScanFailure("missing_or_ambiguous_boundary")
    else:
        assert isinstance(result, CoveredStatement)
        assert result.period_witness.page_no == (1 if mode == "report_period" else 2)
        assert result.inspect(("货币资金",), 2025).cells[0].yuan == Decimal("100.00")
        prior = result.inspect(("货币资金",), 2024)
        assert prior.status == "unproven_opening_balance_equivalence"
        assert not prior.cells


def test_filled_vertical_rules_restore_the_printed_amount_columns():
    with pymupdf.open() as document:
        page = document.new_page()
        for x in (60, 250, 390, 530):
            page.draw_rect((x - 0.2, 140, x + 0.2, 180), color=None, fill=(0, 0, 0))
        for y in (140, 160, 180):
            page.draw_line((60, y), (530, y), width=0.5)
        # Both interior dividers are visible on the next row as thin fill paths.
        # Short stroke stubs also make the uncorrected table report three columns.
        for x in (250, 390):
            page.draw_line((x, 160), (x, 180), width=0.5)
        for x in (60, 530):
            page.draw_line((x, 140), (x, 180), width=0.5)
        for x, label, value in zip(
            (60, 250, 390),
            ("项目", "期末余额", "期初余额"),
            ("货币资金", "100.00", "90.00"),
            strict=True,
        ):
            put(page, x + 6, 154, label)
            put(page, x + 6, 174, value)
        result = _grid(page, 130, 190)
    assert isinstance(result, Grid)
    assert result.rows[0].texts == ("项目", "期末余额", "期初余额")
    assert result.rows[1].texts == ("货币资金", "100.00", "90.00")


@pytest.mark.parametrize("mode", ["complete", "uncovered_word", "different_header"])
def test_framed_header_binds_unruled_body_and_detects_discontinuity(mode):
    def framed_rows(page, top, rows, *, prior="2024年度"):
        edges = (60, 288, 325, 430, 535)
        labels = ("项目", "附注", "2025年度", prior)
        for x, end, text in zip(edges[:-1], edges[1:], labels, strict=True):
            page.draw_rect((x, top, end, top + 20), color=None, fill=(0.8, 0.8, 0.8))
            put(page, x + 5, top + 13, text)
        for index, (label, note, current, previous) in enumerate(rows, 1):
            y = top + 20 * index + 13
            put(page, 65, y, label)
            put(page, 299, y, note)
            for end, amount in zip(edges[-2:], (current, previous), strict=True):
                width = pymupdf.Font("helv").text_length(amount, fontsize=10)
                put(page, end - 2 - width, y, amount)

    with pymupdf.open() as document:
        first = document.new_page()
        put(first, 215, 80, "合并利润表")
        put(first, 210, 100, "2025年1—12月")
        put(first, 340, 120, "单位：元 币种：人民币")
        framed_rows(first, 140, [("营业收入", "62(1)", "250.00", "225.00")])
        if mode == "uncovered_word":
            put(first, 549, 173, "9.00")
        second = document.new_page()
        framed_rows(
            second,
            100,
            [("净利润", "", "100.00", "90.00"), ("稀释每股收益", "", "1.00", "0.90")],
            prior="2023年度" if mode == "different_header" else "2024年度",
        )
        put(second, 210, 205, "母公司利润表")
        document.new_page()
        for index in range(len(document)):
            put(document[index], 520, 795, f"{index + 7:03}")
        data = document.tobytes()
    result = scan_income(data)
    if mode == "complete":
        assert isinstance(result, CoveredStatement)
        assert result.grid_pages == (1, 2)
        assert result.inspect(("营业收入",), 2025).cells[0].yuan == Decimal("250.00")
        prior = result.inspect(("净利润",), 2024)
        assert prior.cells[0].yuan == Decimal("90.00")
        (label,) = prior.label_fragments
        assert read_pdf_boxes(
            data, source_sha256=result.digest, locations=((label.page_no, label.bbox),)
        ) == ("净利润",)
    else:
        assert isinstance(result, ScanFailure)
        assert result.reason == (
            "uncovered_native_text_between_boundaries"
            if mode == "uncovered_word"
            else "unproven_page_continuation"
        )


def test_parenthesized_running_title_has_a_matching_heading_page_witness():
    result = scan(native_report(running_title="matching"))
    assert isinstance(result, CoveredStatement)
    assert [r.page_no for r in result.running_title_witnesses] == [1, 2]
    assert result.inspect(("货币资金",), 2025).status == "unique_native_cell"


@pytest.mark.parametrize("split_title", ["matching", "slight_shift"])
def test_text_only_split_title_is_proven_by_repeated_header_and_separator(split_title):
    result = scan(native_report(split_title=split_title))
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


@pytest.mark.parametrize("mode", ["matching", "year_mismatch", "no_rule", "extra_text"])
def test_short_running_title_requires_matching_page_and_separator(mode):
    with pymupdf.open(stream=native_report(pagination="right"), filetype="pdf") as document:
        for index in (0, 1):
            page = document[index]
            year = 2024 if index == 1 and mode == "year_mismatch" else 2025
            put(page, 409, 52, f"公司{year}年年度报告全文")
            if index == 0 or mode != "no_rule":
                page.draw_line((55, 58), (545, 58), width=0.6)
        if mode == "extra_text":
            put(document[1], 230, 67, "未绑定项目 1.00")
        result = scan(document.tobytes())
    if mode == "matching":
        assert isinstance(result, CoveredStatement)
        assert len(result.separated_title_witnesses) == 2
    else:
        assert isinstance(result, ScanFailure)


@pytest.mark.parametrize("tail", ["宁", "白", "25.00"])
def test_wrapped_signatory_name_requires_a_complete_companion_name(tail):
    with pymupdf.open(stream=native_report(), filetype="pdf") as document:
        page = document[1]
        put(page, 60, 150, "法定代表人：张三")
        put(page, 190, 150, "主管会计工作负责人：李晓宁")
        put(page, 416, 150, "会计机构负责人：李晓")
        put(page, 60, 163, tail)
        result = scan(document.tobytes())
    if tail == "宁":
        assert isinstance(result, CoveredStatement)
    else:
        assert isinstance(result, ScanFailure)


@pytest.mark.parametrize("mode", ["matching", "other_year", "unbalanced", "amount_without_label"])
def test_paired_balance_panels_require_aligned_years_and_matching_totals(mode):
    with pymupdf.open() as document:
        page = document.new_page(width=840, height=842)
        put(page, 215, 65, "合并资产负债表")
        put(page, 215, 88, "2025年12月31日")
        put(page, 392, 110, "单位：元 币种：人民币")
        headings = ["项目", "2025年12月31日", "2024年12月31日"]
        right = headings if mode != "other_year" else [*headings[:2], "2023年12月31日"]
        grid(
            page,
            128,
            [
                [*headings, *right],
                ["流动资产：", "", "", "流动负债：", "", ""],
                ["资产总计", "81.00", "70.00", "应付账款", "50.00", "40.00"],
                [
                    "",
                    "1.00" if mode == "amount_without_label" else "",
                    "",
                    "负债和所有者权益总计",
                    "80.00" if mode == "unbalanced" else "81.00",
                    "70.00",
                ],
            ],
            xs=(50, 165, 285, 405, 555, 675, 795),
        )
        put(page, 215, 300, "母公司资产负债表")
        result = scan(document.tobytes())
    if mode == "matching":
        assert isinstance(result, CoveredStatement)
        assert result.inspect(["资产总计"], 2025).cells[0].yuan == Decimal("81.00")
        assert result.inspect(["应付账款"], 2024).cells[0].yuan == Decimal("40.00")
    else:
        assert isinstance(result, ScanFailure)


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
    "definition",
    ["人民币元/万元/亿元", "人民币元/人民币万元/人民币亿元", "如无特别说明，人民币元/万元/亿元"],
)
def test_three_unit_glossary_supplies_currency_to_ingest_and_native_audit(definition):
    from app.ingest.pdf_tables import extract_pages

    data = balance_with_note_and_glossary("附注", entry=f"元/万元/亿元 指 {definition}")
    parsed = extract_pages(data, page_numbers={2})
    assert parsed.tables and any(table.currency == "CNY" for table in parsed.tables)
    result = scan(data)
    assert isinstance(result, CoveredStatement)
    assert result.currency_witness.page_no == 1
    assert result.scale == 10_000


@pytest.mark.parametrize(
    "options",
    [
        {"heading": "其他说明"},
        {"entry": "元/万元 指 人民币元/美元万元"},
        {"entry": "元/万元/亿元 指 人民币元/万元"},
        {"entry": "元/万元/亿元 指 人民币元/万元/美元亿元"},
        {"entry": "元/万元 指 如无特别说明，人民币元/美元万元"},
        {"units": "千元"},
        {"conflict": "元/万元 指 美元元/万元"},
        {"conflict": "本财务报表的列报货币为美元"},
    ],
)
def test_slash_glossary_requires_matching_units_and_unambiguous_cny(options):
    result = scan(balance_with_note_and_glossary("附注七", **options))
    assert isinstance(result, ScanFailure)
    assert result.reason == "missing_cny_witness"


@pytest.mark.parametrize(
    "definition",
    ["人民币元、万元", "人民币元、人民币万元，特别注明的除外"],
)
def test_comma_glossary_supplies_currency_without_replacing_printed_scale(definition):
    from app.ingest.pdf_tables import extract_pages

    data = balance_with_note_and_glossary("附注", entry=f"元、万元 指 {definition}", units="元")
    result = scan(data)
    assert isinstance(result, CoveredStatement)
    assert (result.currency_witness.page_no, result.scale) == (1, 1)
    parsed = extract_pages(data, page_numbers={2})
    assert any(table.currency == "CNY" and table.scale == 1 for table in parsed.tables)


@pytest.mark.parametrize(
    "definition",
    ["人民币元、美元万元", "人民币元、亿元", "人民币元、万元、亿元"],
)
def test_inconsistent_or_mixed_comma_glossary_is_not_cny(definition):
    from app.ingest.pdf_tables import extract_pages

    data = balance_with_note_and_glossary("附注", entry=f"元、万元 指 {definition}", units="元")
    result = scan(data)
    assert isinstance(result, ScanFailure)
    assert result.reason == "missing_cny_witness"
    parsed = extract_pages(data, page_numbers={2})
    assert parsed.tables and all(table.currency is None for table in parsed.tables)


@pytest.mark.parametrize(
    ("variant", "result_currency"),
    [
        ("complete", "CNY"),
        ("bookkeeping_only", None),
        ("translation_only", None),
        ("mismatched_subject", None),
        ("foreign_translation", None),
        ("mixed_functional_currency", None),
        ("unscoped_translation", None),
        ("foreign_table_header", "USD"),
    ],
)
def test_functional_currency_needs_a_corroborating_consolidation_note(variant, result_currency):
    from app.ingest.pdf_tables import extract_pages

    units = "元 币种：美元" if result_currency == "USD" else "元"
    base = balance_with_note_and_glossary("附注", heading="财务报表", entry="", units=units)
    with pymupdf.open(stream=base, filetype="pdf") as document:
        book = document.new_page()
        put(book, 60, 60, "4、记账本位币")
        if variant != "translation_only":
            currency = "人民币和美元" if variant == "mixed_functional_currency" else "人民币"
            put(book, 60, 84, f"本公司以{currency}为记账本位币。")
        notes = document.new_page()
        title = "其他说明" if variant == "unscoped_translation" else "（2）外币财务报表的折算"
        put(notes, 60, 60, title)
        if variant != "bookkeeping_only":
            subject = "本集团" if variant == "mismatched_subject" else "本公司"
            currency = "美元" if variant == "foreign_translation" else "人民币"
            translation = f"{subject}在编制合并财务报表时将境外经营的财务报表折算为{currency}。"
            put(notes, 60, 84, translation)
        data = document.tobytes()
    parsed = extract_pages(data, page_numbers={2})
    assert parsed.tables
    assert any(table.currency == result_currency for table in parsed.tables)
    result = scan(data)
    if result_currency == "CNY":
        assert isinstance(result, CoveredStatement)
        assert result.currency_witness.page_no == 4
        assert [note.page_no for note in result.currency_support] == [3]
    else:
        assert isinstance(result, ScanFailure)
        assert result.reason == (
            "missing_or_conflicting_unit" if result_currency == "USD" else "missing_cny_witness"
        )


@pytest.mark.parametrize("variant", ["one_line", "wrapped", "detached", "foreign"])
def test_subsidiary_currency_uses_the_same_accounting_note(variant):
    base = balance_with_note_and_glossary("附注", heading="财务报表", entry="", units="元")
    with pymupdf.open(stream=base, filetype="pdf") as doc:
        note = doc.new_page()
        put(note, 60, 70, "4、记账本位币")
        text = (
            "本公司采用人民币为记账本位币。"
            "境外子公司以其经营所处的主要经济环境中的货币为记账本位币，"
        )
        target = "美元" if variant == "foreign" else "人民币"
        tail = f"编制财务报表时折算为{target}。"
        if variant == "one_line":
            note.insert_text((60, 94), text + tail, fontname="china-s", fontsize=8)
        else:
            put(note, 75, 94, text)
            put(note, 60, 140 if variant == "detached" else 112, tail)
        result = scan(doc.tobytes())
    if variant in {"one_line", "wrapped"}:
        assert isinstance(result, CoveredStatement)
        assert "折算为人民币" in result.currency_witness.quote
    else:
        assert isinstance(result, ScanFailure)
        assert result.reason == "missing_cny_witness"


@pytest.mark.parametrize(
    "variant",
    [
        "quoted",
        "rounded",
        "wrong_fx",
        "foreign_books",
        "parent_only",
        "no_fx_policy",
        "explicit_presentation",
        "explicit_foreign",
        "explicit_parent_only",
        "functional_reference",
        "foreign_functional_reference",
        "unrelated_functional_reference",
        "closing_functional_reference",
        "unrelated_closing_functional_reference",
    ],
)
def test_bare_yuan_can_use_corroborated_group_fx_disclosure(variant):
    base = balance_with_note_and_glossary("附注", heading="财务报表", entry="", units="元")
    with pymupdf.open(stream=base, filetype="pdf") as doc:
        policy = doc.new_page()
        put(policy, 60, 70, "五、重要会计政策及会计估计")
        put(policy, 60, 94, "4、记账本位币")
        explicit = variant.startswith("explicit_")
        reference = variant.endswith("functional_reference")
        currency_name = (
            "美元" if variant in {"explicit_foreign", "foreign_functional_reference"} else "人民币"
        )
        declaration = (
            f"公司以人民币为记账本位币，编制财务报表采用的货币为{currency_name}。"
            if explicit
            else "本公司采用人民币为记账本位币。"
        )
        if reference:
            declaration = f"本公司的记账本位币为{currency_name}。"
        put(policy, 60, 118, declaration)
        if variant != "no_fx_policy" and not explicit:
            put(policy, 60, 230, "10、外币业务和外币报表折算")
        currency = "美元" if variant == "foreign_books" else "人民币"
        books = f"外币交易在初始确认时，采用交易发生日的即期汇率折算为{currency}金额。"
        if reference:
            put(policy, 83, 254, "（1）外币交易时折算汇率的确定方法")
            put(policy, 83, 275, "本公司外币交易初始确认时采用交易发生日的即期汇率")
            put(policy, 60, 290, "折算为记账本位币。")
            if variant.startswith("unrelated_"):
                put(policy, 60, 311, "11、长期股权投资")
            if "closing_" in variant:
                put(policy, 83, 330, "（2）资产负债表日外币货币性项目的折算方法")
                put(
                    policy,
                    83,
                    353,
                    "在资产负债表日，对于外币货币性项目，采用资产负债表日的即期汇率折算。",
                )
            else:
                put(policy, 83, 330, "（3）外币报表折算方法")
        else:
            put(policy, 60, 254, books)
            put(policy, 60, 292, "（2）外币财务报表折算")
        notes = doc.new_page()
        scope = "母公司" if variant in {"parent_only", "explicit_parent_only"} else "合并财务报表"
        put(notes, 60, 70, f"七、{scope}项目注释")
        put(notes, 60, 130, "41、外币货币性项目")
        converted = {"quoted": "3,000.00", "rounded": "3,000.01"}.get(variant, "3,000.00")
        if variant == "wrong_fx":
            converted = "300.00"
        grid(
            notes,
            155,
            [
                ["项目", "期末外币余额", "折算汇率", "期末折算人民币余额"],
                ["其中：欧元", "500.00", "6.0000", converted],
            ],
            xs=(60, 177, 291, 393, 530),
        )
        result = scan(doc.tobytes())
    if variant in {
        "quoted",
        "rounded",
        "explicit_presentation",
        "functional_reference",
        "closing_functional_reference",
    }:
        assert isinstance(result, CoveredStatement)
        assert ("编制财务报表采用的货币" if explicit else "期末折算人民币余额") in (
            result.currency_witness.quote
        )
        assert any(converted in region.quote for region in result.currency_support)
    else:
        assert isinstance(result, ScanFailure)
        assert result.reason == "missing_cny_witness"


@pytest.mark.parametrize("first_folio", ["- 1 -", "- 9 -"])
@pytest.mark.parametrize("rotation", [0, 270])
def test_audited_contents_can_locate_raster_pages_after_separator(first_folio, rotation):
    with pymupdf.open() as doc:
        contents = doc.new_page(width=595, height=842)
        put(contents, 220, 130, "目录")
        for y, (heading, printed_page) in enumerate(
            (("合并资产负债表", "3"), ("合并利润表", "4"), ("合并现金流量表", "5")),
            start=10,
        ):
            put(contents, 80, y * 22, heading)
            put(contents, 400, y * 22, printed_page)
        doc.new_page(width=595, height=842)
        for folio in (first_folio, "- 2 -"):
            audit = doc.new_page(width=595, height=842)
            put(audit, 250, 105, "审计报告")
            put(audit, 290, 778, folio)
        pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 60, 85), False)
        pix.clear_with(210)
        for _ in range(3):
            statement = doc.new_page(width=595, height=842)
            statement.insert_image(statement.rect, pixmap=pix, keep_proportion=False)
            statement.set_rotation(rotation)
        data = doc.tobytes()
    verdict = scan(data)
    if first_folio == "- 1 -":
        assert verdict == ScanFailure("raster_statement_requires_text_evidence", 5)
    else:
        assert isinstance(verdict, ScanFailure)
        assert verdict.reason != "raster_statement_requires_text_evidence"


@pytest.mark.parametrize("variant", ["marked", "repeated", "different_period", "already_closed"])
def test_repeated_statement_caption_binds_only_a_physical_continuation(variant):
    with pymupdf.open() as document:
        for index in range(3):
            page = document.new_page(width=595, height=842)
            title = "母公司资产负债表" if index == 2 else "合并资产负债表"
            if index == 1 and variant == "marked":
                title += "（续）"
            put(page, 210, 85, title)
            year = 2024 if index == 1 and variant == "different_period" else 2025
            put(page, 210, 105, f"{year}年12月31日")
            put(page, 65, 125, "编制单位：某制造股份有限公司")
            put(page, 340, 125, "单位：元 币种：人民币")
            if index < 2:
                row = "货币资金" if index == 0 else "负债和所有者权益总计"
                if index == 0 and variant == "already_closed":
                    row = "负债和所有者权益总计"
                grid(
                    page,
                    145,
                    [
                        ["项目", "2025年12月31日", "2024年12月31日"],
                        [row, "100.00", "90.00"],
                    ],
                )
            put(page, 285, 800, f"{index + 1}/3")
        result = scan(document.tobytes())
    if variant in ("marked", "repeated"):
        assert isinstance(result, CoveredStatement)
        assert result.grid_pages == (1, 2)
        assert {w.page_no for w in result.continuation_witnesses} == {1, 2}
        assert result.inspect(("货币资金",), 2024).cells[0].yuan == Decimal("90.00")
    else:
        assert result == ScanFailure("unproven_page_continuation", 2)


@pytest.mark.parametrize("variant", ["merged", "no_fill", "amount_in_gap", "reprinted_columns"])
def test_joins_only_a_visible_amount_free_section_between_ruled_fragments(variant):
    with pymupdf.open() as document:
        page = document.new_page()
        put(page, 210, 80, "合并资产负债表")
        put(page, 210, 100, "2025年12月31日")
        put(page, 340, 120, "单位：元 币种：人民币")
        columns = ["项目", "附注", "2025年12月31日", "2024年12月31日"]
        edges = (60, 200, 270, 400, 535)
        grid(page, 140, [columns], xs=edges)
        if variant != "no_fill":
            page.draw_rect((60, 160, 535, 180), color=None, fill=(1, 1, 1))
        put(page, 65, 174, "流动资产：")
        if variant == "amount_in_gap":
            put(page, 280, 174, "10.10")
        body = [
            ["货币资金", "七、1", "100.00", "90.00"],
            ["负债和所有者权益总计", "", "800.00", "700.00"],
        ]
        if variant == "reprinted_columns":
            body.insert(0, columns)
        grid(page, 180, body, xs=edges)
        put(page, 210, 280, "母公司资产负债表")
        result = scan(document.tobytes())
    if variant == "merged":
        assert isinstance(result, CoveredStatement)
        assert result.inspect(("货币资金",), 2025).cells[0].yuan == Decimal("100.00")
        assert not result.inspect(("流动资产",), 2025).cells
    else:
        assert isinstance(result, ScanFailure)


@pytest.mark.parametrize("prior_header", ["2024年12月31日", "2024年12月31日（已重述）"])
def test_audited_current_column_remains_distinct_from_restated_comparison(prior_header):
    with pymupdf.open() as document:
        page = document.new_page()
        put(page, 210, 80, "合并资产负债表")
        put(page, 210, 100, "2025年12月31日")
        put(page, 340, 120, "单位：元 币种：人民币")
        grid(
            page,
            140,
            [
                ["项目", "2025年12月31日（经审计）", prior_header],
                ["货币资金", "100.00", "90.00"],
                ["负债和所有者权益总计", "800.00", "700.00"],
            ],
            xs=(50, 220, 390, 559),
        )
        put(page, 210, 240, "母公司资产负债表")
        result = scan(document.tobytes())
    assert isinstance(result, CoveredStatement)
    assert result.inspect(("货币资金",), 2025).cells[0].yuan == Decimal("100.00")
    prior = result.inspect(("货币资金",), 2024)
    if "重述" in prior_header:
        assert prior.status == "comparative_period_restated" and not prior.cells
    else:
        assert prior.cells[0].yuan == Decimal("90.00")


def test_amount_locator_excludes_overlapping_native_font_boxes():
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((85, 80), "120.01", fontsize=12)
        page.insert_text((85, 86), "131.71", fontsize=12)
        textpage = page.get_textpage()
        _, second = (tuple(word[:4]) for word in page.get_text("words", textpage=textpage))
        assert "120.01" in page.get_textbox(pymupdf.Rect(second), textpage=textpage)
        row_cell = (80, second[1] + 7, 150, second[1] + 13)
        clipped = _cell_quote_box(_GlyphQuotes(page), second, row_cell, "131.71")
        assert clipped is not None
        assert page.get_textbox(pymupdf.Rect(clipped), textpage=textpage).strip() == "131.71"
        assert clipped[1] >= row_cell[1] and clipped[3] <= row_cell[3]


def test_note_divider_can_shift_while_both_amount_columns_stay_fixed():
    with pymupdf.open() as document:
        page = document.new_page()
        put(page, 210, 80, "合并现金流量表")
        put(page, 210, 100, "2025年1-12月")
        put(page, 340, 120, "单位：元 币种：人民币")
        grid(page, 140, [["项目", "附注七", "2025年度", "2024年度"]], xs=(60, 228, 320, 428, 535))
        page.draw_rect((60, 160, 535, 180), width=0.5)
        put(page, 65, 174, "一、经营活动产生的现金流量：")
        grid(
            page,
            180,
            [
                ["销售商品、提供劳务收到的现金", "", "300.00", "200.00"],
                ["期末现金及现金等价物余额", "", "150.00", "100.00"],
            ],
            xs=(60, 242, 320, 428, 535),
        )
        put(page, 210, 265, "母公司现金流量表")
        data = document.tobytes()
    result = scan_statement(data, digest=hashlib.sha256(data).hexdigest(), kind="cash_flow")
    assert isinstance(result, CoveredStatement)
    assert result.inspect(("期末现金及现金等价物余额",), 2025).cells[0].yuan == Decimal("150.00")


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


def test_cached_native_proof_still_requires_matching_pdf_bytes_and_statement(monkeypatch):
    monkeypatch.setattr(native_statement, "_statement_cache", OrderedDict())
    raw = native_report()
    digest = hashlib.sha256(raw).hexdigest()
    original = scan_statement(raw, digest=digest, kind="balance_sheet")
    assert isinstance(original, CoveredStatement)

    def unexpected_scan(*args):
        pytest.fail("A verified proof for the same PDF and statement should be reused")

    with monkeypatch.context() as cached:
        cached.setattr(native_statement, "_scan", unexpected_scan)
        assert scan_statement(raw, digest=digest, kind="balance_sheet") is original
        assert scan_statement(raw + b"\n", digest=digest, kind="balance_sheet") == ScanFailure(
            "source_digest_mismatch"
        )
    assert isinstance(scan_statement(raw, digest=digest, kind="cash_flow"), ScanFailure)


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


@pytest.mark.parametrize(
    "variant", ["valid", "wrong_currency", "unanchored", "spelled_currency", "spelled_foreign"]
)
def test_report_currency_requires_a_ruled_glossary_and_local_cells(variant):
    with pymupdf.open() as document:
        first = document.new_page(width=595, height=842)
        header = ["释义项", "指", "释义内容"] if variant != "unanchored" else ["定义", "指", "含义"]
        xs = (60, 190, 230, 570)
        grid(first, 730, [header, ["报告期", "指", "2025年度"]], xs=xs)
        second = document.new_page(width=595, height=842)
        unit = "外币" if variant == "wrong_currency" else "人民币"
        definition = f"若无特别说明，均以{unit}为度量货币"
        if variant in {"spelled_currency", "spelled_foreign"}:
            definition = (
                "人民币元、万元、亿元" if variant == "spelled_currency" else "美元、万元、亿元"
            )
            put(second, 190, 142, "第二节公司简介和主要财务指标")
            grid(second, 180, [["项目", "值", "说明"], ["股票代码", "000001", "测试"]])
        grid(
            second,
            75,
            [
                ["元、万元、亿元", "指", definition],
            ],
            xs=xs,
        )
        document.new_page()
        result = _ruled_glossary_currency(document, 3)
    if variant == "unanchored":
        assert result is None
        return
    if variant in {"wrong_currency", "spelled_foreign"}:
        assert result == ScanFailure("unproven_ruled_currency", 2)
        return
    assert result is not None and result.page_no == 2 and not isinstance(result, ScanFailure)
    assert result.quote == f"元、万元、亿元\n指\n{definition}"


def test_report_glossary_without_unit_glyphs_in_continuation_skips_grid_detection(monkeypatch):
    def unexpected_grid(*args):
        pytest.fail("No candidate glossary page can contain a supported unit label")

    monkeypatch.setattr(native_statement, "_grid", unexpected_grid)
    with pymupdf.open() as document:
        first = document.new_page()
        put(first, 60, 70, "释义项 指 释义内容")
        for text in ("外币：美元", "数量：万股", "报告期", "元、万元、亿元"):
            put(document.new_page(), 60, 85, text)
        assert _ruled_glossary_currency(document, 6) is None


@pytest.mark.parametrize(
    ("definition", "proved"),
    [
        ("如无特别约定，指人民币元；万元；亿元。", True),
        ("如无特别约定，指人民币元；美元万元；亿元。", False),
        ("如无特别约定，指人民币元；亿元；万元。", False),
    ],
)
def test_unit_glossary_keeps_currency_and_printed_order(definition, proved):
    assert pdf_glossary_defines_cny("元；万元；亿元", definition) is proved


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
        if mode in {"one_line_overhang", "one_line_outside_margin"}:
            left = 55 if mode == "one_line_overhang" else 48
            page.insert_text(
                (left, note_y),
                f"{_COMMON_CONTROL_HEAD}0.00 元，{_COMMON_CONTROL_TAIL}0.00 元。",
                fontname="china-s",
                fontsize=8,
            )
        else:
            separator = "、" if mode == "ideographic_separator" else "，"
            put(page, 62, note_y, f"{_COMMON_CONTROL_HEAD}{first_amount}元{separator}")
        tail_offset = (
            22 if mode in {"spaced_note", "touching_signature", "same_line_signature"} else 14
        )
        if mode not in {"truncated_note", "one_line_overhang", "one_line_outside_margin"}:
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
        if mode in {"bilingual_signature", "extra_accounting_signatory"}:
            chief = "总会计师：周甲" if mode == "extra_accounting_signatory" else ""
            page.insert_text(
                (62, note_y + tail_offset + 9),
                f"公司负责人：John Li（李明）主管会计工作负责人：张三{chief}会计机构负责人：王伍",
                fontname="china-s",
                fontsize=8,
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


@pytest.mark.parametrize("mode", ["valid", "broken_folio", "early_grid", "intervening_text"])
def test_closing_note_on_parent_statement_page_requires_physical_continuity(mode):
    with pymupdf.open() as document:
        front = document.new_page(width=595, height=842)
        put(front, 525, 794, "15")
        page = document.new_page(width=595, height=842)
        top = 460 if mode == "early_grid" else 679
        put(page, 210, top - 58, "合并利润表")
        put(page, 250, top - 35, "2025年1—12月")
        put(page, 340, top - 14, "单位：元 币种：人民币")
        grid(
            page,
            top,
            [
                ["项目", "2025年度", "2024年度"],
                ["营业收入", "250.00", "225.00"],
                ["净利润", "100.00", "90.00"],
                ["（二）稀释每股收益", "1.00", "0.90"],
            ],
        )
        put(page, 525, 794, "16")
        page = document.new_page(width=595, height=842)
        if mode == "intervening_text":
            put(page, 62, 71, "净利润 999.00")
        put(page, 62, 97, f"{_COMMON_CONTROL_HEAD}1.00元，")
        put(page, 62, 112, f"{_COMMON_CONTROL_TAIL}2.00元。")
        put(page, 210, 150, "母公司利润表")
        put(page, 525, 794, "22" if mode == "broken_folio" else "17")
        result = scan_income(document.tobytes())
    if mode == "valid":
        assert isinstance(result, CoveredStatement)
        assert all(region.page_no == 3 for region in result.common_control_note)
        assert result.inspect(["净利润"], 2025).cells[0].yuan == Decimal("100.00")
    else:
        assert isinstance(result, ScanFailure)


@pytest.mark.parametrize(
    "mode",
    [
        "signed_amount_note",
        "blank_note",
        "next_page_boundary",
        "spaced_note",
        "touching_signature",
        "bilingual_signature",
        "extra_accounting_signatory",
        "one_line_overhang",
        "ideographic_separator",
    ],
)
def test_common_control_note_after_terminal_income_row_is_not_an_amount_candidate(mode):
    result = scan_income(income_with_note(mode))
    assert isinstance(result, CoveredStatement)
    assert len(result.common_control_note) == (1 if mode == "one_line_overhang" else 2)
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
        "one_line_outside_margin",
        "same_line_signature",
        "wrong_boundary",
    ],
)
def test_common_control_words_do_not_authorize_an_incomplete_or_ambiguous_scan(mode):
    result = scan_income(income_with_note(mode))
    assert isinstance(result, ScanFailure), mode


@pytest.mark.parametrize("tail_amount", ["", "800.00"])
def test_profit_total_keeps_the_original_amount_cells_when_the_label_crosses_pages(tail_amount):
    columns = ["项目", "2025年度", "2024年度"]
    with pymupdf.open() as document:
        first = document.new_page()
        put(first, 210, 610, "合并利润表")
        put(first, 210, 635, "2025年1—12月")
        put(first, 340, 655, "单位：元 币种：人民币")
        grid(
            first,
            680,
            [
                columns,
                ["营业收入", "250.00", "225.00"],
                ["四、利润总额（亏损总额以“－”", "125.00", "100.00"],
            ],
        )
        second = document.new_page()
        grid(
            second,
            80,
            [
                columns,
                ["号填列）", tail_amount, ""],
                ["（二）稀释每股收益", "1.00", "0.90"],
            ],
        )
        put(second, 210, 172, "母公司利润表")
        result = scan_income(document.tobytes())
    if tail_amount:
        assert isinstance(result, ScanFailure)
        assert result.reason == "unproven_split_profit_total"
    else:
        assert isinstance(result, CoveredStatement)
        decision = result.inspect(("利润总额",), 2025)
        assert decision.cells[0].yuan == Decimal("125.00")
        assert [r.page_no for r in decision.label_fragments] == [1, 2]


@pytest.mark.parametrize(
    ("reference", "x"),
    [
        ("附注七、68", 181),
        ("附注七、1068", 181),
        ("附注七、68元", 181),
        ("七、68", 186),
        ("七、68元", 186),
    ],
)
def test_cross_column_native_word_requires_a_note_reference(reference, x):
    with pymupdf.open() as document:
        page = document.new_page()
        put(page, 210, 80, "合并利润表")
        put(page, 250, 100, "2025年1—12月")
        put(page, 340, 119, "单位：元 币种：人民币")
        grid(
            page,
            132,
            [
                ["项目", "附注", "2025年度", "2024年度"],
                ["营业收入", "", "250.00", "225.00"],
                ["", "", "100.00", "90.00"],
                ["（二）稀释每股收益", "", "1.00", "0.90"],
            ],
            xs=(60, 215, 300, 399, 530),
        )
        put(page, x, 186, f"净利润{reference}")
        put(page, 210, 270, "母公司利润表")
        native_grid = _grid(page, 130, 230)
        result = scan_income(document.tobytes())
    if reference.endswith("元"):
        assert isinstance(result, ScanFailure)
        assert result.reason == "grid_text_differs_from_native_words"
    else:
        assert isinstance(native_grid, Grid)
        assert native_grid.rows[2].texts[:2] == ("净利润", reference)
        assert isinstance(result, CoveredStatement)
        assert result.inspect(["净利润"], 2025).cells[0].yuan == Decimal("100.00")


@pytest.mark.parametrize(
    ("declaration", "status"),
    [
        ("报告期，本报告期，本期\n指\n2025年1月1日至2025年12月31\n日，2025年度", "pass"),
        ("报告期、本报告期\n指\n2025年1月1日--2025年12月31日", "pass"),
        ("报告期、本报告期\n指\n2025年1月1日—2025年12月31日", "pass"),
        ("报告期、本期\n指\n2025年1月1日至12月31日", "pass"),
        ("报告期\n指\n2025年1-12月", "pass"),
        ("报告期\n指\n2025年度1月-12月", "pass"),
        ("报告期\n指\n2025年度1月-6月", "unproven_report_period_declaration"),
        ("报告期\n指\n2025年1-11月", "unproven_report_period_declaration"),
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
    consolidation_heading="",
    statement_caption="",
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
        put(page, 240, 100, statement_caption)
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
        if consolidation_heading:
            consolidation = document.new_page(width=595, height=842)
            put(consolidation, 60, 80, consolidation_heading)
            put(consolidation, 60, 104, "（2）合并程序")
            put(
                consolidation,
                75,
                130,
                "所有纳入合并财务报表合并范围的子公司所采用的会计政策、会计期间与本公司一致，如子公司采用的会计政策、",
            )
            put(
                consolidation,
                60,
                147,
                "会计期间与本公司不一致的，在编制合并财务报表时，按本公司的会计政策、会计期间进行必要的调整。",
            )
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
    ("caption", "policy", "covered"),
    [
        ("2025年度", _GROUP_CALENDAR_POLICY, True),
        ("2024年度", _GROUP_CALENDAR_POLICY, False),
        ("", _GROUP_CALENDAR_POLICY, False),
        ("2025年度", "本集团会计年度自公历4月1日起至次年3月31日止。", False),
    ],
)
def test_ruled_year_only_columns_require_matching_annual_caption_and_calendar(
    caption,
    policy,
    covered,
):
    result = scan_income(
        income_with_calendar_policy(
            cover="二〇二五年度报告",
            statement_caption=caption,
            policies=(policy,),
            headers=("2025年", "2024年（经重述）"),
        )
    )
    if covered:
        assert isinstance(result, CoveredStatement)
        assert result.headers == ("2025年", "2024年(经重述)")
        assert result.period_witness.quote == policy
        assert result.inspect(["净利润"], 2025).cells[0].yuan == Decimal("100.00")
        assert result.inspect(["净利润"], 2024).status == "comparative_period_restated"
    else:
        assert isinstance(result, ScanFailure)
        assert result.reason == "unproven_calendar_columns"


@pytest.mark.parametrize("issuer_matches,audit_year", [(True, 2025), (False, 2025), (True, 2024)])
def test_audited_year_requires_matching_group_and_year(issuer_matches, audit_year):
    with pymupdf.open() as doc:
        issuer = "某某泵业股份有限公司"
        audit = doc.new_page()
        put(audit, 60, 75, "一、审计意见")
        audited_issuer = issuer if issuer_matches else "其他泵业股份有限公司"
        put(audit, 60, 100, f"我们审计了{audited_issuer}的财务报表，包括")
        put(audit, 60, 122, f"{audit_year}年12月31日的合并及公司资产负债表，")
        put(audit, 60, 144, f"{audit_year}年度的合并及公司利润表、股东权益变动表和现金流量表")
        put(audit, 60, 166, "以及相关财务报表附注。")
        statement = doc.new_page()
        put(statement, 210, 66, issuer)
        put(statement, 210, 85, "合并利润表")
        put(statement, 210, 105, "2025年度")
        put(statement, 340, 122, "单位：元 币种：人民币")
        grid(
            statement,
            142,
            [
                ["项目", "2025年度", "2024年度"],
                ["营业收入", "250.00", "225.00"],
                ["净利润", "100.00", "90.00"],
                ["（二）稀释每股收益", "1.00", "0.90"],
            ],
        )
        put(statement, 210, 350, "母公司利润表")
        note = doc.new_page()
        put(note, 60, 60, issuer)
        put(note, 60, 80, "财务报表附注（续）")
        put(note, 60, 100, "2025年度")
        put(note, 60, 135, "重要会计政策及会计估计")
        put(note, 60, 160, "会计期间")
        put(note, 60, 185, "本集团会计年度釆用公历年度，即每年自1月1日起至12月31日止。")
        result = scan_income(doc.tobytes())
    if issuer_matches and audit_year == 2025:
        assert isinstance(result, CoveredStatement)
        assert "釆用" in result.period_witness.quote
        assert result.period_report_title_witness.page_no == 1
        assert result.inspect(["净利润"], 2025).cells[0].yuan == Decimal("100.00")
    else:
        assert isinstance(result, ScanFailure)
        assert result.reason == "unproven_calendar_columns"


@pytest.mark.parametrize(
    ("heading", "covered"),
    [
        ("7、控制的判断标准和合并财务报表的编制方法", True),
        ("7、企业合并", False),
        ("", False),
    ],
)
def test_parent_calendar_requires_group_consolidation_period_alignment(heading, covered):
    result = scan_income(
        income_with_calendar_policy(
            policies=("本公司自公历1月1日至12月31日止为一个会计年度。",),
            consolidation_heading=heading,
        )
    )
    if covered:
        assert isinstance(result, CoveredStatement)
        assert [region.page_no for region in result.period_support] == [3, 4, 4, 4, 4]
        assert result.inspect(["净利润"], 2025).cells[0].yuan == Decimal("100.00")
    else:
        assert isinstance(result, ScanFailure)
        assert result.reason == "unproven_calendar_columns"


@pytest.mark.parametrize("variant", ["valid", "restated", "wrong_year", "overlay", "extra_amount"])
def test_underlined_statement_rebinds_each_page_without_mixing_amounts(variant):
    def right_aligned(page, right, y, text):
        width = (
            pymupdf.Font("helv").text_length(text, fontsize=10)
            if text.isascii()
            else len(text) * 10
        )
        put(page, right - width, y, text)

    with pymupdf.open() as document:
        for index in range(3):
            page = document.new_page(width=595, height=842)
            put(page, 225, 58, "某某泵业2025年度报告")
            put(page, 230, 87, "某某泵业股份有限公司")
            put(
                page,
                220,
                102,
                ("合并资产负债表", "合并资产负债表（续）", "母公司资产负债表")[index],
            )
            if index == 2:
                continue
            put(page, 220, 117, "2025年12月31日")
            put(page, 220, 134, "（金额单位：人民币百万元）")
            current_right, prior_right = (420, 535) if index == 0 else (438, 535)
            for right, year in ((current_right, 2025), (prior_right, 2024)):
                if year == 2024 and index == 1 and variant == "wrong_year":
                    year = 2023
                right_aligned(page, right, 162, f"{year}年")
                right_aligned(page, right, 178, "12月31日")
                width = len("12月31日") * 10
                page.draw_line((right - width, 179), (right - 1, 179), width=0.5)
            if index == 0:
                put(page, 271, 177, "附注")
            if variant == "restated":
                right_aligned(page, prior_right, 196, "（已重述）")
            if index == 0:
                put(page, 77, 220, "流动资产")
                put(page, 90, 242, "货币资金")
                put(page, 271, 242, "五、1")
                right_aligned(page, current_right, 242, "250")
                right_aligned(page, prior_right, 242, "225")
                put(page, 77, 270, "资产总计")
            else:
                put(page, 77, 270, "负债和股东权益总计")
            right_aligned(page, current_right, 270, "1,123")
            right_aligned(page, prior_right, 270, "1,001")
            for right in (current_right, prior_right):
                page.draw_line((right - 70, 275), (right - 1, 275), width=0.5)
            if variant == "overlay" and index == 0:
                pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 500, 3), False)
                pixmap.clear_with(0)
                page.insert_image(
                    pymupdf.Rect(350, 266, 535, 268),
                    pixmap=pixmap,
                    keep_proportion=False,
                )
            if variant == "extra_amount" and index == 0:
                right_aligned(page, current_right, 273, "999")
            put(page, 77, 744, "后附的财务报表附注为本财务报表的组成部分。")
            put(page, 290, 778, str(index + 1))
        result = scan(document.tobytes())
    if variant == "wrong_year":
        assert result == ScanFailure("unproven_underlined_continuation", 2)
    elif variant == "overlay":
        assert result == ScanFailure("image_intersects_statement", 1)
    elif variant == "extra_amount":
        assert isinstance(result, ScanFailure)
        assert result.reason in {"ambiguous_underlined_table_row", "unbound_underlined_table_text"}
    else:
        assert isinstance(result, CoveredStatement)
        assert result.grid_pages == (1, 2)
        assert result.currency_witness.quote == "（金额单位：人民币百万元）"
        assert result.inspect(["资产总计"], 2025).cells[0].yuan == Decimal("1123000000")
        assert result.inspect(["负债和股东权益总计"], 2025).cells[0].page == 2
        prior = result.inspect(["资产总计"], 2024)
        if variant == "restated":
            assert prior.status == "comparative_period_restated"
            assert not prior.cells
        else:
            assert prior.cells[0].yuan == Decimal("1001000000")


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


@pytest.mark.parametrize("alias", ["本年", "本年度", "本期", "下年度"])
def test_current_year_alias_is_bound_to_the_full_annual_window(alias):
    result = scan_income(
        income_with_glossary(
            f"报告期、本报告期、{alias}\n指\n2025年1月1日至2025年12月31日",
        )
    )
    if alias == "下年度":
        assert isinstance(result, ScanFailure)
        assert result.reason == "unproven_calendar_columns"
    else:
        assert isinstance(result, CoveredStatement)
        assert alias in result.period_witness.quote


@pytest.mark.parametrize("end,months", [("12月31日", 12), ("12月30日", 12), ("12月31日", 11)])
def test_trailing_period_must_describe_exactly_the_calendar_year(end, months):
    result = scan_income(
        income_with_glossary(
            f"报告期、本报告期\n指\n截至2025年{end}止的{months}个月",
        )
    )
    if end == "12月31日" and months == 12:
        assert isinstance(result, CoveredStatement) and result.years == (2025, 2024)
    else:
        assert isinstance(result, ScanFailure)
        assert result.reason == "unproven_report_period_declaration"


@pytest.mark.parametrize("adjustment", [True, False])
def test_nested_statement_name_requires_physical_restatement_table_before_ignoring(adjustment):
    native = income_with_glossary(local_caption=True)
    with pymupdf.open(stream=native, filetype="pdf") as document:
        page = document.new_page()
        top = ["项目", "注", "2024年度", "调整", "2024年度(重述后)"]
        if not adjustment:
            top[-1] = "2023年度"
        grid(
            page,
            135,
            [
                top,
                ["营业成本", "合并利润表", "50.00", "2.00", "52.00"],
                ["营业成本", "母公司利润表", "40.00", "1.00", "41.00"],
            ],
            xs=(55, 150, 251, 339, 425, 559),
        )
        result = scan_income(document.tobytes())
    if not adjustment:
        assert result == ScanFailure("missing_or_ambiguous_boundary")
        return
    assert isinstance(result, CoveredStatement)
    assert result.inspect(("净利润",), 2025).cells[0].yuan == Decimal("100.00")
    prior = result.inspect(("净利润",), 2024)
    assert prior.status == "comparative_period_restated" and not prior.cells


@pytest.mark.parametrize("paired_periods", [True, False])
def test_balance_restatement_schedule_requires_matching_opening_dates_for_both_scopes(
    paired_periods,
):
    with pymupdf.open(stream=balance_with_note_and_glossary("附注"), filetype="pdf") as document:
        page = document.new_page(width=690, height=842)
        put(page, 60, 105, "会计政策调整的影响")
        grid(
            page,
            135,
            [
                ["受重要影响的报表项目名称", "合并资产负债表", "", "母公司资产负债表", ""],
                [
                    "",
                    "2025年1月1日",
                    "2024年1月1日",
                    "2025年1月1日",
                    "2024年1月1日" if paired_periods else "2023年1月1日",
                ],
                ["递延所得税资产", "18.00", "15.00", "12.00", "10.00"],
            ],
            xs=(35, 195, 310, 425, 540, 655),
        )
        result = scan(document.tobytes())
    if not paired_periods:
        assert result == ScanFailure("missing_or_ambiguous_boundary")
        return
    assert isinstance(result, CoveredStatement)
    assert result.inspect(("货币资金",), 2025).cells[0].yuan == Decimal("1000000")
    assert result.inspect(("货币资金",), 2024).status == "comparative_period_restated"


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
