"""实际库存事件支持业务候选，不把它自动投射为已冻结规则 gold。"""

import json
from decimal import Decimal, localcontext
from types import SimpleNamespace

from scripts import p5_prepare_inventory_incident as incident

from app.diligence.contracts import AnalysisPeriod
from app.rules.engine import _turnover
from app.rules.equations import decimal_context

CASE = json.loads((incident.OUT / "case.json").read_bytes())


def test_real_incident_turnover_matches_rule_formula():
    cells = CASE["source_cells"]
    for prefix, period, opening, closing in (
        ("prior", CASE["prior_period"], "prior_opening", "shared_balance"),
        ("current", CASE["period"], "shared_balance", "current_closing"),
    ):
        values = {
            f"{prefix}_opening": Decimal(cells[opening]["value"]),
            f"{prefix}_closing": Decimal(cells[closing]["value"]),
            f"{prefix}_cost": Decimal(cells[f"{prefix}_amount"]["value"]),
        }
        selection = SimpleNamespace(value=lambda role, *_, values=values: values[role])
        with localcontext(decimal_context(incident.turnover.DECIMAL_POLICY)):
            actual = _turnover(
                selection,
                AnalysisPeriod.model_validate(period),
                balance="inventories",
                denominator="cost_of_revenue",
                prefix=prefix,
            )
        assert actual == Decimal(CASE[f"{prefix}_turnover_days"])
    assert CASE["actual_period_days"] == [364, 364]


def test_documented_inventory_actions_do_not_fix_rule_threshold():
    assert CASE["inventory_issue_candidate_label"] is True
    assert Decimal("1") < Decimal(CASE["days_increase"]) < Decimal("2")
    assert CASE["rule_gold_label"] is None
    assert CASE["runtime_threshold"] is None
    assert CASE["independent_review"] is False
    assert CASE["is_gold"] is False


def test_new_candidate_does_not_change_original_packet_denominator():
    summary = json.loads((incident.OUT / "summary.json").read_bytes())
    candidates = list(
        map(json.loads, (incident.PACKET / "candidates.jsonl").read_bytes().splitlines())
    )
    assert len(candidates) == summary["original_packet_candidate_cases"] == 192
    assert CASE["case_id"] not in {c["case_id"] for c in candidates}
    assert (
        summary["original_packet_reviewed_cases"] + summary["original_packet_unreviewed_cases"]
        == 192
    )
    assert summary["supplemental_candidate_cases"] == 1
