"""实际采纳包与私有复核的前置拒绝回归；不读取 Holdout 正文。"""

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p3_record_private_review as review  # noqa: E402
from scripts.p3_adopted_protocol import load_adopted  # noqa: E402
from scripts.p3_gold_contract import content_sha256  # noqa: E402


def test_actual_adoption_preserves_policy_and_does_not_fabricate_eight_bindings():
    path = ROOT / "docs/evaluation/p3/protocol-adopted-v1/gates.json"
    gates = load_adopted(path)
    assert gates.readiness() == []
    assert len(gates.readiness(require_bindings=True)) == 8
    assert gates.ceiling.recall_min == gates.ceiling.complete_min == 0.95


def test_rehashed_adoption_cannot_change_a_frozen_threshold(tmp_path):
    shutil.copytree(ROOT / "docs/evaluation/p3/protocol-adopted-v1", tmp_path / "adopted")
    path = tmp_path / "adopted/gates.json"
    data = json.loads(path.read_bytes())
    data["ceiling"]["recall_min"] = 0.5
    path.write_text(json.dumps(data), encoding="utf-8")
    hashes_path = path.parent / "files.sha256.json"
    hashes = json.loads(hashes_path.read_bytes())
    hashes["gates.json"] = content_sha256(path.read_bytes())
    hashes_path.write_text(json.dumps(hashes), encoding="utf-8")
    with pytest.raises(ValueError, match="receipt_or_policy_mismatch"):
        load_adopted(path)


def test_owner_book_drift_is_rejected_before_private_gold_and_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(review, "prepare_root", lambda root: root)
    monkeypatch.setattr(review, "owner_file", lambda root, path: b"changed book")
    monkeypatch.setattr(review, "load_gold", lambda *a, **kw: pytest.fail("must not read Gold"))
    with pytest.raises(ValueError, match="book_changed"):
        review.record(tmp_path, "previous", "new", "draft", "0" * 64)
    assert not (tmp_path / "new").exists()


def test_owner_review_requires_new_workspace_before_reading_private_files(tmp_path, monkeypatch):
    monkeypatch.setattr(review, "prepare_root", lambda root: root)
    monkeypatch.setattr(review, "owner_file", lambda *a: pytest.fail("must not read private file"))
    with pytest.raises(ValueError, match="new_review_version_required"):
        review.record(tmp_path, "previous", "previous", "draft", "0" * 64)
