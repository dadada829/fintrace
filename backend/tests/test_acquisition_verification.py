"""Real persisted company-information layout and isolated section-boundary variations."""

import json
from pathlib import Path

import pytest

from app.acquisition.verification import report_cover_titles, report_issuer
from app.db.models.ingest import Block
from app.ingest.models import BlockKind, SourceKind


@pytest.mark.parametrize("section", ["actual", "absent", "contents_entry", "conflicting_cover"])
@pytest.mark.parametrize("code,expected_page", [("603195", 8), ("000001", 9)])
def test_real_stock_overview_after_cover_requires_company_section(section, code, expected_page):
    fixture = json.loads(
        (Path(__file__).parent / f"fixtures/acquisition/identity-{code}-v1.json").read_bytes()
    )
    blocks = [
        Block(
            page_no=b["page_no"],
            block_type=BlockKind(b["block_type"]),
            order_index=b["order_index"],
            text=b["text"],
        )
        for b in fixture["blocks"]
    ]
    if section == "absent":
        blocks = [b for b in blocks if b.block_type is not BlockKind.TITLE]
    elif section == "contents_entry":
        for b in blocks:
            b.block_type = BlockKind.PARA
    elif section == "conflicting_cover":
        blocks.insert(
            0,
            Block(
                page_no=1,
                block_type=BlockKind.PARA,
                order_index=0,
                text="股票代码：600519 股票上市交易所：上海证券交易所",
            ),
        )
    result = report_issuer(blocks, SourceKind.NATIVE_PDF)
    if section == "actual":
        assert result.identity is not None
        assert (result.identity.namespace, result.identity.value) == (
            "cn-sse" if code == "603195" else "cn-szse",
            code,
        )
        assert any(e.page == expected_page for e in result.evidence)
    else:
        assert result.identity is None


@pytest.mark.parametrize("case", ["actual", "outside_section", "missing_exchange", "conflict"])
def test_retained_company_table_uses_the_same_section_boundary(case):
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/acquisition/identity-832885-v1.json").read_bytes()
    )
    blocks = [Block(**b) for b in fixture["blocks"]]
    for block in blocks:
        block.block_type = BlockKind(block.block_type)
    text = " ".join(cell["text"] for cell in fixture["table_cells"])
    if case == "outside_section":
        blocks = [b for b in blocks if b.page_no != 6 or b.block_type is not BlockKind.TITLE]
    elif case == "missing_exchange":
        text = ""
    elif case == "conflict":
        text += "\n股票上市交易所 上海证券交易所"
    result = report_issuer(
        blocks, SourceKind.NATIVE_PDF, table_texts={fixture["table_ordinal"]: text}
    )
    if case == "actual":
        assert result.identity is not None
        assert (result.identity.namespace, result.identity.value) == ("cn-bse", "832885")
    else:
        assert result.identity is None


@pytest.mark.parametrize("case", ["actual", "summary", "no_title", "conflicting_year"])
def test_split_cover_preserves_year_block_boundary(case):
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/acquisition/identity-832885-v1.json").read_bytes()
    )
    blocks = [Block(**b) for b in fixture["blocks"] if b["page_no"] == 1]
    if case == "summary":
        blocks.append(Block(page_no=1, text="摘要", order_index=99))
    elif case == "no_title":
        blocks = [b for b in blocks if b.text != "年度报告"]
    elif case == "conflicting_year":
        blocks.append(Block(page_no=1, text="2023", order_index=99))
    years = {t["fiscal_year"] for t in report_cover_titles(blocks)}
    if case == "actual":
        assert years == {2024}
    elif case == "conflicting_year":
        assert years == {2023, 2024}
    else:
        assert not years


@pytest.mark.parametrize(
    "case",
    [
        "actual",
        "page_marker",
        "outside_section",
        "other_page",
        "new_subsection",
        "conflict",
        "no_header",
    ],
)
def test_real_split_stock_overview_stays_with_its_heading_and_company_section(case):
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/acquisition/identity-603598-v1.json").read_bytes()
    )
    blocks = [Block(**b, order_index=i) for i, b in enumerate(fixture["blocks"])]
    for block in blocks:
        block.block_type = BlockKind(block.block_type)
    row = next(b for b in blocks if "603598" in (b.text or ""))
    if case == "page_marker":
        row.text = "A 股 上海证券交易所 引力传媒 603598"
        blocks.append(Block(page_no=6, text="6 / 204", block_type=BlockKind.PARA))
    elif case == "outside_section":
        blocks = [b for b in blocks if b.block_type is not BlockKind.TITLE]
    elif case == "other_page":
        row.page_no = 7
    elif case == "new_subsection":
        blocks.insert(blocks.index(row), Block(page_no=6, text="六、其他资料"))
    elif case == "conflict":
        row.text += " A 股 深圳证券交易所 000001"
    elif case == "no_header":
        blocks = [b for b in blocks if "股票种类" not in (b.text or "")]
    result = report_issuer(blocks, SourceKind.NATIVE_PDF)
    if case in {"actual", "page_marker"}:
        assert result.identity is not None
        assert (result.identity.namespace, result.identity.value) == ("cn-sse", "603598")
        assert any(e.page == 6 for e in result.evidence)
    else:
        assert result.identity is None


@pytest.mark.parametrize("case", ["actual", "paragraph_only", "missing_table", "other_section"])
def test_real_merged_company_heading_retains_its_stock_table_boundary(case):
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/acquisition/identity-603993-v1.json").read_bytes()
    )
    blocks = [Block(**b) for b in fixture["blocks"]]
    for block in blocks:
        block.block_type = BlockKind(block.block_type)
    if case == "paragraph_only":
        for block in blocks:
            if "公司简介和主要财务指标" in (block.text or ""):
                block.block_type = BlockKind.PARA
    elif case == "other_section":
        for block in blocks:
            if "公司简介和主要财务指标" in (block.text or ""):
                block.text = "第四节 同业比较"
    rows = {}
    for cell in fixture["cells"]:
        rows.setdefault(cell["row_idx"], []).append(cell["raw_text"] or "")
    text = "\n".join(" ".join(cells) for cells in rows.values())
    result = report_issuer(
        blocks,
        SourceKind.NATIVE_PDF,
        table_texts={} if case == "missing_table" else {fixture["table_ordinal"]: text},
    )
    if case == "actual":
        assert result.identity is not None
        assert (result.identity.namespace, result.identity.value) == ("cn-sse", "603993")
        assert any(e.page == 16 for e in result.evidence)
    else:
        assert result.identity is None
