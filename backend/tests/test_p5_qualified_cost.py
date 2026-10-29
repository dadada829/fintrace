"""ADR0066真实SAP三期数据的准入、来源与派生计算边界。"""

import gzip
import hashlib
import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.contracts import FactsSnapshot, SnapshotArtifact
from app.diligence.cost_sources import (
    CostSourceContext,
    reviewed_case,
    validate_review_mapping,
    verified_document,
    verify_original,
)
from app.diligence.inputs import DiligenceInputs
from app.diligence.store import register_inputs
from app.rules.engine import evaluate_rules

ROOT = Path(__file__).resolve().parents[2]
PREP = ROOT / "docs/review/2026-10-29-p5-r04-cost-presentation-preparation-evidence"
REVIEW = ROOT / "docs/review/2026-10-29-p5-sap-cash-equations-evidence/user-decision.json"


def candidate(key="sap-2025"):
    data = json.loads(
        (
            ROOT
            / "docs/review/2026-10-29-p5-sap-reviewed-cash-admission-evidence"
            / key
            / "inputs.json"
        ).read_bytes()
    )
    prepared = json.loads((PREP / (key + ".json")).read_bytes())
    snapshot = data["target"]["snapshot"]
    snapshot["facts"].extend(prepared["facts"])
    frozen = FactsSnapshot.model_validate(snapshot)
    data["target"] = SnapshotArtifact(snapshot=frozen, snapshot_sha256=frozen.sha256).model_dump(
        mode="json"
    )
    data["r04_cost_presentations"] = prepared["cost_presentations"]
    data["policy"]["r04_cost_basis"] = "qualified_negative_expense_v1"
    data["policy"]["revenue_metric"] = "total_revenue"
    from app.diligence.inputs import R04CostPresentation

    records = [R04CostPresentation.model_validate(r) for r in prepared["cost_presentations"]]
    data["policy"]["qualification_hashes"].extend(r.receipt.sha256 for r in records)
    data["resources"]["max_facts"] = 33
    data["resources"]["max_text_bytes"] = 4096
    return DiligenceInputs.model_validate(data)


def trusted_context():
    evidence = {}
    raw = REVIEW.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    evidence[digest] = raw
    for packet in json.loads(raw)["reviewed_packets"]:
        for filename, field in (
            ("review.md", "review_card_sha256"),
            ("cases.json", "cases_sha256"),
        ):
            evidence[packet[field]] = (ROOT / packet["directory"] / filename).read_bytes()
    return CostSourceContext(None, None, {}, {}, frozenset({digest}), evidence)


@pytest.mark.parametrize("key", ["sap-2025", "sap-2024"])
def test_six_original_views_normalized_claims_and_reports(key):
    value = candidate(key)
    report = analyze_diligence(value)
    verify_diligence(report, value)
    markdown = render_diligence(report).markdown
    assert "规范成本（派生量）" in markdown and "舍入限定" in markdown
    rules = [r for r in report.rules if r.code == "R04"]
    assert len(rules) == 3 and all(r.version == "4" for r in rules)
    costs = [f for f in value.target.snapshot.facts if f.metric_code == "cost_of_revenue"]
    assert all(f.value < 0 for f in costs)
    assert sum(r.outcome.value == "triggered" for r in rules) == 2
    for rule in rules:
        cost = next(f for f in costs if f.period == rule.period)
        measures = {m.name: m for m in rule.measures}
        assert measures["normalized_cost"].value == -cost.value * cost.scale
        assert {i.fact_id for i in measures["normalized_cost"].inputs} == {cost.fact_id}
        assert len(measures["residual"].inputs) == len(measures["tolerance"].inputs) == 3
        expected = {
            "2022-12-31": ("0", "29520000000", "29520"),
            "2023-12-31": ("-1000000", "31208000000", "31208"),
            "2024-12-31": ("1000000", "34176000000", "34176"),
            "2025-12-31": ("0", "36800000000", "36800"),
        }[str(rule.period.end)]
        assert measures["residual"].value == Decimal(expected[0])
        assert measures["tolerance"].value == Decimal(expected[2])
    normalized = [c for c in report.claims if c.formula_id == "p5-rule:R04:normalized_cost"]
    assert len(normalized) == 3
    assert all(
        c.source_kind == "calculation" and c.scale == 1 and c.formula_version == "4"
        for c in normalized
    )


def test_missing_revoked_qualification_and_other_rules_unchanged():
    value = candidate()
    data = value.model_dump(mode="json")
    data["policy"]["qualification_hashes"] = [c.receipt.sha256 for c in value.cash_compositions]
    revoked = DiligenceInputs.model_validate(data)
    assert all(
        r.outcome.value == "unassessed" and r.version == "4"
        for r in evaluate_rules(revoked, codes=("R04",))
    )
    data["r04_cost_presentations"] = []
    missing = DiligenceInputs.model_validate(data)
    assert all(r.outcome.value == "unassessed" for r in evaluate_rules(missing, codes=("R04",)))
    assert evaluate_rules(value, codes=("R07", "R08"))[0].version == "2"
    assert all(r.version == "2" for r in evaluate_rules(value, codes=("R08",)))
    legacy = value.model_dump(mode="json")
    del legacy["policy"]["r04_cost_basis"]
    del legacy["r04_cost_presentations"]
    previous = DiligenceInputs.model_validate(legacy)
    for new, old in zip(
        evaluate_rules(value, codes=("R07", "R08")),
        evaluate_rules(previous, codes=("R07", "R08")),
        strict=True,
    ):
        assert new.model_dump(exclude={"input_sha256", "policy_sha256"}) == old.model_dump(
            exclude={"input_sha256", "policy_sha256"}
        )


