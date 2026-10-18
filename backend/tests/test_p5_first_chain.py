"""首链真实负例与故障变体；未将人工改值登记为真实财务异常正例。"""

import copy
import hashlib
from decimal import Decimal, localcontext
from pathlib import Path
from uuid import uuid4

import pytest

from app.diligence.contracts import FactsSnapshot, GapReason, NumericClaim, SnapshotArtifact
from app.diligence.protocol import ResourcePolicy
from app.diligence.report import (
    RenderPolicy,
    analyze_snapshot,
    audit_markdown,
    display_value,
    render_markdown,
    verify_offline_analysis,
)
from app.grounding.claims import verify_numeric_claim, verify_report_grounding
from app.rules.equations import EquationPolicy, compute_equation

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "docs/evaluation/p5"
FIXTURE = Path(__file__).parent / "fixtures/p5/aapl-2025-snapshot-v1.json"


@pytest.fixture(scope="module")
def snapshot():
    return SnapshotArtifact.model_validate_json(FIXTURE.read_bytes())


@pytest.fixture(scope="module")
def policy():
    return EquationPolicy.model_validate_json((CONFIG / "equation-policy-v1.json").read_bytes())


@pytest.fixture(scope="module")
def resources():
    return ResourcePolicy.model_validate_json((CONFIG / "aapl-2025-resources.json").read_bytes())


@pytest.fixture(scope="module")
def analysis(snapshot, policy, resources):
    return analyze_snapshot(snapshot, policy, resources)


def test_real_rules_have_exact_residual_and_frozen_p2_tolerance(analysis):
    assert len(analysis.equations) == 6
    claims = {c.claim_id: c for c in analysis.report.claims}
    expected = {
        "2025-09-27": {"R01": "359241", "R02": "359241", "R03": "285508"},
        "2024-09-28": {"R01": "364980", "R02": "364980", "R03": "308030"},
    }
    for result in analysis.equations:
        assert result.evaluation.outcome == "clear"
        assert claims[result.residual_claim_id].value == Decimal("0")
        assert claims[result.tolerance_claim_id].value == Decimal(
            expected[str(result.period.end)][result.evaluation.rule_code]
        )
        assert len(result.evaluation.input_fact_ids) == 3
    assert analysis.report.status == "degraded"
    assert not analysis.report.findings and not analysis.report.hypotheses


def test_same_snapshot_replay_ignores_ambient_decimal_context(
    snapshot, policy, resources, analysis
):
    with localcontext() as context:
        context.prec = 3
        replay = analyze_snapshot(snapshot, policy, resources)
    assert replay == analysis
    assert replay.sha256 == analysis.sha256


def test_missing_component_is_unassessed_never_zero(snapshot, policy, resources):
    data = snapshot.snapshot.model_dump(mode="json")
    data["facts"] = [
        f
        for f in data["facts"]
        if not (f["metric_code"] == "total_equity" and f["period"]["end"] == "2025-09-27")
    ]
    changed = FactsSnapshot.model_validate(data)
    result = analyze_snapshot(
        SnapshotArtifact(snapshot=changed, snapshot_sha256=changed.sha256), policy, resources
    )
    failed = [e for e in result.equations if e.evaluation.outcome == "unassessed"]
    assert len(failed) == 1
    assert failed[0].evaluation.reason == GapReason.MISSING_INPUT
    assert failed[0].residual_claim_id is None and failed[0].tolerance_claim_id is None


def test_modified_fixture_only_tests_signal_semantics_not_financial_gold(
    snapshot, policy, resources
):
    data = snapshot.snapshot.model_dump(mode="json")
    fact = next(f for f in data["facts"] if f["metric_code"] == "total_assets")
    fact["value"] = str(Decimal(fact["value"]) + 1)
    fact["source"]["cell_value"] = fact["value"]
    fact["source"]["raw_text"] = fact["value"]
    fact["source"]["raw_sha256"] = hashlib.sha256(fact["value"].encode()).hexdigest()
    modified = FactsSnapshot.model_validate(data)
    analysis = analyze_snapshot(
        SnapshotArtifact(snapshot=modified, snapshot_sha256=modified.sha256), policy, resources
    )
    assert any(e.evaluation.outcome == "triggered" for e in analysis.equations)
    assert all(h.status == "open" for h in analysis.report.hypotheses)
    assert not analysis.report.findings


