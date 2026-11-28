"""茅台原页、平安银行失败交付的真实回放，以及原件/范围拒绝回归。"""

from __future__ import annotations

import json
import sys
import uuid
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest

from app.rag.evaluation import SourceType, _retrieval_items
from app.rag.hydration import (
    HydrationContext,
    HydrationSnapshot,
    LoadedBlock,
    LoadedCell,
    LoadedChunk,
    LoadedDocument,
    LoadedTable,
    RankingHydration,
    attach_original_pdf_context,
    hydrate_table_chunk,
)
from app.rag.original_pdf import read_pdf_regions, read_pdf_usd_presentation
from app.rag.query_analysis import ExplicitConstraints, analyze, disclosure_query
from app.rag.rerank_stage import RankedItem

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.p3_evidence_match import SourceCatalog
from scripts.p3_gold_contract import Case, content_sha256
from scripts.p3_public_preaccept import ActualAdapter

FIXTURE = Path(__file__).parent / "fixtures/p3/original-source-context-v1"
DOC = uuid.UUID("a99f3bcb-23a1-4b82-a6b0-b8c0cdba3f6a")


def original():
    data = json.loads((FIXTURE / "maotai-region.json").read_bytes())
    raw = (FIXTURE / "maotai-page7.pdf").read_bytes()
    assert content_sha256(raw) == data["fixture_pdf_sha256"]
    return data, raw


def test_original_native_text_preserves_actual_page_and_coordinates():
    data, raw = original()
    regions = read_pdf_regions(raw, source_sha256=data["fixture_pdf_sha256"], pages=frozenset({1}))
    page = next(r for r in regions if r.kind == "page")
    assert page.page_no == 1  # 仅原第七页的派生 PDF，未把页码伪装成整份报告。
    assert data["unit"]["quote"] in page.quote
    assert all(r.bbox[2] > r.bbox[0] and r.bbox[3] > r.bbox[1] for r in regions)
    assert any("公司主要业务是茅台酒及系列酒的生产与销售。" in r.quote for r in regions)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Our reporting currency, the U.S. Dollar.", True),
        ("We received money in U.S. Dollars.", False),
        ("Our reporting currency is USD. Our reporting currency is Canadian dollars.", False),
    ],
)
def test_pdf_currency_requires_native_presentation_evidence(text, expected):
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((50, 80), text)
        data = pdf.tobytes()
    region = read_pdf_usd_presentation(data, source_sha256=content_sha256(data))
    assert (region is not None) is expected
    if region is not None:
        assert region.page_no == 1 and region.quote == text


@pytest.mark.parametrize("fault", ["hash", "invalid_digest", "wrong_page", "zero_page"])
def test_wrong_original_hash_or_page_is_refused(fault):
    data, raw = original()
    digest = data["fixture_pdf_sha256"]
    pages = frozenset({1})
    if fault == "hash":
        raw += b"changed"
    elif fault == "invalid_digest":
        digest = "not-a-digest"
    else:
        pages = frozenset({2 if fault == "wrong_page" else 0})
    with pytest.raises(ValueError, match="original_source_"):
        read_pdf_regions(raw, source_sha256=digest, pages=pages)


def context_snapshot():
    data, _ = original()
    block = LoadedBlock(
        DOC, 1, "para", data["unit"]["quote"], 1, data["unit"]["locator"]["bbox"], None
    )
    return HydrationSnapshot(
        {}, (block,), (), {}, {DOC: LoadedDocument(DOC, data["fixture_pdf_sha256"], 1)}, {}
    )


@pytest.mark.asyncio
async def test_original_loader_cannot_read_outside_allowed_scope():
    calls = []

    async def loader(doc_id, digest):
        calls.append((doc_id, digest))
        return original()[1]

    snapshot = await attach_original_pdf_context(context_snapshot(), loader, {uuid.UUID(int=2)})
    assert not calls
    assert not snapshot.original_pages
    allowed = await attach_original_pdf_context(context_snapshot(), loader, {DOC})
    assert len(calls) == 1
    assert (DOC, 1) in allowed.original_pages
    assert not allowed.context_warnings


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["missing", "wrong_bytes"])
async def test_missing_or_corrupt_original_is_visible_and_never_quoted(fault):
    async def loader(doc_id, digest):
        return None if fault == "missing" else original()[1] + b"drift"

    snapshot = await attach_original_pdf_context(context_snapshot(), loader, {DOC})
    assert not snapshot.original_pages
    assert len(snapshot.context_warnings) == 1
    expected = "source_missing" if fault == "missing" else "integrity_failed"
    assert expected in snapshot.context_warnings[0]


