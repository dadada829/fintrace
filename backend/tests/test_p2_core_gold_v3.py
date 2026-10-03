"""新版候审包保留全部获批旧事实，独立标注证明可重建并逐格绑定。"""

import hashlib
import json
import sys
from collections import Counter
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_build_core_gold import build, preserve_labels, proof_bindings  # noqa: E402
from scripts.p2_gold_contract import Approval, load_manifest  # noqa: E402

REVIEW = ROOT / "docs/reviews/p2-core-labels-v3"
OLD = ROOT / "backend/tests/fixtures/p2/p2-gold-v1-revision-2.json"


def read(name):
    return json.loads((REVIEW / name).read_bytes())


def test_v3_preserves_all_644_approved_old_facts_and_keeps_new_holdout_unconsumed():
    current, digest = load_manifest(REVIEW / "manifest.json")
    previous, old_digest = load_manifest(OLD)
    Approval.model_validate_json(
        (ROOT / "docs/reviews/p2-core-labels-v2/approval.json").read_bytes()
    ).verify(old_digest, frozen_at=previous.frozen_at, started_at=current.frozen_at)
    documents = {d.document_id: d for d in current.documents}
    old = {f.case_id: f for f in previous.facts if f.document_id in documents}
    actual = {
        f.case_id: f for f in current.facts if f.document_id in documents and f.case_id in old
    }
    assert len(old) == 644 and actual == old
    assert len(current.facts) == 806
    assert Counter(d.market for d in current.documents) == {"SEC": 10, "A_SHARE": 10}
    assert len([d for d in current.documents if d.split == "holdout"]) == 4
    assert all(not d.previously_consumed for d in current.documents if d.split == "holdout")
    assert current.readiness(approved=False) == ["缺少绑定 manifest SHA256 的人工审批"]
    assert digest == read("audit.json")["manifest_sha256"]


def test_v3_rebuild_without_temporary_case_id_patch_is_byte_identical():
    current, _ = load_manifest(REVIEW / "manifest.json")
    baseline, _ = load_manifest(OLD)
    pdf = read("pdf-labels.json")
    # 独立标注器原来的 ID 未做临时脚本修补；正式构建沿用人工修订 2 的 ID。
    for fact in pdf["facts"]:
        if (
            fact["document_id"] == "ashare-600031-2024"
            and fact["metric_code"] == "total_operating_revenue"
        ):
            fact["case_id"] = (
                f"{fact['document_id']}-{fact['metric_code']}-{fact['period_end'][:4]}"
            )
    rebuilt = build(
        read("roster.json"),
        read("sec-labels.json"),
        pdf,
        json.loads((ROOT / "backend/tests/fixtures/p2/p2-data-pilot-v2.json").read_bytes()),
        baseline=baseline,
        frozen_at=current.frozen_at,
    )
    assert (
        rebuilt.model_dump_json(indent=2).encode() + b"\n"
        == (REVIEW / "manifest.json").read_bytes()
    )


@pytest.mark.parametrize(
    "damage", ["value", "scope", "sources", "missing", "duplicate", "industry"]
)
def test_approved_facts_cannot_be_silently_changed_in_v3(damage):
    current, _ = load_manifest(REVIEW / "manifest.json")
    baseline, _ = load_manifest(OLD)
    facts = [f.model_dump() for f in current.facts]
    documents = [d.model_dump() for d in current.documents]
    index = next(
        i for i, f in enumerate(facts) if f["case_id"] == "ashare-600031-2024-total_revenue-2024"
    )
    if damage == "value":
        facts[index]["value"] = "1"
    elif damage == "scope":
        facts[index]["scope"] = "parent"
    elif damage == "sources":
        facts[index]["sources"][0]["row"] += 1
    elif damage == "missing":
        del facts[index]
    elif damage == "duplicate":
        facts.append(deepcopy(facts[index]))
    else:
        documents[0]["industry"] = "changed"
    with pytest.raises(ValueError, match="获批"):
        preserve_labels(facts, documents, baseline)


def test_v3_original_annotation_inputs_and_case_aliases_are_sealed():
    current, digest = load_manifest(REVIEW / "manifest.json")
    evidence = read("evidence.json")
    assert evidence["manifest_sha256"] == digest
    for item in evidence["snapshots"]:
        data = (REVIEW / item["file"]).read_bytes()
        assert len(data) == item["bytes"]
        assert hashlib.sha256(data).hexdigest() == item["sha256"]
    bindings = proof_bindings(current, read("sec-labels.json"), read("pdf-labels.json"))
    assert bindings == read("proof-bindings.json")
    assert len({b["case_id"] for b in bindings}) == 646
    aliases = {
        b["annotation_case_id"]: b["case_id"]
        for b in bindings
        if b["case_id"] != b["annotation_case_id"]
    }
    assert aliases == {
        "ashare-600031-2024-total_operating_revenue-2024": "ashare-600031-2024-total_revenue-2024",
        "ashare-600031-2024-total_operating_revenue-2023": "ashare-600031-2024-total_revenue-2023",
    }
    assert Counter(p["status"] for p in read("audit.json")["official_original_audit"]) == {
        "match": 438
    }


def test_annotation_cannot_lose_original_source_proofs():
    current, _ = load_manifest(REVIEW / "manifest.json")
    pdf = read("pdf-labels.json")
    pdf["original_proofs"].pop()
    with pytest.raises(ValueError, match="缺少原格证明"):
        proof_bindings(current, read("sec-labels.json"), pdf)
