"""真实归档快照上的工程契约反例；画像是假夹具，不生成金融资格或Gold。"""

# ruff: noqa: E402, T201
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
from app.diligence.contracts import SnapshotArtifact
from app.diligence.inputs import BusinessPolicy, DiligenceInputs, ReportingProfile, ReviewReceipt
from app.diligence.peers import compare_peers
from app.diligence.protocol import ResourcePolicy


def load(path):
    return json.loads(path.read_bytes())


def profile(ticker, artifact):
    value = ReportingProfile(
        economic_group="engineering-fixture:" + ticker,
        industry="engineering-fixture-not-business-judgment",
        industry_version="legacy-source-contract-probe-v1",
        accounting_standard="engineering-fixture",
        business_model="engineering-fixture-not-business-judgment",
        available_on="2026-10-18",
        size_band="engineering-fixture",
    )
    receipt = ReviewReceipt(
        source_sha256=artifact.snapshot.analysis.documents[0].file_sha256,
        proposition_sha256=value.proposition_sha256,
        actor="engineering-contract-probe-not-human-review",
        mode="qualified_automatic",
        version="engineering-fixture-v1",
        reason="工程夹具，只验证旧单来源契约；不代表真实画像、业务、集团或人工批准。",
    )
    return ReportingProfile.model_validate(
        value.model_dump(mode="json") | {"receipt": receipt.model_dump(mode="json")}
    )


def probe():
    root = ROOT / "docs/review/2026-10-25-p5-r10-peer-admission-evidence/artifacts"
    snapshots = {
        ticker: SnapshotArtifact.model_validate_json((root / ticker / "snapshot.json").read_bytes())
        for ticker in ("CRWD", "OKTA")
    }
    profiles = {ticker: profile(ticker, artifact) for ticker, artifact in snapshots.items()}
    policy = load(ROOT / "docs/evaluation/p5/business-policy-v1.json")
    policy.update(
        revenue_metric="total_revenue",
        qualification_hashes=[value.receipt.sha256 for value in profiles.values()],
        peer_minimum=None,
        peer_iqr_multiplier=None,
        threshold_basis="工程夹具；业务阈值和金融同业资格未选择",
    )
    resources = load(ROOT / "docs/evaluation/p5/aapl-2025-resources.json")
    resources.update(
        profile="legacy-profile-contract-probe-only",
        max_documents=2,
        max_peer_documents=1,
        max_facts=6,
        max_original_bytes=sum(
            d.original_bytes for a in snapshots.values() for d in a.snapshot.analysis.documents
        ),
        max_text_bytes=sum(
            len(f.source.raw_text.encode()) for a in snapshots.values() for f in a.snapshot.facts
        ),
        basis=["真实两案归档快照，画像字段为明确工程夹具；不计金融结果。"],
    )
    bundle = DiligenceInputs(
        target=snapshots["CRWD"],
        target_profile=profiles["CRWD"],
        peers=({"snapshot": snapshots["OKTA"], "profile": profiles["OKTA"]},),
        policy=BusinessPolicy.model_validate(policy),
        resources=ResourcePolicy.model_validate(resources),
    )
    period = snapshots["CRWD"].snapshot.analysis.periods[0]
    before = compare_peers(bundle, period)
    before_input_sha256 = bundle.sha256
    frozen_input_bytes = bundle.model_dump_json().encode()
    sources = load(
        ROOT / "docs/review/2026-10-28-p5-r10-profile-runtime-v2-evidence/reader-verification.json"
    )["sources"]
    dropped = next(row for row in sources if row["original_format"] == "xml")
    reduced = [row for row in sources if row["key"] != dropped["key"]]
    reloaded_bundle = DiligenceInputs.model_validate_json(frozen_input_bytes)
    after = compare_peers(reloaded_bundle, period)
    return {
        "scope": "engineering_fixture_using_real_archived_snapshots_not_financial_qualification",
        "profile_approval_mode": "qualified_automatic_engineering_fixture_only",
        "real_snapshot_facts": sum(len(a.snapshot.facts) for a in snapshots.values()),
        "initial_external_sources": len(sources),
        "external_sources_after_drop": len(reduced),
        "dropped_source_key": dropped["key"],
        "external_manifests_differ": hashlib.sha256(
            json.dumps(sources, sort_keys=True).encode()
        ).hexdigest()
        != hashlib.sha256(json.dumps(reduced, sort_keys=True).encode()).hexdigest(),
        "native_consumer_input_sha256_unchanged": before_input_sha256 == reloaded_bundle.sha256,
        "native_peer_result_sha256_before": before.sha256,
        "native_peer_result_sha256_after": after.sha256,
        "legacy_qualified_peer_values": len(before.values),
        "policy_status": before.reason,
        "financial_peer_approvals": 0,
        "new_gold": 0,
        "database_calls": 0,
        "model_calls": 0,
        "finding": "旧画像契约不承载外部多来源清单；丢来源不会改变旧输入或原生比较结果。",
    }


if __name__ == "__main__":
    value = probe()
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    path = BASE / "legacy-contract-probe.json"
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("旧契约反例变化")
    else:
        path.write_bytes(raw)
    print(raw.decode())
