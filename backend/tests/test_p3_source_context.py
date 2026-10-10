"""公开真库捕获的 train/dev、HTML/PDF 来源回归；离线重放真实原格。"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.query import FactSource, FactView
from app.rag.facts_scope import ScopedFactView
from app.rag.hydration import (
    HydrationContext,
    HydrationFailure,
    HydrationSnapshot,
    LoadedBlock,
    LoadedCell,
    LoadedChunk,
    LoadedDocument,
    LoadedTable,
    hydrate_fact,
    hydrate_table_chunk,
)
from app.rag.rerank_stage import RankedItem

FIXTURE = Path(__file__).parent / "fixtures/p3/public-source-context-v1.json"


@pytest.fixture(scope="module")
def captured():
    import hashlib

    raw = FIXTURE.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == (
        "c8d2ca2daaaa3e61e172be1f2c26e4b1d6ef4d32bec6406df09978e5f5f1ae91"
    )
    return json.loads(raw)


def snapshot_from(raw):
    def rows(name, cls, uuids):
        result = []
        for source in raw[name]:
            values = dict(source)
            for key in uuids:
                values[key] = uuid.UUID(values[key]) if values[key] else None
            if name == "cells":
                values["value_num"] = (
                    Decimal(values["value_num"]) if values["value_num"] is not None else None
                )
                values["header_path"] = tuple(values["header_path"])
            result.append(cls(**values))
        return result

    return HydrationSnapshot(
        chunks={
            r.chunk_id: r for r in rows("chunks", LoadedChunk, ("chunk_id", "doc_id", "table_id"))
        },
        blocks=tuple(rows("blocks", LoadedBlock, ("doc_id",))),
        cells=tuple(rows("cells", LoadedCell, ("cell_id", "table_id"))),
        tables={r.table_id: r for r in rows("tables", LoadedTable, ("table_id", "doc_id"))},
        documents={r.doc_id: r for r in rows("documents", LoadedDocument, ("doc_id",))},
        table_anchors={
            (uuid.UUID(r["doc_id"]), r["ordinal"]): r["anchor"] for r in raw["table_anchors"]
        },
    )


def fact_from(raw):
    values = dict(raw["fact"])
    for key in ("fact_id", "entity_id"):
        values[key] = uuid.UUID(values[key])
    for key in ("period_start", "period_end"):
        values[key] = date.fromisoformat(values[key]) if values[key] else None
    for key in ("value", "confidence"):
        values[key] = Decimal(values[key])
    source = dict(values["source"])
    for key in ("cell_id", "chunk_id"):
        source[key] = uuid.UUID(source[key]) if source[key] else None
    values["source"] = FactSource(**source)
    return ScopedFactView(FactView(**values), uuid.UUID(raw["doc_id"]), raw["file_hash"])


@pytest.mark.parametrize("sample_index", range(3))
@pytest.mark.parametrize("mode", ["fact_only", "with_rows"])
def test_actual_fact_context_survives_both_load_paths(captured, sample_index, mode):
    sample = captured["samples"][sample_index]
    assert sample["split"] in ("train", "dev")
    snapshot = snapshot_from(sample["modes"][mode]["snapshot"])
    context = HydrationContext(frozenset(snapshot.documents), captured["parser_version"])
    for raw, expected in zip(sample["facts"], sample["modes"][mode]["delivered"], strict=True):
        fact = fact_from(raw)
        result = hydrate_fact(fact, snapshot, context)
        assert result.item is not None and result.failure is None
        item = result.item
        assert json.loads(json.dumps(asdict(item.fragment), default=str)) == expected["primary"]
        assert (
            json.loads(json.dumps([asdict(f) for f in item.context_fragments], default=str))
            == (expected["context"])
        )
        assert item.context_fragments
        raw_cell = snapshot.cell_by_id(fact.fact.source.cell_id)
        assert raw_cell is not None
        table = snapshot.tables[raw_cell.table_id]
        for fragment in item.context_fragments:
            loc = fragment.locators[0]
            cell = next(
                c
                for c in snapshot.cells
                if c.table_id == table.table_id
                and (c.row_idx, c.col_idx) == (loc.row_idx, loc.col_idx)
            )
            assert fragment.quote == (cell.raw_text or cell.norm_text).strip()
            assert fragment.document_hash == fact.file_hash and fragment.doc_id == fact.doc_id
            assert cell.row_idx == raw_cell.row_idx or cell.is_header


@pytest.mark.parametrize("sample_index", range(3))
def test_actual_row_delivery_includes_only_original_header_quotes(captured, sample_index):
    sample = captured["samples"][sample_index]
    snapshot = snapshot_from(sample["modes"]["with_rows"]["snapshot"])
    context = HydrationContext(frozenset(snapshot.documents), captured["parser_version"])
    for chunk in snapshot.chunks.values():
        ranked = RankedItem(
            chunk_id=chunk.chunk_id,
            text=chunk.text,
            pre_rerank_rank=1,
            rrf_score=0.1,
            rerank_score=None,
            rerank_rank=None,
            scoring_source="rrf",
        )
        result = hydrate_table_chunk(chunk, ranked, snapshot, context)
        assert result.item is not None and result.failure is None
        item = result.item
        assert item.context_fragments
        headers = snapshot.header_cells(chunk.table_id)
        assert {f.quote for f in item.context_fragments} == {
            (c.raw_text or c.norm_text).strip()
            for c in headers
            if (c.raw_text or c.norm_text or "").strip() and c.row_idx != chunk.row_idx
        }
        assert "常见问法" not in " ".join(f.quote for f in item.context_fragments)


def test_actual_metadata_cannot_replace_deleted_context_or_bypass_hash(captured):
    sample = captured["samples"][0]
    snapshot = snapshot_from(sample["modes"]["fact_only"]["snapshot"])
    fact = fact_from(sample["facts"][0])
    context = HydrationContext(frozenset(snapshot.documents), captured["parser_version"])
    only_number = replace(
        snapshot, cells=tuple(c for c in snapshot.cells if c.cell_id == fact.fact.source.cell_id)
    )
    result = hydrate_fact(fact, only_number, context)
    assert result.item is not None and result.item.context_fragments == ()
    assert fact.fact.label and only_number.cells[0].header_path
    result = hydrate_fact(replace(fact, file_hash="0" * 64), snapshot, context)
    assert result.failure is HydrationFailure.HASH_MISMATCH and result.item is None
