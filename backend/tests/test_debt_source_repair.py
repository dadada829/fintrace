"""借款完整口径先于权威度；拒绝租赁混合值与无证据的强制覆盖。"""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.facts.committer import _existing_source_rejection
from app.facts.source_semantics import metric_source_reason, stored_metric_source_reason


@pytest.mark.parametrize(
    "code", ["long_term_debt", "long_term_debt_current", "long_term_debt_total"]
)
@pytest.mark.parametrize(
    "concept",
    [
        "LongTermDebtAndCapitalLeaseObligationsCurrent",
        "us-gaap:LongTermDebtAndCapitalLeaseObligations",
        "LongTermDebtAndFinanceLeasesNoncurrent",
        "LongTermDebtAndFinanceLeaseObligationsCurrent",
    ],
)
def test_short_display_label_cannot_hide_debt_and_lease_concept(code, concept):
    assert metric_source_reason(code, "Long-term debt", concept)
    assert stored_metric_source_reason(code, "Long-term debt", {"concept": concept})


@pytest.mark.parametrize(
    "code,label,concept",
    [
        ("long_term_debt", "Long-term debt", "LongTermDebtNoncurrent"),
        ("long_term_debt_current", "Current portion of long-term debt", "LongTermDebtCurrent"),
        ("long_term_debt_total", "Total long-term debt", "LongTermDebt"),
    ],
)
def test_original_pure_debt_concept_remains_eligible(code, label, concept):
    assert metric_source_reason(code, label, concept) is None


@pytest.mark.asyncio
async def test_missing_existing_source_is_not_proof_of_ineligibility():
    session = SimpleNamespace(execute=AsyncMock(return_value=SimpleNamespace(first=lambda: None)))
    existing = SimpleNamespace(source_cell_id=uuid.uuid4())
    assert await _existing_source_rejection(session, existing, uuid.uuid4(), {25}) is None


@pytest.mark.asyncio
async def test_valid_statement_source_still_keeps_normal_authority_priority():
    table = SimpleNamespace(
        ordinal=7,
        extract_quality={
            "source_row_labels": {"3": "Long-term debt"},
            "inline_scope_contexts": {"3,2": {"concept": "LongTermDebtNoncurrent"}},
        },
    )
    cell = SimpleNamespace(row_idx=3, col_idx=2)
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(first=lambda: (table, cell)))
    )
    existing = SimpleNamespace(source_cell_id=uuid.uuid4(), metric_code="long_term_debt")
    assert await _existing_source_rejection(session, existing, uuid.uuid4(), set()) is None


def test_explicit_group_exclusion_is_distinct_from_unknown_scope():
    from app.facts.extractor import resolve_scopes
    from app.ingest.models import BlockData, BlockKind, TableData

    tables = [TableData(grid=[["Long-term debt", "10"]], ordinal=i) for i in range(2)]
    excluded = set()
    scopes = resolve_scopes(
        tables,
        [
            BlockData(BlockKind.TABLE, 0, source_table_ordinal=0),
            BlockData(BlockKind.PARA, 1, text="Summarized Obligor Financial Information"),
            BlockData(BlockKind.TABLE, 2, source_table_ordinal=1),
        ],
        excluded_groups=excluded,
    )
    assert scopes == {}
    assert excluded == {1}


@pytest.mark.asyncio
async def test_qualified_deduction_label_is_not_positive_evidence_of_invalidity():
    table = SimpleNamespace(
        ordinal=7,
        extract_quality={
            "source_row_labels": {"3": "Less current portion"},
            "inline_scope_contexts": {"3,2": {"concept": "LongTermDebtCurrent"}},
        },
    )
    cell = SimpleNamespace(row_idx=3, col_idx=2)
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(first=lambda: (table, cell)))
    )
    existing = SimpleNamespace(source_cell_id=uuid.uuid4(), metric_code="long_term_debt_current")
    assert await _existing_source_rejection(session, existing, uuid.uuid4(), set()) is None