def test_real_maotai_layout_paragraph_is_narrative_without_numeric_carrier():
    data, raw = original()
    table_id = uuid.UUID(int=18)
    chunk_id = uuid.UUID(int=63)
    actual = sorted(
        (c for c in data["cells"] if c["ordinal"] == 18 and c["row_idx"] == 63),
        key=lambda c: c["col_idx"],
    )
    quote = " ".join(c["raw_text"] for c in actual if c["raw_text"])
    cells = tuple(
        LoadedCell(
            uuid.UUID(c["cell_id"]),
            table_id,
            63,
            c["col_idx"],
            c["raw_text"],
            c["raw_text"],
            None,
            (),
            c["bbox"],
            7,
            False,
        )
        for c in actual
    )
    regions = tuple(
        replace(r, page_no=7)
        for r in read_pdf_regions(
            raw, source_sha256=data["fixture_pdf_sha256"], pages=frozenset({1})
        )
    )
    snapshot = HydrationSnapshot(
        {chunk_id: LoadedChunk(chunk_id, DOC, table_id, "row", quote, 63, None, None)},
        (),
        cells,
        {table_id: LoadedTable(table_id, DOC, 18, None, None, None, None, 7, None)},
        {DOC: LoadedDocument(DOC, data["original_source_sha256"], 1)},
        {},
        {(DOC, 7): regions},
    )
    context = HydrationContext(frozenset({DOC}), "actual-v2-parser")
    ranked = RankedItem(
        chunk_id, quote, 3, 0.03, rerank_score=0.8, rerank_rank=2, scoring_source="rerank"
    )
    result = hydrate_table_chunk(snapshot.chunks[chunk_id], ranked, snapshot, context)
    assert result.item is not None
    assert not result.item.numeric_cells
    parsed = analyze(
        "贵州茅台公司的主要业务是什么",
        explicit=ExplicitConstraints(allowed_doc_ids=frozenset({DOC})),
    )
    items, gaps = _retrieval_items(RankingHydration((result.item,), (), 1, False), parsed)
    assert not gaps
    assert len(items) == 1
    assert items[0].source_type is SourceType.NARRATIVE
    assert items[0].value is None
    assert items[0].pre_rerank_rank == 3
    assert items[0].final_rank == 2
    assert any(data["unit"]["quote"] in f.quote for f in items[0].source_fragments)
    # 缺少原页佐证时仍保留表格来源；不能仅凭文字长度改证据空间。
    without_page = replace(result.item, context_fragments=())
    fallback, _ = _retrieval_items(RankingHydration((without_page,), (), 1, False), parsed)
    assert fallback[0].source_type is SourceType.TABLE


class RecordedConnection:
    def __init__(self, data):
        self.data = data

    def execute(self, statement, parameters=None):
        if statement.startswith("SELECT doc_id"):
            records = self.data["documents"]
        elif statement.startswith("SELECT f.*"):
            records = self.data["fact_rows"]
        else:
            records = [self.data["relocated_cells"][parameters[0]]]
        return SimpleNamespace(fetchall=lambda: records, fetchone=lambda: records[0])


def pab_replay(fixture_name="pab-delivered-source.json"):
    data = json.loads((FIXTURE / fixture_name).read_bytes())
    for row in data["fact_rows"]:
        row["value_num"] = Decimal(row["value_num"])
    catalog = SourceCatalog.model_validate(data["catalog"])
    adapter = ActualAdapter(
        catalog, RecordedConnection(data), data["parser_version"], data["unit_bindings"]
    )
    return data, adapter, Case.model_validate(data["case"])


