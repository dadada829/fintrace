"""Engineering boundary tests; synthetic mutations are never financial gold."""

import hashlib
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.api.schemas.runs import CreateRunRequest
from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.contracts import FactsSnapshot, SnapshotArtifact
from app.diligence.inputs import BusinessPolicy, DiligenceInputs
from app.diligence.peers import quartile
from app.diligence.plan import business_goal, initial_plan, repair_plan
from app.diligence.protocol import ResourcePolicy
from app.rules.engine import evaluate_rules
from app.workflow.domain import validate_patch

ROOT = Path(__file__).resolve().parents[2]


def inputs():
    return DiligenceInputs(
        target=SnapshotArtifact.model_validate_json(
            (ROOT / "backend/tests/fixtures/p5/aapl-2025-snapshot-v1.json").read_bytes()
        ),
        policy=BusinessPolicy.model_validate_json(
            (ROOT / "docs/evaluation/p5/business-policy-v1.json").read_bytes()
        ),
        resources=ResourcePolicy.model_validate_json(
            (ROOT / "docs/evaluation/p5/aapl-2025-resources.json").read_bytes()
        ),
    )


def changed(bundle, **policy):
    data = bundle.model_dump(mode="json")
    data["policy"].update(policy)
    return DiligenceInputs.model_validate(data)


def synthetic_value(bundle, metric, value, *, at=None):
    data = bundle.model_dump(mode="json")
    facts = data["target"]["snapshot"]["facts"]
    matches = [
        f for f in facts if f["metric_code"] == metric and (at is None or f["period"]["end"] == at)
    ]
    assert matches
    for fact in matches:
        fact["value"] = fact["source"]["cell_value"] = value
        fact["source"]["raw_text"] = value
        fact["source"]["raw_sha256"] = hashlib.sha256(value.encode()).hexdigest()
    snapshot = FactsSnapshot.model_validate(data["target"]["snapshot"])
    data["target"]["snapshot_sha256"] = snapshot.sha256
    data["resources"]["max_text_bytes"] = 10000
    return DiligenceInputs.model_validate(data)


def test_real_snapshot_all_twelve_rules_and_every_numeric_occurrence():
    bundle = inputs()
    report = analyze_diligence(bundle)
    verify_diligence(report, bundle)
    assert len(report.rules) == 32
    assert {r.code for r in report.rules} == {f"R{i:02}" for i in range(1, 13)}
    assert sum(r.outcome == "clear" for r in report.rules) == 9
    assert sum(r.outcome == "unassessed" for r in report.rules) == 23
    assert report.status == "degraded" and not report.findings
    rendered = render_diligence(report)
    assert len(rendered.occurrences) == 41
    assert not rendered.unbound_occurrences
    assert report == analyze_diligence(bundle)


def test_equation_observation_does_not_confirm_candidate_cause():
    # Mathematical protocol fixture, not a real accounting anomaly or quality label.
    bundle = synthetic_value(inputs(), "total_assets", "1")
    report = analyze_diligence(bundle)
    assert any(r.code == "R01" and r.outcome == "triggered" for r in report.rules)
    assert report.findings
    assert all(h.kind == "observation" for h in report.hypotheses)
    assert all(h.status == "confirmed" for h in report.hypotheses)
    verify_diligence(report, bundle)


