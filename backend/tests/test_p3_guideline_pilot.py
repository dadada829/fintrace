"""真实 50 题草案须保留来源语义及复核边界；离线测试不依赖原报告缓存。"""

from __future__ import annotations

import json
import shutil
import sys
from collections import Counter
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.p3_build_guideline_pilot import QUOTAS, build, signature  # noqa: E402
from scripts.p3_evidence_match import (  # noqa: E402
    MatchCandidate,
    SourceCatalog,
    SourceReference,
    covers,
)
from scripts.p3_gold_contract import (  # noqa: E402
    GoldManifest,
    canonical_sha256,
    content_sha256,
)
from scripts.p3_seal_holdout import GuidelineReceipt  # noqa: E402
from scripts.p3_validate_guideline_pilot import FILES, validate  # noqa: E402

PACKET = ROOT / "docs/evaluation/p3/guideline-pilot-50-draft-v1"


@pytest.fixture(scope="module")
def data():
    gold = GoldManifest.model_validate_json((PACKET / "gold.json").read_bytes())
    catalog = SourceCatalog.model_validate_json((PACKET / "sources.json").read_bytes())
    return gold, catalog


def candidate(item, evidence, catalog, *, omitted=()):
    return MatchCandidate(
        candidate_id="real-source-test",
        catalog_sha256=catalog.fingerprint,
        parser_version=catalog.parser_version,
        locator_version="locator-v1",
        normalization_version="quote-norm-v1",
        space=evidence.space,
        table_kind="row" if evidence.space == "table" else None,
        references=[
            SourceReference(unit_key=u.key, quote=u.quote)
            for u in catalog.units
            if u.document_id in item.allowed_document_ids and u.key not in omitted
        ],
        fact=next((a.fact for a in item.answer_slots or [] if a.fact), None)
        if evidence.space == "fact"
        else None,
        calculation=next((a for a in item.answer_slots or [] if a.calculation), None)
        if evidence.space == "calc"
        else None,
    )


def test_real_50_case_contract_and_packet_hash(data):
    gold, catalog = data
    request = json.loads((PACKET / "review-request.json").read_bytes())
    assert set(request["files"]) == FILES
    assert canonical_sha256(request["files"]) == request["artifact_sha256"]
    for name, digest in request["files"].items():
        assert content_sha256((PACKET / name).read_bytes()) == digest
    assert len(gold.cases) == 50 and Counter(c.kind for c in gold.cases) == QUOTAS
    assert Counter(c.split for c in gold.cases) == {"train": 50}
    assert all(d.exposure == "seen" for d in gold.documents)
    assert catalog.documents == gold.documents
    assert all(c.binding.state == "unbound" for c in gold.cases)
    assert sum(len(c.evidence_groups) for c in gold.cases) == 65


def test_all_real_source_groups_are_replayable(data):
    gold, catalog = data
    for item in gold.cases:
        for evidence in item.evidence_groups:
            result = covers(
                candidate(item, evidence, catalog), evidence, case=item, catalog=catalog
            )
            assert result.hit, (item.gold_id, evidence.group_id, result.reason)


def test_real_pdf_numeric_cell_without_period_context_is_rejected(data):
    gold, catalog = data
    item = next(
        c
        for c in gold.cases
        if c.kind == "structured" and c.evidence_groups[0].alternatives[0].locator.page is not None
    )
    evidence = item.evidence_groups[0]
    headers = {key for context in catalog.contexts for key in context.period_header_keys}
    result = covers(
        candidate(item, evidence, catalog, omitted=headers), evidence, case=item, catalog=catalog
    )
    assert not result.hit
    assert result.reason == "structured_identity_value_or_inputs_mismatch"


def test_rewording_does_not_increase_real_case_denominator(data):
    gold, _ = data
    original = gold.cases[0]
    reworded = original.model_copy(update={"gold_id": "different-id", "query": "请换个问法"})
    assert signature(reworded) == signature(original)
    old = GoldManifest.model_validate_json(
        (ROOT / "backend/tests/fixtures/p3/public-gold-v2.json").read_bytes()
    )
    assert not ({signature(c) for c in old.cases} & {signature(c) for c in gold.cases})


def test_packet_drift_is_rejected_before_reading_original_sources(tmp_path):
    packet = tmp_path / "packet"
    shutil.copytree(PACKET, packet)
    (packet / "guide.md").write_text("错误修订", encoding="utf-8")
    with pytest.raises(ValueError, match="摘要漂移"):
        validate(tmp_path / "absent-source-root", packet)


def test_stale_p2_truth_is_rejected_before_source_loading(tmp_path):
    source = tmp_path / "docs/reviews/p2-core-labels-v5/manifest.json"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"{}")
    with pytest.raises(ValueError, match="冻结 P2 参考摘要不符"):
        build(tmp_path, tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_builder_refuses_to_overwrite_existing_packet(tmp_path):
    output = tmp_path / "packet"
    output.mkdir()
    (output / "sentinel").write_bytes(b"original")
    with pytest.raises(FileExistsError, match="不覆盖"):
        build(tmp_path, output)
    assert (output / "sentinel").read_bytes() == b"original"


def test_source_audit_and_old_p2_approval_cannot_become_reviewed_receipt():
    draft = json.loads((PACKET / "draft.json").read_bytes())
    assert draft["independent_review_complete"] is False
    assert draft["formal_acceptance"] is False
    with pytest.raises(ValidationError):
        GuidelineReceipt.model_validate(draft)
