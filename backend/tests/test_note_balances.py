"""B1 的真实开发案例与已转开发的失败样本；不计独立验证。"""

import copy
import json
import uuid
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.facts.committer import _load_note_tables
from app.facts.note_semantics import qualify_note
from app.facts.source_snapshot import freeze_source, restore_source
from app.ingest.parser import parse_html_filing
from app.ingest.store import build_cell_rows, build_table_row

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "docs/implementation/2026-10-31-other-b1-evidence"
REFERENCES = [
    ref
    for batch in ("development", "validation")
    for ref in json.loads((EVIDENCE / batch / "independent-expected.json").read_bytes())[
        "references"
    ]
]


@pytest.fixture(scope="module")
def sources():
    return {
        path: {t.ordinal: t for t in parse_html_filing((ROOT / path).read_bytes()).tables}
        for path in {r["source"] for r in REFERENCES}
    }


@pytest.mark.parametrize("reference", REFERENCES)
def test_real_b1_source_contract(sources, reference):
    ref = reference
    value, reason = qualify_note(
        sources[ref["source"]][ref["table_ordinal"]], ref["row"], ref["col"]
    )
    if not ref["expected_qualified"]:
        assert value is None
        return
    assert reason is None and value is not None
    assert (value.metric_code, value.value, value.unit, value.scale, value.currency) == (
        ref["metric_code"],
        Decimal(ref["value"]),
        ref["unit"],
        ref["scale"],
        ref["currency"],
    )
    assert value.period_end.isoformat() == ref["period_end"]
    assert value.period_start is None


@pytest.mark.parametrize(
    "change", ["missing", "legacy", "amount", "format", "scope", "other_intangible", "nil"]
)
def test_finite_net_needs_independent_raw_primary_boundary(sources, change):
    table = copy.deepcopy(sources["backend/var/samples/html/msft-10k.htm"][47])
    evidence = table.inline_source_evidence
    evidence.scope_context["balance_sources"] = copy.deepcopy(
        evidence.scope_context["balance_sources"]
    )
    if change == "missing":
        evidence.scope_context.pop("balance_sources")
    elif change == "legacy":
        evidence.schema_version = "inline-source-v2"
    for source in evidence.scope_context.get("balance_sources", []):
        if change == "other_intangible":
            source["grid"].append(["Indefinite-lived intangible assets", "", "1"])
        for cell in source["cells"]:
            binding = cell["bindings"][0]
            if change == "amount":
                binding["text"] = "1"
            attrs = dict(binding["attributes"])
            if change == "format":
                attrs["format"] = "unknown:format"
            elif change == "nil":
                binding["namespaces"]["alternate"] = "http://www.w3.org/2001/XMLSchema-instance"
                attrs["alternate:nil"] = "true"
            binding["attributes"] = list(attrs.items())
        if change == "scope":
            for node in source["contexts"].values():
                for context in node:
                    context["children"].append(
                        {
                            "tag": "xbrli:scenario",
                            "namespace": "http://www.xbrl.org/2003/instance",
                            "children": [],
                        }
                    )
    assert qualify_note(table, 12, 11)[1] == "intangible_scope_unproven"


def test_goodwill_year_row_does_not_override_source_date(sources):
    table = copy.deepcopy(sources["backend/var/samples/html-new/ko-10k.htm"][49])
    for row in table.grid:
        for col, text in enumerate(row):
            if text == "2025":
                row[col] = "2099"
    assert qualify_note(table, 17, 19)[1] == "period_conflict"


def test_raw_section_heading_is_required_for_generic_total(sources):
    table = copy.deepcopy(sources["backend/var/samples/other-a5/intc-2024.htm"][196])
    table.inline_source_evidence.scope_context["section_tables"] = []
    # 章节标题也可能由原始段落承载；同时撤去两种来源，证明不是只凭概念标签准入。
    for block in table.inline_source_evidence.scope_context["blocks"]:
        if "goodwill" in (block["text"] or "").casefold():
            block["text"] = ""
    assert qualify_note(table, 9, 7)[1] == "unsupported_type"


async def test_b1_scope_and_row_dates_survive_persistent_adapter(sources):
    for path, ordinal, row, col in [
        ("backend/var/samples/html/msft-10k.htm", 47, 12, 11),
        ("backend/var/samples/p3-public-source-completion-v1/orcl-2024.htm", 46, 7, 15),
        ("backend/var/samples/html-new/jd-20f.htm", 501, 11, 3),
    ]:
        table = sources[path][ordinal]
        table_id, doc_id = uuid.uuid4(), uuid.uuid4()
        record = SimpleNamespace(**build_table_row(table, table_id=table_id, doc_id=doc_id))
        cells = [SimpleNamespace(**c) for c in build_cell_rows(table, table_id=table_id)]
        session = SimpleNamespace(
            scalars=AsyncMock(
                side_effect=[
                    SimpleNamespace(all=lambda record=record: [record]),
                    SimpleNamespace(all=lambda cells=cells: cells),
                ]
            )
        )
        restored = (await _load_note_tables(session, doc_id, {ordinal}))[ordinal]
        assert qualify_note(restored, row, col)[1] is None


def test_v3_proofs_roundtrip_snapshot():
    parsed = parse_html_filing((ROOT / "backend/var/samples/html/msft-10k.htm").read_bytes())
    restored = restore_source(*freeze_source(parsed))
    table = next(t for t in restored.tables if t.ordinal == 47)
    assert table.inline_source_evidence.schema_version == "inline-source-v3"
    assert qualify_note(table, 12, 11)[1] is None


def test_proven_opening_date_row_is_not_lost_as_column_header(sources):
    from app.chunking.tables import ChunkType, chunk_table

    table = sources["backend/var/samples/p3-public-source-completion-v1/orcl-2024.htm"][46]
    assert table.header_rows == 2
    assert qualify_note(table, 2, 15)[1] is None
    assert any(
        chunk.chunk_type is ChunkType.ROW and chunk.row_idx == 2 for chunk in chunk_table(table)
    )
