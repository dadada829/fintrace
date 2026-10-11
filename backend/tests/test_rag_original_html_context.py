"""真实 SEC 原表节点与美的多格行标签：原文恢复及拒绝边界。"""

from __future__ import annotations

import hashlib
import json
import uuid
from copy import deepcopy
from pathlib import Path

import pytest

from app.rag.hydration import (
    HydrationSnapshot,
    LoadedCell,
    LoadedDocument,
    LoadedTable,
    attach_original_pdf_context,
)
from app.rag.original_html import read_html_regions
from tests.test_rag_original_pdf_context import pab_replay

FIXTURE = Path(__file__).parent / "fixtures/p3/original-source-context-v1"
DOC = uuid.UUID(int=24)
TABLE = uuid.UUID(int=48)


def original(name="aapl-2025"):
    raw = (FIXTURE / (name + "-original-statement.html")).read_bytes()
    meta = json.loads((FIXTURE / (name + "-original-statement.json")).read_bytes())
    assert hashlib.sha256(raw).hexdigest() == meta["fixture_sha256"]
    return raw, meta


@pytest.mark.parametrize(
    "name,date", [("aapl-2025", "September 27,2025"), ("tsla-2024", "December 31,2024")]
)
def test_actual_native_date_preserves_node_boundaries_and_original_colspan(name, date):
    raw, meta = original(name)
    regions = read_html_regions(raw, source_sha256=meta["fixture_sha256"])
    dates = [r for r in regions if r.quote == date]
    assert len(dates) == 1
    assert dates[0].table_ordinal == 0  # 派生的单个原表，不伪装整份原件的序号。
    assert dates[0].col_span > 1
    assert dates[0].row_idx is not None and dates[0].col_idx is not None


@pytest.mark.parametrize("fault", ["wrong_hash", "changed_bytes", "bad_digest"])
def test_native_html_refuses_wrong_original(fault):
    raw, meta = original()
    digest = meta["fixture_sha256"]
    if fault == "wrong_hash":
        digest = "0" * 64
    elif fault == "changed_bytes":
        raw += b"tampered"
    else:
        digest = "not-a-hash"
    with pytest.raises(ValueError, match="original_source_"):
        read_html_regions(raw, source_sha256=digest)


@pytest.mark.asyncio
async def test_native_loader_reads_only_allowed_selected_cell_context():
    raw, meta = original()
    cell = LoadedCell(
        uuid.UUID(int=1),
        TABLE,
        1,
        3,
        "September 27, 2025",
        "September 27, 2025",
        None,
        (),
        None,
        None,
        True,
    )
    snapshot = HydrationSnapshot(
        {},
        (),
        (cell,),
        {TABLE: LoadedTable(TABLE, DOC, 0, None, None, None, None, None, None)},
        {DOC: LoadedDocument(DOC, meta["fixture_sha256"], 1)},
        {},
    )
    calls = []

    async def loader(doc_id, source_sha256):
        calls.append(doc_id)
        return raw

    forbidden = await attach_original_pdf_context(snapshot, loader, {uuid.UUID(int=99)})
    assert not calls and not forbidden.original_html_cells
    allowed = await attach_original_pdf_context(snapshot, loader, {DOC})
    assert calls == [DOC]
    assert len(allowed.original_html_cells) == 1
    assert allowed.original_html_cells[DOC, 0, 1, 3].quote == "September 27,2025"
    assert not allowed.context_warnings


@pytest.mark.parametrize(
    "fixture_name",
    ["apple-native-node-delivered-source.json", "midea-compound-label-delivered-source.json"],
)
def test_actual_original_nodes_and_compound_labels_cover_failed_delivery(fixture_name):
    data, adapter, case = pab_replay(fixture_name)
    assert adapter.score(case, data["actual_bundle_before"])["group_numerator"] == 0
    bundle = deepcopy(data["actual_bundle_before"])
    for item in bundle["items"]:
        if item["source_type"] == "fact":
            item["source_fragments"] += data["actual_original_fragments"]
    assert adapter.score(case, bundle)["group_numerator"] == 1
    assert adapter.score(case, bundle)["complete"]


@pytest.mark.parametrize(
    "fixture_name",
    ["apple-native-node-delivered-source.json", "midea-compound-label-delivered-source.json"],
)
@pytest.mark.parametrize(
    "fault", ["hash", "locator", "missing_header", "missing_label", "punctuation"]
)
def test_original_context_cannot_cover_wrong_quote_location_or_missing_parts(fixture_name, fault):
    data, adapter, case = pab_replay(fixture_name)
    bundle = deepcopy(data["actual_bundle_before"])
    fragments = deepcopy(data["actual_original_fragments"])
    if fault == "missing_header":
        fragments = [f for f in fragments if "2024" not in f["quote"] and "2025" not in f["quote"]]
    elif fault == "missing_label":
        fragments = [
            f
            for f in fragments
            if "Total assets" not in f["quote"] and "货币资金" not in f["quote"]
        ]
        # 原始交付也有其中一块标签；必须同时删除，验证不能用另一半蒙混。
        for item in bundle["items"]:
            item["source_fragments"] = [
                f
                for f in item["source_fragments"]
                if "Total assets" not in f["quote"] and "货币资金" not in f["quote"]
            ]
    for fragment in fragments:
        if fault == "hash":
            fragment["document_hash"] = "0" * 64
        elif fault == "locator":
            for loc in fragment["locators"]:
                if loc["page_no"] is not None:
                    loc["page_no"] = 1
                else:
                    loc["table_ordinal"] = 999
        elif fault == "punctuation":
            fragment["quote"] = fragment["quote"].replace(",", ";") + "!"
            # 保留旧哈希，错误片段不能被接受。
    for item in bundle["items"]:
        if item["source_type"] == "fact":
            item["source_fragments"] += fragments
    assert adapter.score(case, bundle)["group_numerator"] == 0
