from __future__ import annotations

import hashlib
from dataclasses import replace

import pymupdf
import pytest

from app.rag.a_share_statement import prove_statement_row, read_statement_windows
from app.rag.original_pdf import OriginalPdfRegion
from app.rag.original_source import OriginalSourceDigestError


def line(page, y, text, left=50, right=145, *, kind="line"):
    return OriginalPdfRegion(page, (left, y, right, y + 10), text, kind)


def page(n):
    return OriginalPdfRegion(n, (0, 0, 600, 840), "native text", "page")


def columns(n, y, left="2025年12月31日", right="2024年12月31日"):
    return [line(n, y, "项目"), line(n, y, left, 280, 350), line(n, y, right, 425, 495)]


def amounts(n, y, label):
    return [
        line(n, y, label),
        line(n, y, "200.00", 330, 388, kind="word"),
        line(n, y, "150.00", 490, 533, kind="word"),
    ]


def balance_stub(*, repeat=False):
    start = [
        page(5),
        line(5, 660, "1、合并资产负债表"),
        line(5, 690, "2025年12月31日"),
        line(5, 710, "单位：元 币种：人民币"),
        *columns(5, 735),
    ]
    continuation = [
        page(6),
        *(columns(6, 70) if repeat else []),
        *amounts(6, 90, "货币资金"),
        *amounts(6, 112, "应收账款"),
    ]
    return {5: start, 6: continuation}


def prove_balance(pages):
    return prove_statement_row(
        pages,
        kind="balance_sheet",
        page=6,
        boxes=(line(6, 112, "200.00", 330, 388).bbox, line(6, 112, "150.00", 490, 533).bbox),
        labels=frozenset({"应收账款"}),
        presentation=None,
    )


@pytest.mark.parametrize("repeat", [False, True])
def test_footer_header_binds_both_columns_from_native_source(repeat):
    result = prove_balance(balance_stub(repeat=repeat))
    assert result is not None
    assert result.headers == ("2025年12月31日", "2024年12月31日")
    assert result.label[0].page_no == 6 and result.witnesses[0].page_no == 5
    assert (result.unit, result.scale) == ("元", 1)


@pytest.mark.parametrize(
    "conflict",
    [
        "parent",
        "notes",
        "currency",
        "scale",
        "header_shift",
        "header_swap",
        "duplicate_amount",
        "wrong_label",
        "missing_first_row",
        "statement_closed",
        "other_year",
    ],
)
def test_rebind_fails_closed_on_incompatible_source_evidence(conflict):
    pages = balance_stub(repeat=conflict in {"header_shift", "header_swap"})
    if conflict == "parent":
        pages[6].append(line(6, 98, "母公司资产负债表"))
    elif conflict == "notes":
        pages[6].append(line(6, 98, "七、财务报表附注"))
    elif conflict == "currency":
        pages[6].append(line(6, 75, "币种：美元"))
    elif conflict == "scale":
        pages[6].append(line(6, 75, "单位：万元"))
    elif conflict == "header_shift":
        pages[6][2] = line(6, 70, "2025年12月31日", 300, 370)
    elif conflict == "header_swap":
        pages[6][2:4] = columns(6, 70, "2024年12月31日", "2025年12月31日")[1:]
    elif conflict == "duplicate_amount":
        pages[6].append(line(6, 112, "245.00", 340, 398, kind="word"))
    elif conflict == "wrong_label":
        pages[6][-3] = replace(pages[6][-3], quote="其他应收账款")
    elif conflict == "missing_first_row":
        pages[6][1] = replace(pages[6][1], quote="附注中的货币资金")
    elif conflict == "statement_closed":
        pages[6].append(line(6, 98, "负债和所有者权益总计"))
    elif conflict == "other_year":
        pages[5][2] = replace(pages[5][2], quote="2024年12月31日")
    assert prove_balance(pages) is None


def test_detached_cash_caption_uses_next_page_columns_but_not_parent_boundary():
    pages = {
        7: [page(7), line(7, 720, "合并现金流量表"), line(7, 740, "2025年1—12月")],
        8: [
            page(8),
            line(8, 60, "单位：元"),
            line(8, 60, "币种：人民币", 450, 535),
            *columns(8, 77, "2025年度", "2024年度"),
            *amounts(8, 95, "经营活动产生的现金流量净额"),
        ],
    }
    params = {
        "kind": "cash_flow",
        "page": 8,
        "boxes": (pages[8][-2].bbox, pages[8][-1].bbox),
        "labels": frozenset({"经营活动产生的现金流量净额"}),
        "presentation": None,
    }
    result = prove_statement_row(pages, **params)
    assert result is not None and result.headers[0] == "2025年1月1日至2025年12月31日"
    pages[8].insert(1, line(8, 45, "母公司现金流量表"))
    assert prove_statement_row(pages, **params) is None


