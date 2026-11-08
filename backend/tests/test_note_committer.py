"""唯一入口必须先拦非法附注，不能让同值 duplicate 掩盖准入失败。"""

import uuid
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.facts.committer import commit_facts
from app.facts.extractor import extract_table
from app.ingest.store import build_table_row
from tests import test_note_semantics as note_fixtures

cases = note_fixtures.cases


@pytest.mark.parametrize("forged", [False, True])
async def test_note_validation_precedes_same_value_duplicate(cases, monkeypatch, forged):
    table, ref = cases[0]
    candidate = next(
        c for c in extract_table(table).candidates if c.source_cell == (ref["row"], ref["col"])
    )
    e = table.inline_source_evidence
    doc_id, entity_id, cell_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    metadata = build_table_row(table, table_id=uuid.uuid4(), doc_id=doc_id)["extract_quality"]
    cell = SimpleNamespace(
        cell_id=cell_id,
        norm_text=table.grid[ref["row"]][ref["col"]],
        raw_text="",
        value_num=candidate.value,
    )
    monkeypatch.setattr(
        "app.facts.committer._load_sources",
        AsyncMock(return_value={(table.ordinal, ref["row"], ref["col"]): (cell, uuid.uuid4())}),
    )
    monkeypatch.setattr(
        "app.facts.committer._load_note_tables", AsyncMock(return_value={table.ordinal: table})
    )
    gaps = []

    def add_gap(**fields):
        gaps.append(fields)
        return True

    monkeypatch.setattr("app.facts.committer._gap_writer", AsyncMock(return_value=add_gap))
    existing = SimpleNamespace(
        currency=candidate.currency,
        period_type=candidate.period_type.value,
        period_start=candidate.period_start,
        value_num=candidate.value,
        source_authority="statement",
        source_format="html_table",
        extractor="rule",
    )
    session = SimpleNamespace(
        flush=AsyncMock(),
        get=AsyncMock(
            side_effect=[
                SimpleNamespace(file_hash=e.source_sha256),
                SimpleNamespace(cik=e.scope_context["cik"]),
            ]
        ),
        execute=AsyncMock(
            side_effect=[
                SimpleNamespace(all=lambda: [(table.ordinal, table.extractor, metadata)]),
                SimpleNamespace(scalar_one_or_none=lambda: existing),
            ]
        ),
    )
    if forged:
        candidate = replace(candidate, source_authority="statement")
    result = await commit_facts(
        session, entity_id=entity_id, document_id=doc_id, candidates=[candidate]
    )
    assert result.written == 0
    if forged:
        assert result.duplicates == 0 and result.gaps == 1
        assert "authority_mismatch" in gaps[0]["reason"]
        assert session.execute.await_count == 1
    else:
        assert result.duplicates == 1 and result.gaps == 0
        assert session.execute.await_count == 2
