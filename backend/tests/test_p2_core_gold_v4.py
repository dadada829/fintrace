"""F-02 新候审数据的字节、真实日期/主体列和旧审批沿用边界；不消费生产保留集。"""

import hashlib
import json
import sys
from collections import Counter
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_build_fresh_core import retained  # noqa: E402
from scripts.p2_consumption import ConsumptionRegistry, Report  # noqa: E402
from scripts.p2_gold_contract import Approval, load_manifest, timestamp  # noqa: E402

REVIEW = ROOT / "docs/reviews/p2-core-labels-v4"
PREVIOUS = ROOT / "docs/reviews/p2-core-labels-v3"


def read(name):
    return json.loads((REVIEW / name).read_bytes())


def test_v4_keeps_all_644_approved_development_facts_and_original_references():
    current, _ = load_manifest(REVIEW / "manifest.json")
    previous, digest = load_manifest(PREVIOUS / "manifest.json")
    Approval.model_validate_json((PREVIOUS / "approval.json").read_bytes()).verify(
        digest, frozen_at=previous.frozen_at, started_at=current.frozen_at
    )
    documents, facts = retained(read("roster.json"), previous)
    assert len(documents) == 16 and len(facts) == 644
    assert [d.model_dump() for d in current.documents if d.split == "development"] == documents
    assert [
        f.model_dump()
        for f in current.facts
        if f.document_id in {d["document_id"] for d in documents}
    ] == facts


def test_v4_fixed_denominator_and_actual_unseen_membership_are_complete():
    current, digest = load_manifest(REVIEW / "manifest.json")
    assert len(current.documents) == 20 and len(current.facts) == 805
    assert Counter(d.market for d in current.documents) == {"SEC": 10, "A_SHARE": 10}
    assert min(Counter(f.document_id for f in current.facts).values()) == 22
    assert current.readiness(approved=False) == ["缺少绑定 manifest SHA256 的人工审批"]
    state = read("audit.json")["consumption"]  # 只断言冻结时快照，正式首跑后消费状态允许前进。
    assert state["consumed"] == [] and set(state["fresh"]) == {
        "ko-2024",
        "csco-2025",
        "ashare-000651-2024",
        "ashare-600600-2024",
    }
    assert digest == read("audit.json")["manifest_sha256"]
    baseline, ledger = ConsumptionRegistry().read()
    prior = [r.report for r in baseline.reports]
    prior += [
        d
        for e in ledger.events
        if timestamp(e.claim.started_at) <= timestamp(current.frozen_at)
        for d in e.claim.documents
    ]
    assert all(
        Report.from_document(d).identity not in {p.identity for p in prior}
        and d.artifact.sha256 not in {p.sha256 for p in prior}
        for d in current.documents
        if d.split == "holdout"
    )
    if (REVIEW / "approval.json").exists():
        from datetime import UTC, datetime

        Approval.model_validate_json((REVIEW / "approval.json").read_bytes()).verify(
            digest, frozen_at=current.frozen_at, started_at=datetime.now(UTC).isoformat()
        )


def test_gree_actual_opening_date_is_not_rewritten_to_previous_december():
    current, _ = load_manifest(REVIEW / "manifest.json")
    facts = [f for f in current.facts if f.document_id == "ashare-000651-2024"]
    assert len(facts) == 30
    assert {f.period_end for f in facts} == {"2024-12-31", "2024-01-01"}
    assert all(f.period_start is None and f.period_type == "point_in_time" for f in facts)
    assert {s.page for f in facts for s in f.sources} == {111, 112}


def test_tsingtao_dashed_consolidated_borrowing_never_uses_parent_amount():
    current, _ = load_manifest(REVIEW / "manifest.json")
    facts = [f for f in current.facts if f.document_id == "ashare-600600-2024"]
    assert len(facts) == 34 and all(f.scope == "consolidated" for f in facts)
    assert not any(f.metric_code == "short_term_borrowings" for f in facts)
    diagnostics = read("audit.json")["annotation_diagnostics"]
    assert len(diagnostics) == 2
    assert {d["label"] for d in diagnostics} == {"短期借款"}
    assert all(d["document_id"] == "ashare-600600-2024" for d in diagnostics)


def test_v4_every_frozen_case_and_source_has_original_cell_audit():
    current, _ = load_manifest(REVIEW / "manifest.json")
    audit = read("original-cell-audit.json")
    assert audit["status"] == "original_cells_verified"
    assert audit["counts"] == {
        "facts": 805,
        "sources": 865,
        "per_market": {"SEC": 449, "A_SHARE": 356},
        "mismatch": 0,
    }
    assert {c["case_id"] for c in audit["cases"]} == {f.case_id for f in current.facts}
    assert all(c["sources"] and all(s["match"] for s in c["sources"]) for c in audit["cases"])
    proofs = read("new-proofs.json")
    new_ids = {d.document_id for d in current.documents if d.split == "holdout"}
    assert {p["case_id"] for p in proofs} == {
        f.case_id for f in current.facts if f.document_id in new_ids
    }
    assert Counter(c["status"] for c in read("audit.json")["official_original_audit"]) == {
        "match": 97
    }


def test_v4_package_and_independent_plan_snapshots_are_byte_bound():
    evidence = read("evidence.json")
    for item in evidence["snapshots"]:
        raw = (REVIEW / item["file"]).read_bytes()
        assert len(raw) == item["bytes"]
        assert hashlib.sha256(raw).hexdigest() == item["sha256"]
    bindings = read("audit.json")["provenance"]
    assert (
        bindings["plan_sha256"]
        == hashlib.sha256(
            (ROOT / "backend/tests/fixtures/p2/p2-core-annotation-plan-v4.json").read_bytes()
        ).hexdigest()
    )
    assert (
        bindings["selection_sha256"]
        == hashlib.sha256(
            (ROOT / "backend/tests/fixtures/p2/p2-core-selection-v4.json").read_bytes()
        ).hexdigest()
    )
    assert (
        bindings["builder_sha256"]
        == hashlib.sha256((ROOT / "scripts/p2_build_fresh_core.py").read_bytes()).hexdigest()
    )


@pytest.mark.parametrize("field", ["split", "artifact", "report_year"])
def test_retained_report_identity_and_bytes_cannot_silently_change(field):
    previous, _ = load_manifest(PREVIOUS / "manifest.json")
    roster = deepcopy(read("roster.json"))
    doc = roster["documents"][0]
    if field == "artifact":
        doc[field]["sha256"] = "0" * 64
    elif field == "report_year":
        doc[field] += 1
    else:
        # 保留开发成员的消费状态也属于原审批身份，不能洗为未见。
        doc["previously_consumed"] = False
    with pytest.raises(ValueError, match="沿用开发报告"):
        retained(roster, previous)