@pytest.mark.parametrize(
    "field,value",
    [
        ("value", "123"),
        ("unit", "banana"),
        ("scale", 1),
        ("source_id", str(uuid4())),
        ("snapshot_sha256", "0" * 64),
        ("entity_id", str(uuid4())),
    ],
)
def test_direct_claim_identity_and_value_checked(analysis, snapshot, policy, field, value):
    data = next(c for c in analysis.report.claims if c.source_kind == "fact").model_dump(
        mode="json"
    )
    data[field] = value
    with pytest.raises(ValueError):
        verify_numeric_claim(NumericClaim.model_validate(data), snapshot.snapshot, policy)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda d: d.update(value="123"),
        lambda d: d.update(formula_version="2"),
        lambda d: d.update(formula_id="unknown:R01"),
        lambda d: d["inputs"].pop(),
        lambda d: d["inputs"][0].update(fact_id=str(uuid4())),
        lambda d: d["inputs"][0].update(role="different_role"),
    ],
)
def test_derived_values_recomputed_with_complete_input_chain(analysis, snapshot, policy, mutation):
    data = next(c for c in analysis.report.claims if c.source_kind == "calculation").model_dump(
        mode="json"
    )
    mutation(data)
    with pytest.raises(ValueError):
        verify_numeric_claim(NumericClaim.model_validate(data), snapshot.snapshot, policy)


@pytest.mark.parametrize("bad", ["missing_citation", "wrong_cell", "changed_content"])
def test_report_grounding_rejects_invalid_citation(analysis, snapshot, policy, bad):
    data = analysis.report.model_dump(mode="json")
    if bad == "missing_citation":
        data["citations"].pop()
    elif bad == "wrong_cell":
        data["citations"][0]["source"] = copy.deepcopy(data["citations"][1]["source"])
    else:
        data["citations"][0]["source"]["cell_value"] = "123"
    with pytest.raises(ValueError):
        verify_report_grounding(
            type(analysis.report).model_validate(data), snapshot.snapshot, policy
        )


def test_actual_markdown_occurrences_enumerated_and_repeated_inputs_counted(analysis):
    rendered = render_markdown(analysis, RenderPolicy())
    assert rendered.unique_claims == 26 and rendered.financial_occurrences == 30
    assert rendered.unbound_occurrences == 0
    for occurrence in rendered.occurrences:
        assert occurrence.start < occurrence.end
        assert rendered.markdown[occurrence.start : occurrence.end]
    golden = ROOT / "docs/review/2026-10-18-p5-first-chain/accepted/report.md"
    assert rendered.markdown == golden.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "extra",
    ["利润999元", "USD999", "利润`999`元", "[999](#claim-00000000-0000-0000-0000-000000000000)"],
)
def test_unbound_or_forged_numbers_do_not_escape_denominator(analysis, extra):
    rendered = render_markdown(analysis, RenderPolicy())
    with pytest.raises(ValueError):
        audit_markdown(rendered.markdown + extra, analysis, RenderPolicy())


def test_display_rounding_does_not_change_exact_calculation(analysis):
    claim = analysis.report.claims[0].model_copy(update={"value": Decimal("1.235")})
    assert display_value(claim, RenderPolicy(decimal_places=2)) == "1.24"
    assert claim.value == Decimal("1.235")
    assert render_markdown(analysis, RenderPolicy(decimal_places=2)).financial_occurrences == 30


def test_policy_context_and_unknown_rule_fail_explicitly(snapshot, policy):
    period = next(p for p in snapshot.snapshot.analysis.periods if p.kind == "point_in_time")
    with pytest.raises(ValueError, match="R01"):
        compute_equation(snapshot.snapshot, policy, rule_code="R04", period=period)
    incompatible = policy.model_copy(
        update={"decimal": policy.decimal.model_copy(update={"precision": 10})}
    )
    with pytest.raises(ValueError, match="context"):
        compute_equation(snapshot.snapshot, incompatible, rule_code="R01", period=period)


@pytest.mark.parametrize("fault", ["outcome", "period_omitted", "derived_id"])
def test_restored_rule_judgments_cannot_be_forged(analysis, snapshot, fault):
    from app.diligence.report import OfflineAnalysis

    data = analysis.model_dump(mode="json")
    if fault == "outcome":
        data["equations"][0]["evaluation"]["outcome"] = "triggered"
        data["report"]["evaluations"][0]["outcome"] = "triggered"
    elif fault == "period_omitted":
        data["equations"].pop()
        data["report"]["evaluations"].pop()
    else:
        data["equations"][0]["residual_claim_id"] = str(uuid4())
    with pytest.raises(ValueError):
        verify_offline_analysis(OfflineAnalysis.model_validate(data), snapshot)
