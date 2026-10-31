"""真实失败库暴露的主表编号列、跨年实体组成和往来方误入。"""

import copy
import json
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.extractor import extract_table
from app.facts.models import Scope
from app.facts.source_scope import context_scope_reason, stored_context_scope_reason
from app.facts.source_semantics import metric_source_reason, stored_metric_source_reason
from app.facts.source_snapshot import restore_source
from app.ingest.periods import detect_period_columns, source_column_roles
from app.ingest.store import build_table_row


@pytest.fixture(scope="module")
def originals():
    data = json.loads(
        (Path(__file__).parent / "fixtures/p2/other-b1-primary-regression.json").read_bytes()
    )
    return {
        name: restore_source(record["payload"], record["digest"]).tables[0]
        for name, record in data.items()
    }


def test_allowance_body_annotation_never_declares_a_period_column(originals):
    table = copy.deepcopy(originals["wb-2024.htm"])
    periods = detect_period_columns(table)
    assert 0 not in periods and 2 not in periods
    assert periods[5].period_end == date(2023, 12, 31)
    assert periods[8].period_end == date(2024, 12, 31)


@pytest.mark.parametrize(
    "metric,amounts",
    [
        ("goodwill", ["166436", "162223"]),
        ("intangible_assets", ["134129", "109781"]),
    ],
)
def test_primary_retains_money_instead_of_note_number(originals, metric, amounts):
    table = copy.deepcopy(originals["wb-2024.htm"])
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    candidates = [c for c in result.candidates if c.metric_code == metric]
    assert {(c.period_end.year, c.value, c.source_cell[1]) for c in candidates} == {
        (2023, Decimal(amounts[0]), 5),
        (2024, Decimal(amounts[1]), 8),
    }


def test_third_party_receivable_is_not_a_complete_group_balance(originals):
    table = copy.deepcopy(originals["wb-2024.htm"])
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    assert not [c for c in result.candidates if c.metric_code == "accounts_receivable_net"]
    assert any("组成" in gap.reason or "往来方" in gap.reason for gap in result.gaps)


@pytest.mark.parametrize(
    "metric,amounts",
    [
        ("accounts_receivable_net", ["2169042", "2191178"]),
        ("goodwill", ["3820823", "3820823"]),
    ],
)
def test_multi_year_entity_columns_use_their_own_consolidated_total(originals, metric, amounts):
    table = copy.deepcopy(originals["iq-2024.htm"])
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    candidates = [c for c in result.candidates if c.metric_code == metric]
    assert {(c.period_end.year, c.value, c.source_cell[1]) for c in candidates} == {
        (2023, Decimal(amounts[0]), 23),
        (2024, Decimal(amounts[1]), 47),
    }
    assert all(c.source_cell[1] in {23, 47} for c in result.candidates)


def test_raw_column_roles_are_persisted_for_committer(originals):
    for filename, expected in [
        ("wb-2024.htm", {"2": "note_reference"}),
        (
            "iq-2024.htm",
            {"7": "entity_subset", "23": "consolidated_total", "47": "consolidated_total"},
        ),
    ]:
        table = originals[filename]
        roles = source_column_roles(table)
        record = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())
        stored = record["extract_quality"]["source_column_roles"]
        assert all(roles[col] == stored[col] == role for col, role in expected.items())


def test_source_label_and_dimensions_cannot_be_shortened_to_bypass_scope():
    label = "Accounts receivable due from third parties, net of allowances"
    assert metric_source_reason("accounts_receivable_net", label)
    assert stored_metric_source_reason("accounts_receivable_net", label, None)
    dimensions = [
        ("us-gaap:RelatedPartyTransactionsByRelatedPartyAxis", "us-gaap:NonrelatedPartyMember")
    ]
    assert context_scope_reason("AccountsReceivableNetCurrent", dimensions, Scope.CONSOLIDATED)
    assert stored_context_scope_reason(
        {"concept": "AccountsReceivableNetCurrent", "dimensions": dimensions}, Scope.CONSOLIDATED
    )
    assert (
        metric_source_reason(
            "accounts_receivable_net", "Accounts receivable, net including related parties"
        )
        is None
    )
