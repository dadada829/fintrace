"""F-06～F-08的已曝光原件失败行与正负对照，不新增金融Gold。"""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.extractor import extract_table
from app.facts.metric_dict import match_metric
from app.facts.models import Scope
from app.facts.source_snapshot import restore_source


@pytest.fixture
def originals():
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/p2/upload-metric-regression.json").read_bytes()
    )
    return {
        ticker: restore_source(data["payload"], data["digest"]) for ticker, data in fixture.items()
    }


def candidates(originals, ticker, ordinal, metric):
    table = next(t for t in originals[ticker].tables if t.ordinal == ordinal)
    return [
        c
        for c in extract_table(table, scope=Scope.CONSOLIDATED).candidates
        if c.metric_code == metric
    ]


def test_asset_time_deposits_are_not_customer_deposit_liabilities(originals):
    assert candidates(originals, "CVX", 156, "deposits") == []


@pytest.mark.parametrize("ordinal", [142, 152])
def test_combined_sga_is_not_standalone_general_administrative(originals, ordinal):
    assert candidates(originals, "CVX", ordinal, "general_and_administrative") == []


@pytest.mark.parametrize(
    "metric,values",
    [
        ("net_income", {2026: "-348828", 2025: "-1154820", 2024: "-354158"}),
        ("operating_income", {2026: "-345416", 2025: "-1134032", 2024: "-306506"}),
        ("income_before_tax", {2026: "-326473", 2025: "-1148452", 2024: "-327469"}),
    ],
)
def test_real_losses_keep_negative_values_and_fiscal_periods(originals, metric, values):
    actual = candidates(originals, "RBRK", 105, metric)
    assert {(c.period_end.year, c.value) for c in actual} == {
        (year, Decimal(value)) for year, value in values.items()
    }
    assert all(c.period_end == date(c.period_end.year, 1, 31) for c in actual)
    assert all(c.period_start == date(c.period_end.year - 1, 2, 1) for c in actual)


@pytest.mark.parametrize(
    "metric,values",
    [
        ("total_equity", {2026: "-519562", 2025: "-553734"}),
        ("accounts_receivable_net", {2026: "256773", 2025: "177627"}),
    ],
)
def test_real_deficit_and_receivable_net_balance(originals, metric, values):
    actual = candidates(originals, "RBRK", 103, metric)
    assert {(c.period_end.year, c.value) for c in actual} == {
        (year, Decimal(value)) for year, value in values.items()
    }
    assert all(c.period_start is None for c in actual)
    assert all(c.period_end == date(c.period_end.year, 1, 31) for c in actual)


def test_real_standalone_general_administrative_is_preserved(originals):
    actual = candidates(originals, "RBRK", 105, "general_and_administrative")
    assert {c.value for c in actual} == {Decimal(v) for v in (257029, 355695, 100377)}


@pytest.mark.parametrize("label", ["Deposits", "Customer deposits", "吸收存款"])
def test_customer_deposit_vocabulary_is_preserved(label):
    assert match_metric(label).code == "deposits"


@pytest.mark.parametrize(
    "label",
    ["Net loss per share, basic and diluted", "Net loss from discontinued operations"],
)
def test_loss_sublines_do_not_become_total_net_income(label):
    metric = match_metric(label)
    assert metric is None or metric.code != "net_income"


@pytest.mark.parametrize(
    "label",
    [
        "Accounts receivable, net of allowances of $299 and $499 and other assets",
        "Allowance for accounts receivable of $299 and $499",
        "Accounts receivable, net of allowances of $299",
    ],
)
def test_allowance_explanation_does_not_remove_arbitrary_qualifiers(originals, label):
    table = next(t for t in originals["RBRK"].tables if t.ordinal == 103)
    table.grid[4][0] = label
    assert not [
        c
        for c in extract_table(table, scope=Scope.CONSOLIDATED).candidates
        if c.source_cell and c.source_cell[0] == 4
    ]


@pytest.mark.parametrize(
    "code,label,concept",
    [
        ("deposits", "Deposits", "TimeDepositsAtCarryingValue"),
        (
            "general_and_administrative",
            "General and administrative",
            "SellingGeneralAndAdministrativeExpense",
        ),
        ("general_and_administrative", "Selling, general and administrative expenses", ""),
    ],
)
def test_source_semantics_reject_known_wrong_concept_or_combined_label(code, label, concept):
    from app.facts.source_semantics import stored_metric_source_reason

    assert stored_metric_source_reason(code, label, {"concept": concept})


def test_l1_original_label_is_preserved_without_inline_concept(originals):
    import uuid

    from app.ingest.store import build_table_row

    table = next(t for t in originals["CVX"].tables if t.ordinal == 142)
    stored = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())
    labels = stored["extract_quality"]["source_row_labels"]
    assert labels["11"] == "Selling, general and administrative expenses"
    assert json.loads(json.dumps(labels)) == labels