@pytest.mark.parametrize("metric,code", [("total_equity", "R09"), ("cfo_operating", "R06")])
@pytest.mark.parametrize("value", ["0", "-1"])
def test_nonpositive_denominators_are_explicit_gaps(metric, code, value):
    bundle = inputs()
    if code == "R09":
        data = bundle.model_dump(mode="json")
        extra = []
        for fact in data["target"]["snapshot"]["facts"]:
            if fact["metric_code"] == "total_equity":
                import copy

                good = copy.deepcopy(fact)
                good["metric_code"], good["fact_id"] = "goodwill", str(uuid4())
                good["source"]["cell_id"] = str(uuid4())
                extra.append(good)
        data["target"]["snapshot"]["facts"].extend(extra)
        snapshot = FactsSnapshot.model_validate(data["target"]["snapshot"])
        data["target"]["snapshot_sha256"] = snapshot.sha256
        data["resources"]["max_facts"] = 100
        data["resources"]["max_text_bytes"] = 10000
        bundle = DiligenceInputs.model_validate(data)
    bundle = synthetic_value(bundle, metric, value)
    bundle = changed(
        bundle,
        goodwill_equity_threshold="0.3",
        divergence_threshold="0.1",
        max_period_day_difference=7,
    )
    results = evaluate_rules(bundle, codes=(code,))
    assert any(r.reason == "nonpositive_denominator" for r in results)
    assert not any(r.outcome == "clear" for r in results)


def test_r06_uses_real_days_and_explicit_policy():
    bundle = changed(inputs(), divergence_threshold="0", max_period_day_difference=7)
    result = evaluate_rules(bundle, codes=("R06",))
    assert sum(r.outcome != "unassessed" for r in result) == 2
    assert any(r.reason == "missing_input" for r in result)
    assert all(len(r.inputs) == 4 for r in result if r.outcome != "unassessed")


@pytest.mark.parametrize(
    "metric,code", [("inventories", "R08"), ("accounts_receivable_net", "R07")]
)
def test_turnover_needs_prior_opening_not_zero(metric, code):
    bundle = changed(
        inputs(),
        receivable_days_increase="0",
        inventory_days_increase="0",
        max_period_day_difference=7,
    )
    results = evaluate_rules(bundle, codes=(code,))
    assert all(r.outcome == "unassessed" for r in results)
    assert any(r.reason == "missing_input" for r in results)


@pytest.mark.parametrize(
    "values,q1,q3",
    [(["1"], "1", "1"), (["1", "2", "3", "4"], "1.75", "3.25"), (["0", "0", "0"], "0", "0")],
)
def test_frozen_decimal_quartile(values, q1, q3):
    assert quartile(list(map(Decimal, values)), 1) == Decimal(q1)
    assert quartile(list(map(Decimal, values)), 3) == Decimal(q3)


def test_peer_policy_and_disclosures_cannot_be_inferred():
    results = evaluate_rules(inputs(), codes=("R10", "R11", "R12"))
    assert all(r.outcome == "unassessed" for r in results)
    assert all(r.reason in ("policy_unconfigured", "unqualified_evidence") for r in results)


def test_eight_states_and_suffix_repair_preserve_existing_actions():
    bundle, rid = inputs(), uuid4()
    data = bundle.model_dump(mode="json")
    data["evidence_revisions"].append({"revision": 1})
    bundle = DiligenceInputs.model_validate(data)
    old = initial_plan(rid, bundle)
    current = old.states[5].state_id
    new = repair_plan(rid, bundle, old, current)
    validate_patch(old, new, current, {g[0].action_id for s in old.states[:6] for g in s.groups})
    assert len(old.states) == 8 and len(new.states) == 9
    assert old.states[:6] == new.states[:6]
    assert old.states[6:] == new.states[7:]
    assert business_goal(bundle).manifest_sha256 == bundle.sha256


def test_public_creation_only_accepts_prepared_input_reference():
    base = {
        "kind": "due_diligence",
        "budget_limits": {"tokens": "0", "tool_calls": "0", "replans": "0"},
    }
    ref = {"create_request_id": str(uuid4()), "input_sha256": inputs().sha256}
    assert CreateRunRequest.model_validate({**base, "diligence": ref}).diligence
    for extra in ("policy", "qualification_hashes", "namespace", "candidate_causes"):
        with pytest.raises(ValidationError):
            CreateRunRequest.model_validate({**base, "diligence": {**ref, extra: "forged"}})
    with pytest.raises(ValidationError):
        CreateRunRequest.model_validate(
            {
                **base,
                "workflow": {
                    "goal": business_goal(inputs()).model_dump(mode="json"),
                    "diligence_input_sha256": inputs().sha256,
                },
            }
        )
