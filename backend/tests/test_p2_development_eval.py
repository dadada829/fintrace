"""冻结核心包的开发切片不能泄漏保留集或改变事实分母。"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_gold_contract import load_manifest  # noqa: E402
from scripts.p2_prepare_development_eval import development  # noqa: E402


def test_real_core_development_slice_preserves_all_labels_and_seals_holdout():
    source, _ = load_manifest(ROOT / "backend/tests/fixtures/p2/p2-gold-v1.json")
    result = development(source)
    members = {d.document_id for d in source.documents if d.split == "development"}
    assert result.documents == [d for d in source.documents if d.document_id in members]
    assert result.facts == [f for f in source.facts if f.document_id in members]
    assert len(result.documents) == 16 and len(result.facts) == 644
    assert result.purpose == "pilot"
    assert "试运行集不能关闭 P2" in result.readiness(approved=True)
    assert all(d.previously_consumed and d.split == "development" for d in result.documents)


def test_development_slice_rejects_unconsumed_report():
    source, _ = load_manifest(ROOT / "backend/tests/fixtures/p2/p2-gold-v1.json")
    documents = list(source.documents)
    index = next(i for i, d in enumerate(documents) if d.split == "development")
    documents[index] = documents[index].model_copy(update={"previously_consumed": False})
    with pytest.raises(ValueError, match="已有生产消费记录"):
        development(source.model_copy(update={"documents": documents}))


def test_development_slice_rejects_pilot_as_core_input():
    source, _ = load_manifest(ROOT / "backend/tests/fixtures/p2/p2-gold-v1.json")
    with pytest.raises(ValueError, match="固定核心候审包"):
        development(development(source))


def test_development_evidence_bytes_and_manifest_remain_bound():
    directory = ROOT / "docs/reviews/p2-development-v1"
    ledger = json.loads((directory / "ledger.json").read_bytes())
    for record in ledger["files"]:
        assert (
            hashlib.sha256((directory / record["file"]).read_bytes()).hexdigest()
            == record["sha256"]
        )
    manifest, digest = load_manifest(directory / "manifest.json")
    binding = json.loads((directory / "binding.json").read_bytes())
    assert digest == binding["development_manifest_sha256"]
    assert len(manifest.facts) == binding["facts"]
    _, core_digest = load_manifest(ROOT / "backend/tests/fixtures/p2/p2-gold-v1.json")
    assert binding["core_manifest_sha256"] == core_digest
