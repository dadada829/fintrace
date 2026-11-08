"""Real persisted company-information layout and isolated section-boundary variations."""

import json
from pathlib import Path

import pytest

from app.acquisition.verification import report_issuer
from app.db.models.ingest import Block
from app.ingest.models import BlockKind, SourceKind


@pytest.mark.parametrize("section", ["actual", "absent", "contents_entry", "conflicting_cover"])
def test_real_stock_overview_after_cover_requires_company_section(section):
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/acquisition/identity-603195-v1.json").read_bytes()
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
        assert (result.identity.namespace, result.identity.value) == ("cn-sse", "603195")
        assert any(e.kind == "cn-stock-overview" and e.page == 8 for e in result.evidence)
    else:
        assert result.identity is None
