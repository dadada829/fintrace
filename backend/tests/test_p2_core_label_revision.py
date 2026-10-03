"""真实指标标注失败的修订、原生行证明、完整分母和候审字节契约。"""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.extractor import extract_table
from app.facts.models import Scope

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_annotate_pdf_core import LABELS  # noqa: E402
from scripts.p2_development_tables import restored_table  # noqa: E402
from scripts.p2_gold_contract import Approval, load_manifest  # noqa: E402
from scripts.p2_revise_core_labels import (  # noqa: E402
    CASE_IDS,
    PARENT_SHA256,
    revise,
    verify_original,
    write_review,
)

PARENT = ROOT / "backend/tests/fixtures/p2/p2-gold-v1.json"
CURRENT = ROOT / "backend/tests/fixtures/p2/p2-gold-v1-revision-2.json"
CORRECTIONS = ROOT / "backend/tests/fixtures/p2/p2-core-label-corrections-v2.json"
REVIEW = ROOT / "docs/reviews/p2-core-labels-v2"


def test_revision_preserves_every_document_value_source_and_denominator_except_two_metric_codes():
    parent, old_hash = load_manifest(PARENT)
    current, new_hash = load_manifest(CURRENT)
    corrections = json.loads(CORRECTIONS.read_bytes())
    regenerated = revise(parent, old_hash, corrections, current.frozen_at)
    assert regenerated == current
    assert current.model_dump_json(indent=2).encode() + b"\n" == CURRENT.read_bytes()
    assert old_hash == PARENT_SHA256 and new_hash != old_hash
    assert parent.documents == current.documents and len(current.documents) == 20
    assert len(parent.facts) == len(current.facts) == 781
    changed = []
    for old, new in zip(parent.facts, current.facts, strict=True):
        expected = old.model_dump()
        if old.case_id in CASE_IDS:
            changed.append(old.case_id)
            expected["metric_code"] = "total_operating_revenue"
        assert expected == new.model_dump()
    assert set(changed) == CASE_IDS
    assert current.readiness(approved=False) == ["缺少绑定 manifest SHA256 的人工审批"]
    assert all(not d.previously_consumed for d in current.documents if d.split == "holdout")


def test_two_real_original_row_labels_are_bound_to_the_same_native_amount_row():
    parent, _ = load_manifest(PARENT)
    corrections = json.loads(CORRECTIONS.read_bytes())
    proofs = verify_original(parent, corrections)
    audit = json.loads((REVIEW / "audit.json").read_bytes())
    assert proofs == audit["corrections"]
    assert len(proofs) == 2 and LABELS["营业总收入"] == "total_operating_revenue"
    assert all(p["original_label"]["text"] == "一、营业总收入" for p in proofs)


@pytest.mark.parametrize("mutation", ["missing_case", "wrong_amount", "wrong_label", "wrong_hash"])
def test_revision_rejects_changed_proof_or_reduced_correction_denominator(mutation):
    parent, old_hash = load_manifest(PARENT)
    current, _ = load_manifest(CURRENT)
    corrections = deepcopy(json.loads(CORRECTIONS.read_bytes()))
    if mutation == "missing_case":
        corrections["corrections"].pop()
    elif mutation == "wrong_amount":
        corrections["corrections"][0]["original_raw_amount"] = "77,773,391"
    elif mutation == "wrong_label":
        corrections["corrections"][0]["original_label"]["text"] = "其中：营业收入"
    else:
        corrections["parent_manifest_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        revise(parent, old_hash, corrections, current.frozen_at)


def test_old_review_approval_cannot_authorize_revised_gold():
    current, new_hash = load_manifest(CURRENT)
    approval = Approval(
        manifest_sha256=PARENT_SHA256,
        reviewer="旧版审核证据",
        confirmed_at=current.frozen_at,
        evidence="原版确认不能覆盖修订2",
    )
    with pytest.raises(ValueError, match="hash 不一致"):
        approval.verify(new_hash, frozen_at=current.frozen_at, started_at=current.frozen_at)


def test_revised_human_review_complete_format_remains_byte_frozen(tmp_path):
    current, new_hash = load_manifest(CURRENT)
    audit = json.loads((REVIEW / "audit.json").read_bytes())
    assert audit["manifest_sha256"] == new_hash and audit["status"] == "pending_human_review"
    target = tmp_path / "human-review.md"
    write_review(target, current, CURRENT, audit["inputs"], audit["official_original_audit"])
    assert target.read_bytes() == (REVIEW / "human-review.md").read_bytes()
    assert len(audit["official_original_audit"]) == 445
    original = json.loads((REVIEW / "original-cell-audit.json").read_bytes())
    assert original["manifest_sha256"] == new_hash
    assert original["counts"]["facts"] == 781 and original["counts"]["sources"] == 863
    assert original["counts"]["mismatch"] == 0


def test_revised_sany_identities_use_exact_frozen_original_amount_and_source():
    current, _ = load_manifest(CURRENT)
    fixture = json.loads(
        (
            ROOT / "backend/tests/fixtures/p2/development-tables-v1/ashare-600031-2024.json"
        ).read_bytes()
    )
    captured = next(r for r in fixture["tables"] if r["table"]["ordinal"] == 3)
    table = restored_table(captured["table"])
    candidates = extract_table(table, scope=Scope(captured["scope"])).candidates
    for fact in current.facts:
        if fact.case_id not in CASE_IDS:
            continue
        matches = [
            c
            for c in candidates
            if c.metric_code == fact.metric_code
            and c.period_end.isoformat() == fact.period_end
            and c.value == Decimal(fact.value)
            and c.source_cell == (fact.sources[0].row, fact.sources[0].col)
            and c.scope.value == fact.scope
            and c.unit == fact.unit
            and c.scale == fact.scale
            and c.currency == fact.currency
        ]
        assert len(matches) == 1
