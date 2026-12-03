"""已复核现金源格的真实样本及不完整/错源/窄口径拒绝路径。"""

import copy
import json
from pathlib import Path

import pytest
from scripts.p5_admit_reviewed_cash import cash_fact, checked_evidence

from app.diligence.contracts import FactsSnapshot
from app.diligence.inputs import DiligenceInputs
from app.diligence.inventory import inspect_rule
from app.rules.catalog import RULES

ROOT = Path(__file__).resolve().parents[2]
PACKET = ROOT / "docs/evaluation/p5/development-expansion-v3"
BASE = ROOT / "docs/review/2026-10-18-p5-development-expansion"
CASES = json.loads((PACKET / "batches/r05-cash-v1/cases.json").read_bytes())
RECORDS = {
    r["case_id"]: r for r in json.loads((PACKET / "reviews/round-006/review.json").read_bytes())
}


def evidence_for(case):
    return json.loads((BASE / "cash-source-binding-v1" / f"{case['source_id']}.json").read_bytes())


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["display_id"])
def test_reviewed_real_cash_source_binding(case):
    source = checked_evidence(case, evidence_for(case), RECORDS[case["case_id"]])
    assert source.file_sha256 == case["source_sha256"]
    assert source.raw_text


def test_incomplete_independent_review_cannot_admit_cash():
    case = CASES[0]
    record = copy.deepcopy(RECORDS[case["case_id"]])
    record["cash_components_complete"] = False
    with pytest.raises(ValueError, match="完整性复核"):
        checked_evidence(case, evidence_for(case), record)


def test_wrong_row_chunk_cannot_admit_cash():
    case = CASES[0]
    evidence = evidence_for(case)
    evidence["cells"][case["values"]["opening"]["cell"]["cell_id"]]["row"] += 1
    with pytest.raises(ValueError, match="行片不一致"):
        checked_evidence(case, evidence, RECORDS[case["case_id"]])


def test_amazon_narrower_balance_sheet_cash_cannot_replace_restricted_cash_total():
    case = copy.deepcopy(CASES[-1])
    evidence = evidence_for(case)
    inputs = DiligenceInputs.model_validate_json(
        (BASE / "r11-admission-v1/amzn-2025/inputs.json").read_bytes()
    )
    reference = next(f for f in inputs.target.snapshot.facts if f.metric_code == "cfo_operating")
    case["values"]["closing"]["value"] = "86810"
    with pytest.raises(ValueError, match="源格数值与保留原文不一致"):
        cash_fact(case, "closing", evidence, reference)


def test_apple_cash_scope_has_no_invented_zero_fx_fact():
    inputs = DiligenceInputs.model_validate_json(
        (BASE / "r05-admission-v1/aapl-2025/inputs.json").read_bytes()
    )
    assert all(f.metric_code != "fx_effect_on_cash" for f in inputs.target.snapshot.facts)
    assert all(len(c.component_metrics) == 4 for c in inputs.cash_compositions)


def test_amazon_2025_closing_keeps_restricted_cash_scope():
    inputs = DiligenceInputs.model_validate_json(
        (BASE / "r05-admission-v1/amzn-2025/inputs.json").read_bytes()
    )
    matching = [
        f
        for f in inputs.target.snapshot.facts
        if f.metric_code == "cash_at_end_of_period" and f.period.end.year == 2025
    ]
    assert len(matching) == 1
    assert str(matching[0].value) == "90106"


def test_cash_inventory_accepts_a_closing_instant_for_the_same_duration_end():
    inputs = DiligenceInputs.model_validate_json(
        (BASE / "r05-admission-v1/amzn-2025/inputs.json").read_bytes()
    )
    data = inputs.target.snapshot.model_dump(mode="json")
    closing = next(row for row in data["facts"] if row["metric_code"] == "cash_at_end_of_period")
    closing["period"].update(kind="point_in_time", start=None)
    snapshot = FactsSnapshot.model_validate(data)
    rule = next(rule for rule in RULES if rule.code == "R05")
    readiness = inspect_rule(snapshot, rule)
    coverage = next(row for row in readiness.inputs if row.role == "closing")
    assert coverage.ready and str(coverage.fact_ids[0]) == closing["fact_id"]
