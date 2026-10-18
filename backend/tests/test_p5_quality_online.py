"""Quality gate denominators and closed online contracts; no supplier calls."""

import json
from decimal import Decimal
from uuid import uuid4

import pytest

from app.diligence.datasets import DatasetManifest
from app.diligence.evaluation import EvaluationInput, FrozenGold, evaluate_quality
from app.diligence.online import parse_proposals
from app.runs.usage import ProviderProfile, UsageError


def profile(**updates):
    return ProviderProfile(
        provider="protocol-fixture",
        base_url="http://127.0.0.1:9999/v1",
        kind="attribution",
        model="test",
        usage_schema="completion-usage-v1",
        tokens_per_input=1000,
        max_inputs=1,
        max_input_bytes=1000,
        verified=True,
        test_only=True,
        evidence_url="fixture://not-official",
        evidence_sha256="0" * 64,
        **updates,
    )


def body():
    return {
        "model": "test",
        "messages": [
            {"role": "system", "content": "fixed"},
            {"role": "user", "content": "untrusted filing"},
        ],
        "max_tokens": 100,
        "temperature": 0,
        "stream": False,
    }


def test_attribution_bound_is_verified_total_not_output_token_estimate():
    assert profile().bound(profile().endpoint, body()) == Decimal(1000)
    for field, value in (
        ("stream", True),
        ("tools", []),
        ("max_tokens", True),
        ("max_tokens", 1001),
    ):
        with pytest.raises(UsageError):
            profile().bound(profile().endpoint, {**body(), field: value})
    with pytest.raises(UsageError):
        profile().model_copy(update={"verified": False}).bound(profile().endpoint, body())


def test_model_cannot_add_claims_sources_or_self_qualification():
    hid, sid = uuid4(), uuid4()
    good = {"proposals": [{"hypothesis_id": str(hid), "source_ids": [str(sid)]}]}
    assert parse_proposals(json.dumps(good), candidates={hid}, sources={sid}, maximum=1).proposals
    for key, value in (("approved", True), ("explanation", "revenue rose 90%"), ("value", "90")):
        bad = {"proposals": [{**good["proposals"][0], key: value}]}
        with pytest.raises(ValueError):
            parse_proposals(json.dumps(bad), candidates={hid}, sources={sid}, maximum=1)
    with pytest.raises(ValueError):
        parse_proposals(json.dumps(good), candidates={uuid4()}, sources={sid}, maximum=1)


def test_empty_gold_blocks_all_twelve_rule_gates_and_every_external_gate():
    gold = FrozenGold(dataset=DatasetManifest(documents=()), rules=(), policy_sha256="0" * 64)
    request = EvaluationInput(
        candidate_sha256="1" * 64,
        gold_sha256_before_prediction=gold.sha256,
        gold=gold,
        predictions=(),
    )
    result = evaluate_quality(request)
    assert result.status == "blocked" and len(result.rules) == 12
    assert all(s.positive_gold == 0 and s.negative_gold == 0 and not s.ready for s in result.rules)
    assert len(result.blockers) == 23


def test_citation_summary_cannot_have_more_correct_pairs_than_reviewed_pairs():
    from app.diligence.evaluation import GateEvidence, sufficient_proof

    proof = GateEvidence(
        gate="citations",
        candidate_sha256="0" * 64,
        raw_manifest_sha256="1" * 64,
        status="pass",
        detail="Synthetic denominator validation fixture",
        metrics={
            "unique_conclusion_source_pairs": 100,
            "correct": 101,
            "holdout_reports_covered": 10,
            "major_findings": 0,
            "major_findings_covered": 0,
        },
        checks=("location_review", "semantic_support_review", "all_actual_source_strata"),
    )
    assert not sufficient_proof(proof)
