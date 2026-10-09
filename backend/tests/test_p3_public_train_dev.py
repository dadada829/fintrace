"""真实 160 题的来源、切分、历史审批及跨页回归；不依赖未提交的原文缓存。"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.p3_build_public_train_dev import build, preregistered  # noqa: E402
from scripts.p3_evidence_match import covers  # noqa: E402
from scripts.p3_gold_contract import GoldManifest, canonical_sha256, content_sha256  # noqa: E402
from scripts.p3_seal_holdout import GuidelineReceipt  # noqa: E402
from scripts.p3_validate_public_train_dev import (  # noqa: E402
    check_packet,
    source_candidate,
    validate,
)

PACKET = ROOT / "docs/evaluation/p3/public-train-dev-160-draft-v1"


@pytest.fixture(scope="module")
def data():
    return check_packet(PACKET)


def test_real_public_160_preserves_reviewed_50_and_actual_document_split(data):
    gold, catalog, draft = data
    p2, plan, docs, ledger = preregistered(ROOT)
    pilot = GoldManifest.model_validate_json(
        (ROOT / "docs/evaluation/p3/guideline-pilot-50-draft-v1/gold.json").read_bytes()
    )
    assert gold.cases[:50] == pilot.cases
    assert len(gold.cases[50:]) == 110
    assert gold.documents == catalog.documents == docs
    assert len(docs) == 20
    private_documents = {
        d.document_id for d in plan.roster.documents if d.exposure == "owner_certified_unseen"
    }
    assert len(private_documents) == 6
    assert not {d.document_id for d in docs} & private_documents
    assert len(p2["facts"]) == 810 and ledger.events
    assert draft["registry_audit"]["query_family_intersections"]["train/dev"] == []


def test_every_real_source_group_passes_without_a_ranker(data):
    gold, catalog, _ = data
    checked = 0
    for item in gold.cases:
        for group in item.evidence_groups:
            result = covers(
                source_candidate(item, group, catalog), group, case=item, catalog=catalog
            )
            assert result.hit, (item.gold_id, group.group_id, result.reason)
            checked += 1
    assert checked == 203


def test_real_continuation_requires_actual_previous_page_period_cell(data):
    gold, catalog, draft = data
    item = next(c for c in gold.cases if c.gold_id == "public160-delta-ashare-600519-2024")
    group = item.evidence_groups[1]
    source = group.alternatives[0]
    headers = {
        u.key
        for u in catalog.units
        if u.document_id == source.document_id
        and u.is_header
        and u.locator.table_ordinal == source.locator.table_ordinal
    }
    assert source.locator.page == 59
    assert any(u.locator.page == 58 for u in catalog.units if u.key in headers)
    result = covers(
        source_candidate(item, group, catalog, omitted=headers), group, case=item, catalog=catalog
    )
    assert not result.hit
    proof = draft["pdf_continuation_proofs"][0]
    assert proof["pages"] == [58, 59, 60, 61]
    assert proof["header_page"] == 58 and proof["guideline_addendum_reviewed"] is False


def test_real_table_cell_without_its_semantic_label_is_rejected(data):
    gold, catalog, _ = data
    item = next(c for c in gold.cases if c.gold_id == "public160-delta-ashare-600519-2024")
    group = item.evidence_groups[1]
    source = group.alternatives[0]
    omitted = {
        u.key
        for u in catalog.units
        if u.document_id == source.document_id
        and u.locator.kind == "table_cell"
        and u.locator.table_ordinal == source.locator.table_ordinal
        and u.locator.row == source.locator.row
        and u.locator.col == 0
    }
    assert omitted
    assert not covers(
        source_candidate(item, group, catalog, omitted=omitted), group, case=item, catalog=catalog
    ).hit


def test_real_meta_original_quote_is_bound_to_its_actual_dom_position(data):
    gold, catalog, draft = data
    item = next(c for c in gold.cases if c.gold_id == "public160-narrative-meta-2024-1")
    source = item.evidence_groups[0].alternatives[0]
    unit = next(u for u in catalog.units if u.locator == source.locator)
    assert source.locator.source_anchor == "html[1]>body[1]>div[90]#1"
    assert unit.quote_sha256 == "51681ca14869ebb84784e132b081e67157e64b4b76cae135976be3ac04f8267e"
    assert unit.quote == source.quote
    assert draft["html_producer_quote_differences"] == []
    references = source_candidate(item, item.evidence_groups[0], catalog)
    references = references.model_copy(
        update={
            "references": [r for r in references.references if r.unit_key != unit.key],
        }
    )
    assert not covers(references, item.evidence_groups[0], case=item, catalog=catalog).hit


@pytest.mark.parametrize(
    "name", ["guide.md", "gold.json", "sources.json", "continuation-addendum.md"]
)
def test_packet_drift_rejected_before_original_file_access(tmp_path, name):
    packet = tmp_path / "packet"
    shutil.copytree(PACKET, packet)
    (packet / name).write_bytes(b"tampered\n")
    with pytest.raises(ValueError, match="文件摘要漂移"):
        validate(tmp_path / "absent-sources", packet)


def test_stale_p2_rejected_before_original_file_access(tmp_path):
    path = tmp_path / "docs/reviews/p2-core-labels-v5/manifest.json"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"{}")
    with pytest.raises(ValueError, match="冻结 P2 真值漂移"):
        build(tmp_path, tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_missing_actual_consumption_cannot_be_replaced_by_seen_declaration(tmp_path):
    for name in (
        "docs/reviews/p2-core-labels-v5/manifest.json",
        "docs/reviews/p2-core-labels-v5/approval.json",
        "docs/evaluation/p3/annotation-guide-v1.md",
        "docs/evaluation/p3/holdout-qualification-v1/document-split-v2.json",
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, path)
    path = tmp_path / "docs/reviews/p2-core-v5-first-run/consumption.json"
    path.parent.mkdir(parents=True)
    ledger = json.loads((ROOT / path.relative_to(tmp_path)).read_bytes())
    ledger["events"] = []
    path.write_text(json.dumps(ledger), encoding="utf-8")
    with pytest.raises(ValueError, match="已有验收消费记录"):
        preregistered(tmp_path)


def test_public_160_is_not_formal_or_an_independent_review_receipt(data):
    gold, _, draft = data
    formal_claim = GoldManifest.model_validate(
        {**gold.model_dump(mode="json"), "purpose": "formal"}
    )
    reasons = formal_claim.readiness(require_bindings=True)
    assert any("200" in reason for reason in reasons)
    assert any("负例" in reason for reason in reasons)
    assert any("binding" in reason for reason in reasons)
    with pytest.raises(ValidationError):
        GuidelineReceipt.model_validate(draft)
    assert not draft["independent_review_complete"]
    assert not draft["task4_formal_ready"]


def test_builder_never_overwrites_prior_packet(tmp_path):
    (tmp_path / "sentinel").write_bytes(b"original")
    with pytest.raises(FileExistsError, match="不覆盖"):
        build(tmp_path, tmp_path)
    assert (tmp_path / "sentinel").read_bytes() == b"original"


def test_rehashed_false_review_claim_is_rejected(tmp_path):
    packet = tmp_path / "packet"
    shutil.copytree(PACKET, packet)
    draft = json.loads((packet / "draft.json").read_bytes())
    draft["independent_review_complete"] = True
    (packet / "draft.json").write_text(json.dumps(draft), encoding="utf-8")
    request = json.loads((packet / "review-request.json").read_bytes())
    request["files"]["draft.json"] = content_sha256((packet / "draft.json").read_bytes())
    request["artifact_sha256"] = canonical_sha256(request["files"])
    (packet / "review-request.json").write_text(json.dumps(request), encoding="utf-8")
    with pytest.raises(ValueError, match="复核边界不符"):
        check_packet(packet)
