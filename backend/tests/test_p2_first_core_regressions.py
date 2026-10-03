"""首次完整核心失败的原主表直接回归；不改 gold 数字、身份或分母。"""

from __future__ import annotations

import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.extractor import extract_table
from app.facts.llm_extractor import SuggestionBatch, ground_suggestions
from app.facts.models import Scope
from app.ingest.models import StatementKind
from app.ingest.parser import parse_html_filing
from app.ingest.quality import classify_and_score, match_anchors

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_development_tables import restored_table  # noqa: E402
from scripts.p2_gold_contract import GoldFact  # noqa: E402
from scripts.p2_gold_eval import as_candidate, score_case  # noqa: E402

FIXTURES = ROOT / "backend/tests/fixtures/p2/first-core-regressions-v1"


def record(document):
    return json.loads((FIXTURES / f"{document}.json").read_bytes())


def table_for(document, ordinal):
    return restored_table(
        next(t["table"] for t in record(document)["tables"] if t["table"]["ordinal"] == ordinal)
    )


def test_original_earnings_statement_is_classified_and_missing_twelve_identities_restored():
    data = record("pg-2024")
    table = table_for("pg-2024", 29)
    assert table.statement_kind is StatementKind.OTHER
    classify_and_score(table)
    assert table.statement_kind is StatementKind.INCOME_STATEMENT
    candidates = extract_table(table, scope=Scope.CONSOLIDATED).candidates
    missing = [f for f in data["facts"] if f["sources"][0]["table_ordinal"] == 29]
    assert len(missing) >= 12
    for fact in missing:
        gold = GoldFact.model_validate(fact)
        expected = as_candidate(fact)
        assert any(
            c.identity == expected.identity
            and c.value == Decimal(gold.value)
            and any(c.source_cell == (s.row, s.col) for s in gold.sources)
            for c in candidates
        ), gold.case_id
    table.title = "Consolidated Statements of Comprehensive Income"
    assert match_anchors(table)[1] != (table.title,)


def test_original_html_entry_attaches_title_before_statement_classification():
    entry = json.loads((FIXTURES / "pg-html-entry.json").read_bytes())
    for segment in entry["segments"]:
        assert hashlib.sha256(segment["text"].encode()).hexdigest() == segment["sha256"]
    parsed = parse_html_filing(
        ("<html><body>" + "".join(s["text"] for s in entry["segments"]) + "</body></html>").encode()
    )
    assert len(parsed.tables) == 1
    table = parsed.tables[0]
    assert table.title == "Consolidated Statements of Earnings"
    assert table.statement_kind is StatementKind.INCOME_STATEMENT
    candidates = extract_table(table, scope=Scope.CONSOLIDATED).candidates
    gold = [
        f
        for f in record("pg-2024")["facts"]
        if f["sources"][0]["table_ordinal"] == entry["original_table_ordinal"]
    ]
    assert len(gold) == 12
    for fact in gold:
        expected = as_candidate(fact)
        assert any(
            c.identity == expected.identity
            and c.value == Decimal(fact["value"])
            and any(c.source_cell == (s["row"], s["col"]) for s in fact["sources"])
            for c in candidates
        ), fact["case_id"]


def test_inventory_aggregate_uses_original_blank_label_concept_not_components():
    table = table_for("pep-2024", 35)
    assert table.grid[12][0] == ""
    candidates = extract_table(table, scope=Scope.CONSOLIDATED).candidates
    inventories = [c for c in candidates if c.metric_code == "inventories"]
    assert {(c.source_cell, c.value) for c in inventories} == {
        ((12, 3), Decimal("5306")),
        ((12, 9), Decimal("5334")),
    }
    # 只有小节名称而没有唯一原格概念时，空行不得成为合计，明细不得冒充总数。
    table.cell_concepts = {k: v for k, v in table.cell_concepts.items() if k[0] != 12}
    assert not any(
        c.metric_code == "inventories"
        for c in extract_table(table, scope=Scope.CONSOLIDATED).candidates
    )


def test_fullwidth_note_restores_all_original_consolidated_gold_sources():
    data = record("ashare-600887-2024")
    table = table_for("ashare-600887-2024", 149)
    assert table.grid[2][1] == "七（1）"
    candidates = extract_table(table, scope=Scope.CONSOLIDATED).candidates
    assert len(data["facts"]) == 24
    for fact in data["facts"]:
        expected = as_candidate(fact)
        assert any(
            c.identity == expected.identity
            and c.value == Decimal(fact["value"])
            and any(c.source_cell == (s["row"], s["col"]) for s in fact["sources"])
            for c in candidates
        ), fact["case_id"]
    batch = SuggestionBatch.model_validate(
        {"suggestions": [{"metric_code": "cash_and_equivalents", "row": 2, "col": 2}]}
    )
    grounded, gaps = ground_suggestions(table, batch, scope=Scope.CONSOLIDATED)
    assert len(grounded) == 1 and not gaps
    assert grounded[0].value == Decimal("25404255558.60")


@pytest.mark.parametrize("damage", ["unpaired", "value_column"])
def test_note_allowance_does_not_accept_damaged_notes_or_text_in_amount_column(damage):
    table = table_for("ashare-600887-2024", 149)
    if damage == "unpaired":
        table.grid[2][1] = "七（1)"
    else:
        table.grid[2][2] = "七（1）"
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    assert not any(c.source_cell == (2, 2) for c in result.candidates)
    if damage == "unpaired":
        assert not any(c.source_cell == (2, 3) for c in result.candidates)


def test_valid_parent_fact_does_not_answer_missing_consolidated_identity():
    data = record("ashare-600887-2024")
    gold = GoldFact.model_validate(data["facts"][0])
    parent = extract_table(table_for("ashare-600887-2024", 153), scope=Scope.PARENT).candidates
    candidate = next(
        c
        for c in parent
        if c.metric_code == gold.metric_code and str(c.period_end) == gold.period_end
    )
    actual = {
        **gold.model_dump(),
        "scope": "parent",
        "value": str(candidate.value),
        "source": {
            "table_ordinal": 153,
            "row": candidate.source_cell[0],
            "col": candidate.source_cell[1],
            "page": 91,
            "bbox": None,
        },
        "source_errors": [],
    }
    result = score_case(gold, [actual])
    assert result["status"] == "no_data" and not result["serious_errors"]
    # 同一 gold 原格被错误绑定为母公司口径，仍触发严重错口径。
    actual["source"] = gold.sources[0].model_dump()
    result = score_case(gold, [actual])
    assert result["status"] == "mismatch" and result["serious_errors"] == ["caliber_mismatch"]


def test_first_failure_fixture_bytes_are_immutable():
    for entry in json.loads((FIXTURES / "ledger.json").read_bytes()):
        raw = (FIXTURES / entry["file"]).read_bytes()
        assert len(raw) == entry["bytes"] and hashlib.sha256(raw).hexdigest() == entry["sha256"]
