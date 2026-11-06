"""真实 PM 原格、隔离工程身份：现金支付直接声明和零值来源进入报告。"""

import pytest

from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.contracts import FactsSnapshot, SnapshotArtifact
from app.diligence.inputs import DiligenceInputs
from app.diligence.snapshot import qualify_fact
from tests.test_note_cashflows import POSITIVES, candidate_at, originals  # noqa: F401
from tests.test_p5_business import inputs as historical_inputs
from tests.test_p5_note_values import source_rows


@pytest.fixture
def cash_inputs(originals):  # noqa: F811 - 复用原件 fixture
    refs = [r for r in POSITIVES if "/pm-" in r["source"]]
    parsed = originals(refs[0]["source"])
    table = next(t for t in parsed.tables if t.ordinal == refs[0]["table_ordinal"])
    first = source_rows(table, refs[0]["row"], refs[0]["col"])
    facts = []
    for ref in refs:
        rows = source_rows(table, ref["row"], ref["col"])
        rows[0].entity_id = first[0].entity_id
        rows[0].label = candidate_at(table, ref).label
        rows[2].doc_id = rows[3].doc_id = first[2].doc_id
        facts.append(qualify_fact(*rows, note_table=table))
    data = historical_inputs().model_dump(mode="json")
    snapshot = data["target"]["snapshot"]
    snapshot["facts"] = [f.model_dump(mode="json") for f in facts]
    snapshot["gaps"] = []
    scope = snapshot["analysis"]
    scope.pop("subject_name", None)
    scope["entity_id"] = str(first[0].entity_id)
    scope["periods"] = list(
        {f.period.sha256: f.period.model_dump(mode="json") for f in facts}.values()
    )
    scope["documents"][0].update(doc_id=str(first[2].doc_id), file_sha256=first[-1])
    frozen = FactsSnapshot.model_validate(snapshot)
    data["target"] = SnapshotArtifact(snapshot=frozen, snapshot_sha256=frozen.sha256).model_dump(
        mode="json"
    )
    data["cash_payment_summary"] = True
    return DiligenceInputs.model_validate(data)


def test_actual_payment_values_and_standard_zeros_generate_grounded_claims(cash_inputs):
    report = analyze_diligence(cash_inputs)
    verify_diligence(report, cash_inputs)
    assert len(report.claims) == len(report.citations) == 6
    by_source = {c.source_id: c for c in report.claims}
    facts = cash_inputs.target.snapshot.facts
    assert all(by_source[f.fact_id].value == f.value for f in facts)
    assert sum(f.value == 0 for f in facts) == 2
    assert all(c.source_kind == "fact" and not c.inputs for c in report.claims)
    rendered = render_diligence(report)
    assert not rendered.unbound_occurrences
    assert {c.claim_id for c in report.claims} <= {o.claim_id for o in rendered.occurrences}


def test_opt_in_keeps_existing_report_and_input_identity(cash_inputs):
    data = cash_inputs.model_dump(mode="json")
    data.pop("cash_payment_summary")
    old = DiligenceInputs.model_validate(data)
    assert old.model_dump(mode="json") == data
    assert not analyze_diligence(old).claims
    assert [(r.code, r.outcome, r.reason) for r in analyze_diligence(old).rules] == [
        (r.code, r.outcome, r.reason) for r in analyze_diligence(cash_inputs).rules
    ]


def test_legacy_inputs_cannot_silently_add_payment_summary(cash_inputs):
    data = cash_inputs.model_dump(mode="json")
    data["schema_version"] = "p5-diligence-inputs-v1"
    with pytest.raises(ValueError, match="旧 v1"):
        DiligenceInputs.model_validate(data)
