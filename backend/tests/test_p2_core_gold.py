"""真实核心候审包的字节契约、冻结成员和原文官方参考绑定。"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_build_core_gold import human_review  # noqa: E402
from scripts.p2_gold_contract import load_manifest  # noqa: E402

MANIFEST = ROOT / "backend/tests/fixtures/p2/p2-gold-v1.json"
REVIEW = ROOT / "docs/reviews/p2-core-labels-v1"


def test_complete_core_roundtrip_and_human_approval_remains_required():
    manifest, digest = load_manifest(MANIFEST)
    assert manifest.model_dump_json(indent=2).encode() + b"\n" == MANIFEST.read_bytes()
    assert manifest.purpose == "core" and manifest.dataset_id == "p2-gold-v1"
    assert manifest.readiness(approved=False) == ["缺少绑定 manifest SHA256 的人工审批"]
    audit = json.loads((REVIEW / "audit.json").read_bytes())
    assert audit["manifest_sha256"] == digest
    assert audit["status"] == "pending_human_review"


def test_fact_manifest_cannot_change_the_previously_frozen_report_members():
    manifest, _ = load_manifest(MANIFEST)
    roster = json.loads((ROOT / "backend/tests/fixtures/p2/p2-core-roster-v1.json").read_bytes())
    original = {d["document_id"]: d for d in roster["documents"]}
    assert {d.document_id for d in manifest.documents} == set(original)
    assert Counter(d.market for d in manifest.documents) == {"SEC": 10, "A_SHARE": 10}
    for document in manifest.documents:
        for field in (
            "entity_key",
            "market",
            "industry",
            "report_year",
            "report_type",
            "split",
            "previously_consumed",
            "source_kind",
            "artifact",
        ):
            assert document.model_dump()[field] == original[document.document_id][field]
    holdout = [d for d in manifest.documents if d.split == "holdout"]
    assert len(holdout) * 5 >= len(manifest.documents)
    assert all(not d.previously_consumed for d in holdout)


def test_every_sec_official_proof_binds_exact_value_and_frozen_reference():
    manifest, _ = load_manifest(MANIFEST)
    audit = json.loads((REVIEW / "audit.json").read_bytes())
    documents = {d.document_id: d for d in manifest.documents}
    sec_facts = {f.case_id: f for f in manifest.facts if documents[f.document_id].market == "SEC"}
    proofs = audit["official_original_audit"]
    assert len(proofs) >= 100 and {p["case_id"] for p in proofs} == set(sec_facts)
    assert len(proofs) == len(sec_facts)
    for proof in proofs:
        fact = sec_facts[proof["case_id"]]
        expected = Decimal(cast(str, fact.value)) * fact.scale
        assert proof["status"] == "match"
        assert Decimal(proof["expected_normalized"]) == expected
        assert {Decimal(v) for v in proof["official_values"]} == {expected}
        assert proof["reference"] in [
            r.model_dump() for r in documents[fact.document_id].references
        ]
        assert proof["reference"]["kind"] == "sec_companyfacts"


def test_review_copy_keeps_immutable_annotation_inputs_and_complete_case_list():
    manifest, _ = load_manifest(MANIFEST)
    audit = json.loads((REVIEW / "audit.json").read_bytes())
    for key, filename in (
        ("core-sec-labels-v3", "sec-labels.json"),
        ("core-pdf-labels-v3", "pdf-labels.json"),
    ):
        expected = next(v for k, v in audit["inputs"].items() if key in k)
        assert hashlib.sha256((REVIEW / filename).read_bytes()).hexdigest() == expected
    review = (REVIEW / "human-review.md").read_text(encoding="utf-8")
    for fact in manifest.facts:
        assert review.count(f"| {fact.case_id} |") == 1


def test_complete_human_review_format_is_byte_frozen(tmp_path):
    manifest, _ = load_manifest(MANIFEST)
    audit = json.loads((REVIEW / "audit.json").read_bytes())
    target = tmp_path / "review.md"
    human_review(target, manifest, MANIFEST, audit["inputs"], audit["official_original_audit"])
    assert target.read_bytes() == (REVIEW / "human-review.md").read_bytes()