def test_window_nominates_rows_only_before_the_next_physical_heading():
    with pymupdf.open() as pdf:
        first = pdf.new_page()
        first.insert_text((80, 730), "1、合并现金流量表", fontname="china-s")
        second = pdf.new_page()
        second.insert_text((80, 400), "母公司现金流量表", fontname="china-s")
        binary = pdf.tobytes()
    digest = hashlib.sha256(binary).hexdigest()
    (window,) = read_statement_windows(binary, source_sha256=digest, kind="cash_flow")
    assert window.contains(2, [80, 100, 100, 120])
    assert not window.contains(2, [80, 450, 100, 480])
    assert not window.contains(1, [80, 600, 100, 620])
    with pytest.raises(OriginalSourceDigestError):
        read_statement_windows(binary, source_sha256="0" * 64, kind="cash_flow")


@pytest.mark.parametrize("repeat", [False, True])
@pytest.mark.parametrize("wrapped", [False, True])
def test_profit_continuation_binds_heading_year_with_or_without_a_repeated_header(repeat, wrapped):
    pages, params = income_break(repeat=repeat, wrapped=wrapped)
    proof = prove_statement_row(pages, **params)
    assert proof is not None
    assert proof.headers == ("2025年1月1日至2025年12月31日", "2024年1月1日至2024年12月31日")
    assert all(part.page_no == 10 for part in proof.label)
    assert len(proof.label) == (2 if wrapped else 1)
    assert proof.witnesses[0].page_no == 9


def income_break(*, repeat=True, wrapped=False):
    label = "四、利润总额（亏损总额以“-”号填列）"
    next_page = [
        page(10),
        *(columns(10, 67, "2025年度", "2024年度") if repeat else []),
        *amounts(10, 100, "营业利润"),
        *amounts(10, 139, label),
        line(10, 620, "母公司利润表"),
    ]
    if wrapped:
        next_page[-4:-3] = [
            line(10, 135, "四、利润总额（亏损总额以“-”号填"),
            line(10, 146, "列）"),
        ]
    return {
        9: [
            page(9),
            line(9, 240, "合并利润表"),
            line(9, 255, "2025 年1—12 月"),
            line(9, 275, "单位：元 币种：人民币"),
            *columns(9, 295, "2025年度", "2024年度"),
            *amounts(9, 760, "营业成本"),
        ],
        10: next_page,
    }, {
        "kind": "income_statement",
        "page": 10,
        "boxes": (line(10, 139, "200.00", 330, 388).bbox, line(10, 139, "150.00", 490, 533).bbox),
        "labels": frozenset({label.replace("“", '"').replace("”", '"')}),
        "presentation": None,
        "wrapped_label_bbox": (47, 132, 150, 157) if wrapped else None,
    }


@pytest.mark.parametrize(
    "conflict",
    [
        "parent",
        "wrong_year",
        "wrong_column_edges",
        "parent_inside_label",
        "wrong_sign_tail",
        "missing_caption",
    ],
)
def test_profit_continuation_rejects_incompatible_native_proof(conflict):
    pages, params = income_break(wrapped=True)
    if conflict == "parent":
        pages[10].append(line(10, 120, "母公司利润表"))
    elif conflict == "parent_inside_label":
        pages[10].append(line(10, 144, "母公司利润表", 200, 300))
    elif conflict == "wrong_year":
        pages[10][2] = line(10, 67, "2026年度", 280, 350)
    elif conflict == "wrong_column_edges":
        pages[9][-1] = line(9, 760, "150.00", 490, 548, kind="word")
    elif conflict == "wrong_sign_tail":
        part_index = next(i for i, r in enumerate(pages[10]) if r.quote == "列）")
        pages[10][part_index] = line(10, 146, "归母）")
    elif conflict == "missing_caption":
        pages[9].pop(2)
    assert prove_statement_row(pages, **params) is None
