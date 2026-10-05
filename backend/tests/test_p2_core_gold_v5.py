"""v5 新未见年报候审包：独立来源、旧审批沿用和冻结边界。"""

import hashlib
import json
import sys
from collections import Counter
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_build_core_v5 import annotate_pdf, original_label  # noqa: E402
from scripts.p2_build_fresh_core import retained  # noqa: E402
from scripts.p2_consumption import ConsumptionRegistry, Ledger, Report  # noqa: E402
from scripts.p2_gold_contract import Approval, load_manifest, timestamp  # noqa: E402

REVIEW = ROOT / "docs/reviews/p2-core-labels-v5"
PREVIOUS = ROOT / "docs/reviews/p2-core-labels-v4"
NEW_IDS = {"intc-2024", "adbe-2024", "ashare-600660-2024", "ashare-600585-2024"}
LEDGER_INPUT = "docs/evaluation/p2-consumption-v1.json"
AUDIT_SNAPSHOTS = {
    LEDGER_INPUT: REVIEW / "consumption-at-freeze.json",
    # 保留审计绑定的原测试字节；维护本用例不应改写历史候选的代码指纹。
    "backend/tests/test_p2_core_gold_v5.py": ROOT
    / "docs/review/2026-10-05-p3-commit-validation-evidence/test_p2_core_gold_v5.py.snapshot",
}


@pytest.mark.parametrize(
    "case",
    json.loads(
        (ROOT / "backend/tests/fixtures/p2/p2-v5-original-label-regressions.json").read_bytes()
    )["cases"],
)
def test_real_conch_cropped_grid_labels_never_change_fact_identity(case):
    from scripts.p2_annotate_pdf_core import LABELS

    label = original_label(case["words"], case["label_bbox"], case["label_right"])
    assert label == case["expected_original_label"]
    assert LABELS[label] != LABELS[case["grid_label"]]


def read(name):
    return json.loads((REVIEW / name).read_bytes())


def test_v5_preserves_approved_644_development_facts_and_references():
    current, _ = load_manifest(REVIEW / "manifest.json")
    previous, digest = load_manifest(PREVIOUS / "manifest.json")
    Approval.model_validate_json((PREVIOUS / "approval.json").read_bytes()).verify(
        digest, frozen_at=previous.frozen_at, started_at=current.frozen_at
    )
    documents, facts = retained(read("roster.json"), previous)
    assert len(documents) == 16 and len(facts) == 644
    assert [d.model_dump() for d in current.documents if d.split == "development"] == documents
    assert [f.model_dump() for f in current.facts if f.document_id not in NEW_IDS] == facts


def test_v5_has_fixed_twenty_reports_and_four_truly_fresh_at_freeze():
    current, digest = load_manifest(REVIEW / "manifest.json")
    assert len(current.documents) == 20
    assert Counter(d.market for d in current.documents) == {"SEC": 10, "A_SHARE": 10}
    assert {d.document_id for d in current.documents if d.split == "holdout"} == NEW_IDS
    assert min(Counter(f.document_id for f in current.facts).values()) >= 20
    assert current.readiness(approved=False) == ["缺少绑定 manifest SHA256 的人工审批"]
    state = read("audit.json")["consumption"]
    assert state["consumed"] == [] and set(state["fresh"]) == NEW_IDS
    assert digest == read("audit.json")["manifest_sha256"]
    baseline, ledger = ConsumptionRegistry().read()
    prior = [r.report for r in baseline.reports]
    prior += [
        d
        for e in ledger.events
        if timestamp(e.claim.started_at) <= timestamp(current.frozen_at)
        for d in e.claim.documents
    ]
    for doc in current.documents:
        if doc.document_id in NEW_IDS:
            report = Report.from_document(doc)
            assert report.identity not in {p.identity for p in prior}
            assert report.sha256 not in {p.sha256 for p in prior}


