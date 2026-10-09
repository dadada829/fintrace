"""真实四份原件身份/旧错年缓存回归；CI 不下载文件或读取私有正文。"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.p3_complete_public_sources import (  # noqa: E402
    PUBLIC_IDS,
    build,
    public_path,
    select_inputs,
    verify_pdf,
    verify_sec,
)
from scripts.p3_gold_contract import content_sha256  # noqa: E402
from scripts.p3_split_contract import DocumentPlan, SplitArtifact  # noqa: E402

PACKET = ROOT / "docs/evaluation/p3/public-source-completion-v1"
EVIDENCE = ROOT / "docs/implementation/2026-10-09-p3-public-source-completion-evidence"


@pytest.fixture(scope="module")
def data():
    source, old = select_inputs(ROOT)
    updated = DocumentPlan.model_validate_json((PACKET / "document-split-v3.json").read_bytes())
    records = json.loads((PACKET / "source-records.json").read_bytes())["records"]
    return source, old, updated, {r["document_id"]: r for r in records}


def test_actual_30_source_hashes_preserve_splits_and_existing_26(data):
    _, old, plan, records = data
    assert len(plan.roster.documents) == 30
    assert all(d.source_sha256 is not None for d in plan.roster.documents)
    assert plan.groups == old.groups
    assert Counter(g.split for g in plan.groups) == {"train": 14, "dev": 10, "holdout": 6}
    existing = {d.document_id: d for d in old.roster.documents}
    unchanged = [d for d in plan.roster.documents if d.document_id not in PUBLIC_IDS]
    assert len(unchanged) == 26 and all(d == existing[d.document_id] for d in unchanged)
    assert len([d for d in unchanged if d.qualification is not None]) == 6
    assert len(records) == 4 and not (set(records) & {d.document_id for d in unchanged})


def test_actual_primary_identity_proofs_and_packet_digests(data):
    source, _, plan, records = data
    candidates = {d["candidate_id"]: d for d in source["new_candidates"]}
    docs = {d.document_id: d for d in plan.roster.documents}
    for key, record in records.items():
        doc, proof = docs[key], record["proof"]
        assert doc.exposure == "seen"
        assert record["source_sha256"] == doc.source_sha256
        assert record["owner_license_review"] == "owner_pending"
        if doc.source_kind == "html_filing":
            verify_sec(proof["fields"], doc, candidates[key]["report_date"])
        else:
            verify_pdf(proof["native_cover_text"], proof["pages"], doc)
    manifest = json.loads((PACKET / "completion-manifest.json").read_bytes())
    assert all(
        content_sha256((PACKET / name).read_bytes()) == digest
        for name, digest in manifest["files"].items()
    )
    assert manifest["public_gold_sha256"] == content_sha256(
        (ROOT / "docs/evaluation/p3/public-train-dev-160-draft-v1/gold.json").read_bytes()
    )


def test_actual_2026_nvidia_cache_cannot_be_registered_as_2024(data):
    _, _, plan, _ = data
    old_cache = json.loads((EVIDENCE / "rejected-nvidia-cache.json").read_bytes())
    doc = next(d for d in plan.roster.documents if d.document_id == "nvda-2024")
    assert old_cache["fields"]["DocumentFiscalYearFocus"] == "2026"
    assert old_cache["rejected"] is True
    with pytest.raises(ValueError, match="财年"):
        verify_sec(old_cache["fields"], doc, "2024-01-28")


def test_actual_oracle_cover_cannot_be_relabelled_nvidia(data):
    _, _, plan, records = data
    doc = next(d for d in plan.roster.documents if d.document_id == "nvda-2024")
    with pytest.raises(ValueError, match="主体"):
        verify_sec(records["orcl-2024"]["proof"]["fields"], doc, "2024-01-28")


def test_actual_sec_period_not_just_fiscal_year_is_checked(data):
    _, _, plan, records = data
    doc = next(d for d in plan.roster.documents if d.document_id == "orcl-2024")
    with pytest.raises(ValueError, match="精确报告日"):
        verify_sec(records["orcl-2024"]["proof"]["fields"], doc, "2024-12-31")


def test_actual_icbc_cover_cannot_be_relabelled_longi(data):
    _, _, plan, records = data
    doc = next(d for d in plan.roster.documents if d.document_id == "ashare-601012-2023")
    proof = records["ashare-601398-2023"]["proof"]
    with pytest.raises(ValueError, match="主体/年度"):
        verify_pdf(proof["native_cover_text"], proof["pages"], doc)


def test_annual_summary_is_not_accepted_as_actual_full_report(data):
    _, _, plan, records = data
    doc = next(d for d in plan.roster.documents if d.document_id == "ashare-601012-2023")
    proof = records[doc.document_id]["proof"]
    with pytest.raises(ValueError, match="完整年报"):
        verify_pdf(proof["native_cover_text"] + "年度报告摘要", proof["pages"], doc)


def test_source_completion_does_not_close_formal_preparation(data):
    _, _, plan, _ = data
    split = SplitArtifact.model_validate_json((PACKET / "split-v3.json").read_bytes())
    assert split.document_plan == plan and len(split.questions) == 160
    assert split.audit["qualified_holdout_documents_declared"] == 6
    assert split.task4_formal_ready is False
    assert "live_private_isolation_not_verified" in split.incomplete
    assert "protocol_adoption_pending" in split.incomplete
    assert split.audit["matrix"]["holdout"]["questions"] == 0
    assert "source_hashes_incomplete" not in split.incomplete
    assert "formal_200_and_type_denominators_incomplete" in split.incomplete


def test_stale_metadata_is_rejected_before_reading_source_files(tmp_path):
    base = tmp_path / "docs/evaluation/p3/holdout-qualification-v1"
    base.mkdir(parents=True)
    (base / "source-roster-owner-declarations.json").write_bytes(b"{}")
    (base / "document-split-v2.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="冻结元数据漂移"):
        build(tmp_path, tmp_path / "absent-cache", tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_existing_packet_cannot_be_overwritten(tmp_path):
    (tmp_path / "sentinel").write_bytes(b"original")
    with pytest.raises(FileExistsError, match="不覆盖"):
        build(tmp_path, tmp_path / "cache", tmp_path)
    assert (tmp_path / "sentinel").read_bytes() == b"original"


def test_source_cache_path_cannot_escape_public_root(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    with pytest.raises(PermissionError, match="工程根"):
        public_path(root, tmp_path, "outside-source.pdf")