def test_multiple_cost_candidates_are_not_selected_by_receipt():
    data = candidate().model_dump(mode="json")
    snapshot = data["target"]["snapshot"]
    cost = next(f for f in snapshot["facts"] if f["metric_code"] == "cost_of_revenue")
    another = dict(cost, fact_id=str(uuid4()), unit="units", scale=1)
    snapshot["facts"].append(another)
    frozen = FactsSnapshot.model_validate(snapshot)
    data["target"] = SnapshotArtifact(snapshot=frozen, snapshot_sha256=frozen.sha256).model_dump(
        mode="json"
    )
    data["resources"]["max_facts"] += 1
    results = evaluate_rules(DiligenceInputs.model_validate(data), codes=("R04",))
    assert (
        next(r for r in results if str(r.period.end) == cost["period"]["end"]).reason == "ambiguous"
    )


def test_missing_duration_also_has_version_four():
    data = candidate().model_dump(mode="json")
    data["r04_cost_presentations"] = []
    data["cash_compositions"] = []
    snapshot = data["target"]["snapshot"]
    snapshot["facts"] = [f for f in snapshot["facts"] if f["period"]["kind"] == "point_in_time"]
    snapshot["analysis"]["periods"] = [
        p for p in snapshot["analysis"]["periods"] if p["kind"] == "point_in_time"
    ]
    frozen = FactsSnapshot.model_validate(snapshot)
    data["target"] = SnapshotArtifact(snapshot=frozen, snapshot_sha256=frozen.sha256).model_dump(
        mode="json"
    )
    results = evaluate_rules(DiligenceInputs.model_validate(data), codes=("R04",))
    assert len(results) == 1 and results[0].version == "4" and results[0].reason == "missing_period"


@pytest.mark.parametrize(
    "field,value",
    [("r04_cost_presentations", []), ("r04_cost_presentations", None), ("r04_cost_basis", None)],
)
def test_v1_rejects_explicit_new_keys_even_empty(field, value):
    path = ROOT / "docs/review/2026-10-29-p5-r04-sign-contract-review-evidence/result.json"
    meta = json.loads(path.read_bytes())["legacy_baselines"][0]
    data = json.loads((ROOT / meta["input_path"]).read_bytes())
    (data["policy"] if field == "r04_cost_basis" else data)[field] = value
    with pytest.raises(ValidationError):
        DiligenceInputs.model_validate(data)


def test_duplicate_unselected_and_wrong_target_rejected():
    data = candidate().model_dump(mode="json")
    data["r04_cost_presentations"].append(data["r04_cost_presentations"][0])
    with pytest.raises(ValidationError, match="重复展示"):
        DiligenceInputs.model_validate(data)
    data["r04_cost_presentations"].pop()
    del data["policy"]["r04_cost_basis"]
    with pytest.raises(ValidationError, match="显式新政策"):
        DiligenceInputs.model_validate(data)


def test_trusted_review_root_and_case_mapping_reject_tampering():
    value, context = candidate(), trusted_context()
    for record in value.r04_cost_presentations:
        case = reviewed_case(record, context)
        cost = value.facts()[record.cost_fact_id]
        facts = tuple(
            f
            for f in value.target.snapshot.facts
            if f.period == cost.period
            and f.metric_code in ("total_revenue", "cost_of_revenue", "gross_profit")
        )
        validate_review_mapping(case, facts)
        case["cells"][0]["scale"] = 1
        with pytest.raises(ValueError, match="原签收"):
            validate_review_mapping(case, facts)
    with pytest.raises(ValueError, match="未经服务端认可"):
        reviewed_case(record, replace(context, approved_review_hashes=frozenset()))
    bad = dict(context.evidence)
    bad[record.review_record_sha256] = b"{}"
    with pytest.raises(ValueError, match="摘要不符"):
        reviewed_case(record, replace(context, evidence=bad))


@pytest.mark.parametrize("key", ["sap-2025", "sap-2024"])
def test_retained_original_ixbrl_and_issuer(key):
    facts = tuple(
        f
        for f in candidate(key).target.snapshot.facts
        if f.metric_code in ("total_revenue", "cost_of_revenue", "gross_profit")
    )
    original = gzip.decompress(
        (
            ROOT / "docs/review/2026-10-28-p5-subtotal-source-evidence" / (key + ".html.gz")
        ).read_bytes()
    )
    verify_original(original, facts, "1000184")
    with pytest.raises(ValueError, match="context"):
        verify_original(original, facts, "1")


@pytest.mark.asyncio
async def test_registration_cannot_bypass_cost_context():
    session = AsyncMock()
    with pytest.raises(ValueError, match="成本来源核验上下文"):
        await register_inputs(session, candidate(), prepared_by="test")
    session.execute.assert_not_called()


@pytest.mark.parametrize(
    "field,value", [("original_bytes", 1), ("version", 2), ("source_kind", "native_pdf")]
)
def test_declared_document_metadata_cannot_bypass_actual_source(field, value):
    original = gzip.decompress(
        (ROOT / "docs/review/2026-10-28-p5-subtotal-source-evidence/sap-2025.html.gz").read_bytes()
    )
    document = candidate().target.snapshot.analysis.documents[0]
    row = {
        "source_data": original,
        "status": "succeeded",
        "file_hash": hashlib.sha256(original).hexdigest(),
        "doc_hash": hashlib.sha256(original).hexdigest(),
        "byte_size": len(original),
        "version": 1,
        "source_kind": "html_filing",
        "cik": "1000184",
    }
    assert verified_document(row, document, "1000184") == original
    with pytest.raises(ValueError, match="计量、版本"):
        verified_document(row, document.model_copy(update={field: value}), "1000184")