def test_v5_all_original_cells_and_new_source_proofs_cover_the_frozen_cases():
    manifest, _ = load_manifest(REVIEW / "manifest.json")
    audit = read("original-cell-audit.json")
    assert audit["status"] == "original_cells_verified"
    assert audit["counts"]["mismatch"] == 0
    assert audit["counts"]["facts"] == len(manifest.facts)
    assert audit["counts"]["sources"] == sum(len(f.sources) for f in manifest.facts)
    assert {c["case_id"] for c in audit["cases"]} == {f.case_id for f in manifest.facts}
    assert all(c["sources"] and all(s["match"] for s in c["sources"]) for c in audit["cases"])
    new_facts = [f for f in manifest.facts if f.document_id in NEW_IDS]
    assert {p["case_id"] for p in read("new-proofs.json")} == {f.case_id for f in new_facts}
    assert sum(len(f.sources) for f in new_facts) == len(read("new-proofs.json"))


def test_v5_snapshot_hashes_and_input_byte_bindings_are_complete():
    evidence = read("evidence.json")
    for item in evidence["snapshots"]:
        raw = (REVIEW / item["file"]).read_bytes()
        assert len(raw) == item["bytes"]
        assert hashlib.sha256(raw).hexdigest() == item["sha256"]
    for name, expected in read("audit.json")["provenance"]["inputs"].items():
        # 审计绑定冻结输入；正式验收会追加消费事件，不能拿活跃日志冒充冻结快照。
        path = AUDIT_SNAPSHOTS.get(name, ROOT / name)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
    frozen = Ledger.model_validate_json((REVIEW / "consumption-at-freeze.json").read_bytes())
    _, current = ConsumptionRegistry().read()
    assert current.baseline_sha256 == frozen.baseline_sha256
    assert current.events[: len(frozen.events)] == frozen.events


def test_fuyao_continuations_keep_original_period_and_consolidated_row_region():
    current, _ = load_manifest(REVIEW / "manifest.json")
    facts = [f for f in current.facts if f.document_id == "ashare-600660-2024"]
    assert {f.period_end for f in facts} == {"2024-12-31", "2023-12-31"}
    assert all(f.scope == "consolidated" and f.unit == "元" and f.scale == 1 for f in facts)
    assert {s.page for f in facts for s in f.sources} == {89, 90, 91}
    assert all(s.bbox[3] < 405.94 for f in facts for s in f.sources if s.page == 91)
    proofs = [p for p in read("new-proofs.json") if p["case_id"].startswith("ashare-600660-")]
    assert all(p["declaration_page"] == 89 for p in proofs)


@pytest.mark.parametrize(
    "field,value", [("unit", "千"), ("scale", 1000), ("currency", "USD"), ("scope", "parent")]
)
def test_new_pdf_labels_require_the_original_declared_unit_and_scope(field, value):
    document = next(
        d for d in read("roster.json")["documents"] if d["document_id"] == "ashare-600660-2024"
    )
    plan = deepcopy(read("annotation-plan.json")[document["document_id"]])
    plan[field] = value
    with pytest.raises(ValueError, match="人民币元"):
        annotate_pdf(document, plan)


def test_continuation_cannot_enter_real_parent_statement_on_same_page():
    document = next(
        d for d in read("roster.json")["documents"] if d["document_id"] == "ashare-600660-2024"
    )
    plan = deepcopy(read("annotation-plan.json")[document["document_id"]])
    plan["row_regions"]["91"][1] = 500
    with pytest.raises(ValueError, match="跨入母公司"):
        annotate_pdf(document, plan)


def test_continuation_cannot_inherit_a_future_page_declaration():
    document = next(
        d for d in read("roster.json")["documents"] if d["document_id"] == "ashare-600660-2024"
    )
    plan = deepcopy(read("annotation-plan.json")[document["document_id"]])
    plan["declaration_pages"]["89"] = 90
    with pytest.raises(ValueError, match="续页声明"):
        annotate_pdf(document, plan)
