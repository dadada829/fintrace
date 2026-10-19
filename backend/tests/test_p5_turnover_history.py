"""历史真实数据与现有公式一致，跨报告冲突及期间限制不得被补数绕过。"""

import copy
import json
from decimal import Decimal, localcontext
from types import SimpleNamespace

import pytest
from scripts import p5_expand_turnover_history as history

from app.diligence.contracts import AnalysisPeriod
from app.rules.engine import _turnover
from app.rules.equations import decimal_context

CASES = json.loads((history.OUT / "cases.json").read_bytes())
COVERAGE = {c["case_id"]: c for c in json.loads((history.OUT / "coverage.json").read_bytes())}


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["display_id"])
def test_real_history_matches_current_rule_formula(case):
    cells = case["source_cells"]
    for prefix, selected, opening, closing in (
        ("prior", case["prior_period"], "prior_opening", "shared_balance"),
        ("current", case["period"], "shared_balance", "current_closing"),
    ):
        amounts = {
            f"{prefix}_opening": Decimal(cells[opening]["value"]),
            f"{prefix}_closing": Decimal(cells[closing]["value"]),
            f"{prefix}_revenue": Decimal(cells[f"{prefix}_amount"]["value"]),
            f"{prefix}_cost": Decimal(cells[f"{prefix}_amount"]["value"]),
        }
        select = SimpleNamespace(
            value=lambda role, *_, amounts=amounts: amounts[role],
            revenue=lambda role, *_, amounts=amounts: amounts[role],
        )
        with localcontext(decimal_context(history.previous.DECIMAL_POLICY)):
            actual = _turnover(
                select,
                AnalysisPeriod.model_validate(selected),
                balance=case["balance_metric"],
                denominator="revenue" if case["rule_code"] == "R07" else "cost_of_revenue",
                prefix=prefix,
            )
        assert actual == Decimal(case[f"{prefix}_turnover_days"])
    if Decimal(case["days_increase"]) > 0:
        assert case["risk_label"] is None
    else:
        assert case["risk_label"] is False


def test_cross_report_value_disagreement_is_retained_as_gap():
    original = CASES[0]["source_cells"]["shared_balance"]
    changed = copy.deepcopy(original)
    changed["value"] = str(Decimal(original["value"]) + 1)
    cells = [original, changed]
    with pytest.raises(history.HistoryGap, match="balance_revision_conflict") as error:
        history.consensus(cells, "balance_revision_conflict")
    assert error.value.evidence == cells


@pytest.mark.parametrize(
    "case_id,days",
    [
        ("dev:aapl-2025:R07:duration:2023-09-30", [364, 371]),
        ("dev:adbe-2024:R07:duration:2022-12-02", [371, 364]),
    ],
)
def test_filled_history_does_not_erase_53_week_difference(case_id, days):
    record = COVERAGE[case_id]
    assert record["status"] == "unassessed"
    assert record["reason"] == "period_day_difference_exceeds_one"
    assert record["evidence"]["actual_days"] == days
    assert not any(c["case_id"] == case_id for c in CASES)


def test_revenue_comes_from_statement_instead_of_narrative_numeric_cells():
    spec = history.previous.SUPPLEMENTS["aapl-2025"]
    parsed = history.previous.parsed_tables(
        (history.previous.CACHE / "aapl-2024.html").read_bytes()
    )
    result = history.income(
        [(spec, parsed)],
        "2023-09-30",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
    )
    assert (result["table_ordinal"], result["value"], result["period"]["start"]) == (
        22,
        "383285",
        "2022-09-25",
    )


def test_current_counts_exclude_parent_cases_and_preserve_independence():
    old = json.loads((history.previous.OUT / "cases.json").read_bytes())
    assert not {c["case_id"] for c in old} & {c["case_id"] for c in CASES}
    summary = json.loads((history.OUT / "summary.json").read_bytes())
    assert summary["total_turnover_reviewed_cases"] == len(old) + len(CASES)
    assert summary["total_reviewed_cases"] + summary["cases_without_any_review"] == 192
    assert summary["independent_gold_added"] == 0
    assert all(c["review_actor"] == "codex" and not c["is_independent_gold"] for c in CASES)


def test_threshold_experiment_does_not_claim_calibration_or_quality_metrics():
    diagnostics = json.loads((history.OUT / "threshold-diagnostics.json").read_bytes())
    assert diagnostics["selected_threshold"] is None
    assert diagnostics["performance_metrics"] is None
    assert diagnostics["runtime_policy_changed"] is False
    rows = {(r["rule_code"], r["diagnostic_threshold_days"]): r for r in diagnostics["rows"]}
    assert rows[("R07", "0")]["triggered_directional_cases"] == 4
    assert rows[("R07", "5")]["triggered_directional_cases"] == 0
    assert rows[("R08", "0")]["triggered_directional_cases"] == 1
    assert rows[("R08", "2")]["triggered_directional_cases"] == 0
