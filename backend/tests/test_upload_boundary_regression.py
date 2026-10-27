"""已曝光原件的费用层级、递延收入分层与附注组成项准入。"""

import json
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.authority import table_authority
from app.facts.extractor import extract_table
from app.facts.models import Scope
from app.facts.source_snapshot import restore_source
from app.ingest.pdf_context import annotate_pdf_context


@pytest.fixture
def originals():
    raw = json.loads(
        (Path(__file__).parent / "fixtures/p2/upload-boundary-regression.json").read_bytes()
    )
    return {k: restore_source(v["payload"], v["digest"]) for k, v in raw.items()}, raw


def table(originals, ticker, ordinal):
    return next(t for t in originals[0][ticker].tables if t.ordinal == ordinal)


@pytest.mark.parametrize("ordinal", [142, 152])
def test_proven_cost_component_is_not_operating_expense_total(originals, ordinal):
    result = extract_table(table(originals, "CVX", ordinal), scope=Scope.CONSOLIDATED)
    assert not [c for c in result.candidates if c.metric_code == "total_operating_expenses"]


def test_real_operating_expense_totals_are_preserved(originals):
    result = extract_table(table(originals, "RBRK", 105), scope=Scope.CONSOLIDATED)
    assert {c.value for c in result.candidates if c.metric_code == "total_operating_expenses"} == {
        Decimal("1399730"),
        Decimal("1754828"),
        Decimal("789436"),
    }


def test_deferred_revenue_has_explicit_current_and_noncurrent_codes(originals):
    result = extract_table(table(originals, "RBRK", 103), scope=Scope.CONSOLIDATED)
    for code, expected in {
        "deferred_revenue_current": {2026: "1068754", 2025: "777135"},
        "deferred_revenue_noncurrent": {2026: "776547", 2025: "642370"},
    }.items():
        selected = [c for c in result.candidates if c.metric_code == code]
        assert {(c.period_end.year, c.value) for c in selected} == {
            (year, Decimal(value)) for year, value in expected.items()
        }
        assert all(
            c.period_start is None and c.period_end.month == 1 and c.period_end.day == 31
            for c in selected
        )
    assert not [c for c in result.candidates if c.metric_code == "deferred_revenue"]


@pytest.mark.parametrize("ticker,ordinal", [("CVX", 183), ("CVX", 186), ("RBRK", 159)])
def test_subset_table_never_emits_full_statement_metrics_without_primary(
    originals, ticker, ordinal
):
    result = extract_table(table(originals, ticker, ordinal), scope=Scope.CONSOLIDATED)
    assert not result.candidates
    assert result.gaps


def test_stock_compensation_is_note_even_with_inherited_statement_title(originals):
    assert table_authority(table(originals, "RBRK", 159)) == "note"


def test_embedded_statement_mention_is_not_a_pdf_title(originals):
    t = table(originals, "RBRK", 159)
    t.title = None
    annotate_pdf_context(t, originals[1]["RBRK"]["page110"])
    assert t.title is None


def test_real_consolidated_payables_are_preserved(originals):
    result = extract_table(table(originals, "CVX", 156), scope=Scope.CONSOLIDATED)
    assert {c.value for c in result.candidates if c.metric_code == "accounts_payable"} == {
        Decimal("19280"),
        Decimal("22079"),
    }


def test_cost_partition_mismatch_never_authorizes_a_total(originals):
    t = table(originals, "CVX", 152)
    t.grid[12][6] = "999999"
    result = extract_table(t, scope=Scope.CONSOLIDATED)
    assert not [c for c in result.candidates if c.metric_code == "total_operating_expenses"]


@pytest.mark.parametrize(
    "code,context",
    [
        ("deferred_revenue", {"maturity": "current"}),
        ("deferred_revenue_total", {"maturity": "current"}),
        ("deferred_revenue_current", {"maturity": "noncurrent"}),
        ("deferred_revenue_noncurrent", {}),
        ("total_operating_expenses", {"expense_role": "component"}),
        ("research_and_development", {"subset": "stock_based_compensation"}),
    ],
)
def test_stored_source_context_rejects_incompatible_metric(code, context):
    from app.facts.source_semantics import stored_metric_source_reason

    assert stored_metric_source_reason(code, "Original source label", None, context)


def test_source_contexts_and_full_html_labels_survive_json(originals):
    import uuid

    from app.ingest.store import build_table_row

    for ticker, ordinal, row, field, value in [
        ("CVX", 152, "11", "expense_role", "component"),
        ("RBRK", 103, "17", "maturity", "current"),
        ("RBRK", 103, "19", "maturity", "noncurrent"),
        ("RBRK", 159, "5", "subset", "stock_based_compensation"),
    ]:
        stored = build_table_row(
            table(originals, ticker, ordinal), table_id=uuid.uuid4(), doc_id=uuid.uuid4()
        )
        quality = stored["extract_quality"]
        assert json.loads(json.dumps(quality)) == quality
        assert quality["source_metric_contexts"][row][field] == value
    assert (
        build_table_row(table(originals, "CVX", 152), table_id=uuid.uuid4(), doc_id=uuid.uuid4())[
            "extract_quality"
        ]["source_row_labels"]["11"]
        == "Operating expenses"
    )


@pytest.mark.parametrize(
    "code,ticker,ordinal,row,col,allowed",
    [
        ("deferred_revenue_current", "RBRK", 103, 17, 1, True),
        ("deferred_revenue", "RBRK", 103, 17, 1, False),
        ("research_and_development", "RBRK", 159, 5, 1, False),
        ("total_operating_expenses", "CVX", 152, 11, 6, False),
    ],
)
def test_grounded_suggestions_share_source_partition_rules(
    originals, code, ticker, ordinal, row, col, allowed
):
    from app.facts.llm_extractor import MetricSuggestion, SuggestionBatch, ground_suggestions

    values, gaps = ground_suggestions(
        table(originals, ticker, ordinal),
        SuggestionBatch(suggestions=[MetricSuggestion(metric_code=code, row=row, col=col)]),
        scope=Scope.CONSOLIDATED,
    )
    assert bool(values) is allowed
    assert bool(gaps) is not allowed


def test_legacy_unqualified_code_is_not_redefined_as_total():
    from app.facts.metric_dict import by_code, match_metric
    from app.facts.source_semantics import stored_metric_source_reason

    assert "legacy" in by_code("deferred_revenue").name_en
    assert match_metric("Total deferred revenue").code == "deferred_revenue_total"
    assert stored_metric_source_reason("deferred_revenue", "Deferred revenue", None, {})
