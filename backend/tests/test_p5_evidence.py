"""Synthetic proposition protocol fixtures, excluded from financial quality denominators."""

import hashlib
from uuid import uuid4

import pytest

from app.diligence.analysis import analyze_diligence, prepare_draft, render_diligence
from app.diligence.evidence import proposition_sha, revise_hypothesis
from app.diligence.inputs import DiligenceInputs, ReviewReceipt, observation_id
from app.rules.engine import evaluate_rules
from app.runs.canonical import canonical_args_sha256
from tests.test_p5_business import inputs, synthetic_value


def source(bundle, text="Synthetic proposition evidence for protocol testing only."):
    doc = bundle.target.snapshot.analysis.documents[0]
    return {
        "kind": "narrative",
        "doc_id": str(doc.doc_id),
        "file_sha256": doc.file_sha256,
        "chunk_id": str(uuid4()),
        "block_ids": [str(uuid4())],
        "start": 0,
        "end": len(text),
        "raw_text": text,
        "raw_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "source_anchor": "engineering-test",
        "page": None,
    }


def repaired_inputs(*, polarity="supports", admitted=True, quote=None):
    bundle = synthetic_value(inputs(), "total_assets", "1")
    period = max(
        (p for p in bundle.target.snapshot.analysis.periods if p.kind == "point_in_time"),
        key=lambda p: p.end,
    )
    observation = observation_id(bundle.target.snapshot_sha256, "R01", period)
    data = bundle.model_dump(mode="json")
    data["candidate_causes"] = [{"observation_id": str(observation), "category": "working_capital"}]
    bundle = DiligenceInputs.model_validate(data)
    draft = prepare_draft(bundle, evaluate_rules(bundle))
    hypothesis = next(h for h in draft.hypotheses if h.kind == "cause")
    s = source(bundle, quote) if quote else source(bundle)
    receipt = ReviewReceipt(
        source_sha256=s["raw_sha256"],
        proposition_sha256=proposition_sha(hypothesis),
        actor="synthetic-independent-reviewer",
        version="engineering-test",
        mode="human_verified",
        reason="Protocol fixture only; this is not financial gold or a real review.",
    )
    data["evidence_revisions"] = [
        {"revision": 0, "evidence": [], "failures": []},
        {
            "revision": 1,
            "evidence": [
                {
                    "hypothesis_id": str(hypothesis.hypothesis_id),
                    "proposition_sha256": proposition_sha(hypothesis),
                    "polarity": polarity,
                    "source": s,
                    "receipt": receipt.model_dump(mode="json"),
                    "corrective": False,
                }
            ],
            "failures": [],
        },
    ]
    data["resources"]["max_text_bytes"] = 10000
    if admitted:
        data["policy"]["qualification_hashes"] = [receipt.sha256]
    return DiligenceInputs.model_validate(data)


@pytest.mark.parametrize("polarity,status", [("supports", "confirmed"), ("refutes", "rejected")])
def test_new_qualified_proposition_evidence_closes_only_its_cause(polarity, status):
    report = analyze_diligence(repaired_inputs(polarity=polarity))
    cause = next(h for h in report.hypotheses if h.kind == "cause")
    assert cause.status == status and cause.revision == 3
    assert [
        r.hypothesis.status.value
        for r in report.hypothesis_history
        if r.hypothesis.hypothesis_id == cause.hypothesis_id
    ] == ["open", "low_confidence", status]
    assert any(f.hypothesis_id == cause.hypothesis_id for f in report.findings) == (
        status == "confirmed"
    )
    assert render_diligence(report).unbound_occurrences == 0


@pytest.mark.parametrize("admitted,quote", [(False, None), (True, "Revenue rose 90 percent.")])
def test_self_approved_or_unbound_quantified_evidence_does_not_schedule_repair(admitted, quote):
    report = analyze_diligence(repaired_inputs(admitted=admitted, quote=quote))
    cause = next(h for h in report.hypotheses if h.kind == "cause")
    assert cause.status == "low_confidence" and cause.revision == 2
    assert not any(f.hypothesis_id == cause.hypothesis_id for f in report.findings)


def test_terminal_correction_requires_explicit_successor_and_retains_counterevidence():
    report = analyze_diligence(repaired_inputs())
    cause = next(h for h in report.hypotheses if h.kind == "cause")
    counter = cause.evidence[0].model_copy(update={"evidence_id": uuid4(), "polarity": "refutes"})
    with pytest.raises(ValueError, match="终态"):
        revise_hypothesis(cause, (*cause.evidence, counter), actor="test")
    corrected = revise_hypothesis(
        cause, (*cause.evidence, counter), actor="test", corrective=True
    ).hypothesis
    assert corrected.status == "low_confidence" and corrected.predecessor_sha256 == cause.sha256
    assert len(corrected.evidence) == 2


@pytest.mark.parametrize(
    "code,classification,material,outcome",
    [
        ("R11", "qualified", None, "triggered"),
        ("R11", "unmodified", None, "clear"),
        ("R12", "policy_changed", True, "triggered"),
        ("R12", "policy_changed", None, "unassessed"),
        ("R12", "policy_unchanged", False, "clear"),
    ],
)
def test_disclosures_require_exact_admitted_proposition(code, classification, material, outcome):
    bundle = inputs()
    period = next(p for p in bundle.target.snapshot.analysis.periods if p.kind == "duration")
    s = source(bundle)
    disclosure = {
        "entity_id": str(bundle.target.snapshot.analysis.entity_id),
        "period": period.model_dump(mode="json"),
        "rule_code": code,
        "classification": classification,
        "material": material,
        "source": s,
    }
    receipt = ReviewReceipt(
        source_sha256=s["raw_sha256"],
        proposition_sha256=canonical_args_sha256(disclosure),
        actor="synthetic-review",
        version="test",
        mode="human_verified",
        reason="Protocol test only",
    )
    data = bundle.model_dump(mode="json")
    data["disclosures"] = [{**disclosure, "receipt": receipt.model_dump(mode="json")}]
    data["policy"]["qualification_hashes"] = [receipt.sha256]
    data["resources"]["max_text_bytes"] = 10000
    bundle = DiligenceInputs.model_validate(data)
    assert (
        next(r for r in evaluate_rules(bundle, codes=(code,)) if r.period == period).outcome
        == outcome
    )
    report = analyze_diligence(bundle)
    if outcome != "unassessed":
        assert any(c.source.kind == "narrative" for c in report.citations)
