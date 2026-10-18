"""Synthetic comparability protocol fixtures, never financial peer gold."""

import hashlib
from uuid import uuid4

import pytest

from app.diligence.contracts import FactsSnapshot
from app.diligence.inputs import DiligenceInputs, ReportingProfile, ReviewReceipt
from app.diligence.peers import compare_peers
from app.rules.engine import evaluate_rules
from tests.test_p5_business import inputs


def admitted_profile(group, file_sha):
    profile = ReportingProfile(
        economic_group=group,
        industry="synthetic-industry",
        industry_version="test",
        accounting_standard="test",
        business_model="test",
        size_band="test",
        available_on="2025-10-01",
    )
    receipt = ReviewReceipt(
        source_sha256=file_sha,
        proposition_sha256=profile.proposition_sha256,
        actor="synthetic-protocol-review",
        version="test",
        mode="human_verified",
        reason="Engineering fixture only",
    )
    return profile.model_copy(update={"receipt": receipt})


def peer_bundle():
    base = inputs()
    data = base.model_dump(mode="json")
    target_profile = admitted_profile(
        "target", base.target.snapshot.analysis.documents[0].file_sha256
    )
    data["target_profile"] = target_profile.model_dump(mode="json")
    data["policy"].update(
        peer_minimum=3,
        peer_iqr_multiplier="1.5",
        qualification_hashes=[target_profile.receipt.sha256],
    )
    data["peers"] = []
    for index in range(3):
        snapshot = base.target.snapshot.model_dump(mode="json")
        entity, doc = uuid4(), uuid4()
        file_sha = hashlib.sha256(f"synthetic-peer-{index}".encode()).hexdigest()
        snapshot["analysis"]["entity_id"] = str(entity)
        snapshot["analysis"]["documents"][0].update(
            doc_id=str(doc), file_sha256=file_sha, original_bytes=1000
        )
        for fact in snapshot["facts"]:
            fact.update(
                fact_id=str(uuid4()), entity_id=str(entity), source_authority="engineering-fixture"
            )
            fact["source"].update(
                doc_id=str(doc), file_sha256=file_sha, cell_id=str(uuid4()), chunk_id=str(uuid4())
            )
            if fact["metric_code"] in ("net_sales", "gross_profit"):
                value = "100" if fact["metric_code"] == "net_sales" else str((index + 1) * 10)
                fact["value"] = fact["source"]["cell_value"] = value
                fact["source"]["raw_text"] = value
                fact["source"]["raw_sha256"] = hashlib.sha256(value.encode()).hexdigest()
        frozen = FactsSnapshot.model_validate(snapshot)
        profile = admitted_profile(f"group-{index}", file_sha)
        data["peers"].append(
            {
                "snapshot": {
                    "schema_version": "p5-snapshot-artifact-v1",
                    "snapshot_sha256": frozen.sha256,
                    "snapshot": frozen.model_dump(mode="json"),
                },
                "profile": profile.model_dump(mode="json"),
            }
        )
        data["policy"]["qualification_hashes"].append(profile.receipt.sha256)
    data["resources"].update(
        max_documents=4,
        max_peer_documents=3,
        max_facts=400,
        max_original_bytes=2000000,
        max_text_bytes=100000,
    )
    return DiligenceInputs.model_validate(data)


def test_qualified_independent_peers_have_exact_decimal_statistics_and_input_chain():
    bundle = peer_bundle()
    results = evaluate_rules(bundle, codes=("R10",))
    assert all(r.outcome == "triggered" for r in results)
    for result in results:
        p = result.peer_comparison
        assert str(p.q1) == "0.15" and str(p.q3) == "0.25"
        assert len(p.values) == 3 and len(result.inputs) == 8


def test_unqualified_target_profile_cannot_enable_comparisons():
    bundle = peer_bundle()
    data = bundle.model_dump(mode="json")
    data["policy"]["qualification_hashes"].remove(bundle.target_profile.receipt.sha256)
    bundle = DiligenceInputs.model_validate(data)
    period = next(p for p in bundle.target.snapshot.analysis.periods if p.kind == "duration")
    compared = compare_peers(bundle, period)
    assert compared.reason == "insufficient_peers" and not compared.values
    assert all(e.reason == "unqualified_target_profile" for e in compared.exclusions)


def test_reused_original_is_rejected_before_peer_statistics():
    bundle = peer_bundle()
    data = bundle.model_dump(mode="json")
    file_sha = bundle.target.snapshot.analysis.documents[0].file_sha256
    snapshot = data["peers"][0]["snapshot"]["snapshot"]
    snapshot["analysis"]["documents"][0]["file_sha256"] = file_sha
    for fact in snapshot["facts"]:
        fact["source"]["file_sha256"] = file_sha
    data["peers"][0]["snapshot"]["snapshot_sha256"] = FactsSnapshot.model_validate(snapshot).sha256
    with pytest.raises(ValueError, match="同一原件"):
        DiligenceInputs.model_validate(data)