def test_actual_byd_empty_header_metadata_uses_only_delivered_original_period():
    data, adapter, case = pab_replay("byd-empty-header-delivered-source.json")
    assert not data["fact_rows"][0]["header_path"]
    before = adapter.score(case, data["actual_bundle_before"])
    assert before["group_numerator"] == 0
    assert any(
        "period_header" in reason for c in before["candidates"] for reason in c["miss_reasons"]
    )
    bundle = deepcopy(data["actual_bundle_before"])
    for item in bundle["items"]:
        if item["source_type"] == "fact":
            item["source_fragments"] += data["actual_original_fragments"]
    after = adapter.score(case, bundle)
    assert after["group_numerator"] == 1
    assert after["complete"]
    assert not data["fact_rows"][0]["header_path"]


@pytest.mark.parametrize("fault", ["hash", "page", "quote_hash", "missing_header", "wrong_value"])
def test_actual_byd_empty_header_cannot_be_replaced_by_guessed_or_wrong_context(fault):
    data, adapter, case = pab_replay("byd-empty-header-delivered-source.json")
    bundle = deepcopy(data["actual_bundle_before"])
    fragments = deepcopy(data["actual_original_fragments"])
    for fragment in fragments:
        if fault == "hash":
            fragment["document_hash"] = "0" * 64
        elif fault == "page":
            for loc in fragment["locators"]:
                loc["page_no"] = 1
        elif fault == "quote_hash":
            fragment["quote_hash"] = "0" * 64
    if fault == "missing_header":
        fragments = [f for f in fragments if "2024" not in f["quote"] and "2023" not in f["quote"]]
    for item in bundle["items"]:
        if item["source_type"] == "fact":
            item["source_fragments"] += fragments
            if fault == "wrong_value":
                item["value"] = "0"
    assert adapter.score(case, bundle)["group_numerator"] == 0


def test_actual_pab_failure_requires_delivered_original_label_and_period():
    data, adapter, case = pab_replay()
    before = adapter.score(case, data["actual_bundle_before"])
    assert before["group_numerator"] == 0
    bundle = deepcopy(data["actual_bundle_before"])
    for item in bundle["items"]:
        if item["source_type"] == "fact":
            item["source_fragments"] += data["actual_original_fragments"]
    after = adapter.score(case, bundle)
    assert after["group_numerator"] == 1
    assert after["complete"]


@pytest.mark.parametrize("fault", ["hash", "page", "quote_hash", "missing_header"])
def test_actual_pab_original_context_cannot_cover_wrong_source_or_missing_period(fault):
    data, adapter, case = pab_replay()
    bundle = deepcopy(data["actual_bundle_before"])
    fragments = deepcopy(data["actual_original_fragments"])
    for f in fragments:
        if fault == "hash":
            f["document_hash"] = "0" * 64
        elif fault == "page":
            for loc in f["locators"]:
                loc["page_no"] = 1
        elif fault == "quote_hash":
            f["quote_hash"] = "0" * 64
    if fault == "missing_header":
        fragments = [f for f in fragments if "2024" not in f["quote"] and "2023" not in f["quote"]]
    for item in bundle["items"]:
        if item["source_type"] == "fact":
            item["source_fragments"] += fragments
    assert adapter.score(case, bundle)["group_numerator"] == 0


@pytest.mark.parametrize(
    "query,expected",
    [
        (
            "What is Intel's revenue for FY2024? Also provide the disclosure for material risks.",
            "material risks.",
        ),
        ("2024年营业收入是多少，同时提供原文：公司主要业务及风险。", "公司主要业务及风险。"),
        ("What is revenue for FY2024? Also provide the disclosure", None),
        ("公司主要业务是什么", None),
        ("2024年营业收入是多少", None),
    ],
)
def test_disclosure_clause_keeps_full_numeric_constraints(query, expected):
    parsed = analyze(
        query,
        explicit=ExplicitConstraints(
            allowed_doc_ids=frozenset({DOC}),
            metric_code="revenue" if query.startswith("What") else None,
        ),
    )
    assert disclosure_query(parsed) == (expected or query)
    assert parsed.query == query
