"""真实 Oracle 源格加隔离身份的工程回归；不计独立公司或真实发布。"""

import hashlib
from decimal import Decimal, localcontext

import pytest

from app.diligence.action import compute
from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.contracts import FactsSnapshot, SnapshotArtifact
from app.diligence.inputs import AnnualInterestExpenseReview, DiligenceInputs
from app.diligence.snapshot import qualify_fact
from app.rules.engine import evaluate_rules
from app.rules.equations import decimal_context
from tests.test_p5_business import inputs as apple_inputs
from tests.test_p5_note_values import oracle, source_rows  # noqa: F401


@pytest.fixture
def expense_inputs(oracle):  # noqa: F811 - 复用真实原件 fixture
    first = source_rows(oracle)
    facts = []
    for col in (3, 7, 11):
        rows = source_rows(oracle, col=col)
        rows[0].entity_id = first[0].entity_id
        rows[2].doc_id = rows[3].doc_id = first[2].doc_id
        facts.append(qualify_fact(*rows, note_table=oracle, proof_version="p5-b3-note-value-v2"))
    data = apple_inputs().model_dump(mode="json")
    snapshot = data["target"]["snapshot"]
    snapshot["facts"] = [f.model_dump(mode="json") for f in facts]
    snapshot["gaps"] = []
    scope = snapshot["analysis"]
    scope.pop("subject_name", None)
    scope["entity_id"] = str(first[0].entity_id)
    scope["periods"] = [f.period.model_dump(mode="json") for f in facts]
    scope["documents"][0].update(doc_id=str(first[2].doc_id), file_sha256=first[-1])
    frozen = FactsSnapshot.model_validate(snapshot)
    data["target"] = SnapshotArtifact(snapshot=frozen, snapshot_sha256=frozen.sha256).model_dump(
        mode="json"
    )
    data["interest_expense_review"] = AnnualInterestExpenseReview(
        annual_periods=tuple(f.period for f in facts),
        max_period_day_difference=7,
        basis="真实 Oracle B3 年度原格证明；隔离身份工程回归",
    ).model_dump(mode="json")
    return DiligenceInputs.model_validate(data)


def test_real_expenses_generate_grounded_report_and_match_workflow(expense_inputs):
    result = evaluate_rules(expense_inputs, codes=("R13",))
    latest = max(result, key=lambda r: r.period.end)
    assert latest.outcome == "clear"
    assert {m.name: m.value for m in latest.measures}["change_amount"] == Decimal("9000000")
    with localcontext(decimal_context(expense_inputs.policy.equations.decimal)):
        assert latest.measures[1].value == Decimal("9") / Decimal("3505")
    assert len(latest.inputs) == 2
    report = analyze_diligence(expense_inputs)
    verify_diligence(report, expense_inputs)
    assert len(report.claims) == 7 and len(report.citations) == 3
    assert not report.findings and not report.hypotheses
    assert all(
        f.fact_id in {c.source_id for c in report.claims}
        for f in expense_inputs.target.snapshot.facts
    )
    rendered = render_diligence(report)
    assert "年度费用" in rendered.markdown and "变化率" in rendered.markdown
    prior = {
        "equations": compute(expense_inputs, "equations", 0, {}, lambda: False),
        "peers": compute(expense_inputs, "peers", 0, {}, lambda: False),
    }
    screen = compute(expense_inputs, "screen", 0, prior, lambda: False)
    assert screen["draft"]["rules"] == [
        r.model_dump(mode="json") for r in evaluate_rules(expense_inputs)
    ]


def test_opt_in_preserves_old_rule_set_and_serialization(expense_inputs):
    data = expense_inputs.model_dump(mode="json")
    data.pop("interest_expense_review")
    old = DiligenceInputs.model_validate(data)
    assert old.model_dump(mode="json") == data
    assert "R13" not in {r.code for r in evaluate_rules(old)}
    with pytest.raises(ValueError, match="未登记"):
        evaluate_rules(old, codes=("R13",))


def test_missing_prior_is_explicit_and_still_keeps_current_source(expense_inputs):
    earliest = min(evaluate_rules(expense_inputs, codes=("R13",)), key=lambda r: r.period.end)
    assert earliest.outcome == "unassessed" and earliest.reason == "missing_input"
    assert len(earliest.inputs) == 1 and not earliest.measures


def test_annual_window_must_belong_to_the_frozen_scope(expense_inputs):
    data = expense_inputs.model_dump(mode="json")
    data["interest_expense_review"]["annual_periods"][0]["end"] = "2030-05-31"
    with pytest.raises(ValueError, match="超出冻结目标范围"):
        DiligenceInputs.model_validate(data)


@pytest.mark.parametrize(
    "value,reason", [("0", "nonpositive_denominator"), ("-1", "negative_expense")]
)
def test_synthetic_prior_boundary_keeps_amounts_without_inventing_a_rate(
    expense_inputs, value, reason
):
    # 显式隔离数值变体，仅检验零/负分母合同，不作为真实财务记录。
    data = expense_inputs.model_dump(mode="json")
    for fact in data["target"]["snapshot"]["facts"]:
        if fact["period"]["end"] == "2023-05-31":
            fact["value"] = fact["source"]["cell_value"] = value
            fact["source"]["raw_text"] = value
            fact["source"]["raw_sha256"] = hashlib.sha256(value.encode()).hexdigest()
            fact["source"].pop("normalization_proof")
    frozen = FactsSnapshot.model_validate(data["target"]["snapshot"])
    data["target"]["snapshot_sha256"] = frozen.sha256
    changed = DiligenceInputs.model_validate(data)
    latest = max(evaluate_rules(changed, codes=("R13",)), key=lambda r: r.period.end)
    assert latest.outcome == "unassessed" and latest.reason == reason
    assert not any(m.name == "change_rate" for m in latest.measures)
    if value == "0":
        assert latest.measures[0].value == Decimal("3514000000")
    verify_diligence(analyze_diligence(changed), changed)
