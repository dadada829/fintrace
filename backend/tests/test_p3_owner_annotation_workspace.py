"""私有工作区的元数据/空白与假复核回归；正向 UID/mode 在真实 Linux VM 另验。"""

from __future__ import annotations

import json
import runpy
import sys
import types
from collections import Counter
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import scripts.p3_owner_annotation_workspace as owner  # noqa: E402
from scripts.p3_gold_contract import CONTROL_TYPES, canonical_sha256  # noqa: E402
from scripts.p3_split_contract import DocumentPlan  # noqa: E402

PACKET = ROOT / "docs/evaluation/p3/public-source-completion-v1"


@pytest.fixture(scope="module")
def source():
    plan = DocumentPlan.model_validate_json((PACKET / "document-split-v3.json").read_bytes())
    roster = json.loads((PACKET / "source-roster-snapshot-v2.json").read_bytes())
    return plan, roster


@pytest.fixture
def local_metadata_workspace(tmp_path, monkeypatch, source):
    # Windows 只模拟元数据写入，以不含正文的模板测试业务逻辑；不把此 stub 当权限证据。
    monkeypatch.setattr(owner, "prepare_root", lambda root: root.resolve())
    monkeypatch.setattr(owner, "owner_file", lambda root, path: path.read_bytes())
    plan, roster = source
    owner.initialize(tmp_path, "work", plan, roster)
    return tmp_path, plan, roster


def test_real_six_source_metadata_creates_exact_40_and_21_blank_assignments(source):
    plan, roster = source
    data = owner.assignment_metadata(plan, roster)
    positives = [x for x in data["items"] if x["kind"]]
    negatives = [x for x in data["items"] if x["category"]]
    assert Counter(x["kind"] for x in positives) == owner.COUNTS
    assert len(positives) == 40 and len(negatives) == 21
    assert len({x["assignment_id"] for x in data["items"]}) == 61
    assert Counter(x["category"] for x in negatives) == dict.fromkeys(CONTROL_TYPES, 3)
    assert {d["document_id"] for d in data["documents"]} == set(owner.KEYS)
    assert len(data["documents"]) == 6
    assert all(d["split"] == "holdout" and d["exposure"] == "unseen" for d in data["documents"])
    assert all(
        x["case"] is None and x["control"] is None and x["review"]["status"] == "pending"
        for x in data["items"]
    )


def test_private_source_metadata_mismatch_is_rejected(source):
    plan, roster = source
    stale = deepcopy(roster)
    next(d for d in stale["new_candidates"] if d["candidate_id"] == owner.KEYS[0])[
        "source_sha256"
    ] = "0" * 64
    with pytest.raises(ValueError, match="身份不符"):
        owner.assignment_metadata(plan, stale)


def test_frozen_metadata_and_schema_template_golden(source):
    plan, roster = source
    assert canonical_sha256(owner.assignment_metadata(plan, roster)) == (
        "b8e24932684156fa77ac8175c3437ca3d833f58711d374fa3a68170f4ae11c7f"
    )


def test_engineer_uid_is_rejected_before_path_stat(tmp_path, monkeypatch):
    monkeypatch.setattr(owner.os, "geteuid", lambda: 1000, raising=False)
    with pytest.raises(PermissionError, match="root 控制台"):
        owner.prepare_root(tmp_path / "absent-private-root")


def test_actual_blank_work_items_do_not_become_authored_or_reviewed(local_metadata_workspace):
    root, plan, roster = local_metadata_workspace
    result = owner.check(root, "work", plan, roster)
    assert len(list((root / "work").glob("*.json"))) == 62
    assert result["status"] == "annotation_incomplete"
    assert result["questions_authored"] == result["controls_authored"] == 0
    assert result["owner_review_declarations_bound"] == result["invalid_work_items"] == 0
    assert result["formal_acceptance"] is False
    assert result["engineering_privileged_isolation_verified"] is False


def test_blank_work_items_cannot_be_assembled_into_gold(local_metadata_workspace):
    root, plan, roster = local_metadata_workspace
    with pytest.raises(ValueError, match="未齐"):
        owner.assemble(root, "work", "v1", plan, roster)
    assert not (root / "work/drafts").exists()


def test_initializer_never_overwrites_existing_owner_work(local_metadata_workspace):
    root, plan, roster = local_metadata_workspace
    path = root / "work/owner-positive-001.json"
    path.write_bytes(b"owner-original")
    with pytest.raises(FileExistsError, match="禁止覆盖"):
        owner.initialize(root, "work", plan, roster)
    assert path.read_bytes() == b"owner-original"


def test_blank_item_with_fabricated_review_is_reported_invalid(local_metadata_workspace):
    root, plan, roster = local_metadata_workspace
    path = root / "work/owner-positive-001.json"
    item = json.loads(path.read_bytes())
    item["review"] = {
        "status": "reviewed",
        "reviewer_id": "not-an-actual-review",
        "content_sha256": "0" * 64,
    }
    path.write_text(json.dumps(item), encoding="utf-8")
    result = owner.check(root, "work", plan, roster)
    assert result["invalid_work_items"] == 1
    assert result["questions_authored"] == result["owner_review_declarations_bound"] == 0


def test_assignment_document_cannot_be_changed_after_initialization(local_metadata_workspace):
    root, plan, roster = local_metadata_workspace
    path = root / "work/owner-positive-001.json"
    item = json.loads(path.read_bytes())
    item["document_id"] = "aapl-2025"
    path.write_text(json.dumps(item), encoding="utf-8")
    assert owner.check(root, "work", plan, roster)["invalid_work_items"] == 1


def test_metadata_schema_snapshot_cannot_be_changed(local_metadata_workspace):
    root, plan, roster = local_metadata_workspace
    path = root / "work/workspace.json"
    item = json.loads(path.read_bytes())
    item["source_catalog_schema"] = {}
    path.write_text(json.dumps(item), encoding="utf-8")
    with pytest.raises(ValueError, match="冻结元数据"):
        owner.check(root, "work", plan, roster)


def test_working_directory_escape_is_rejected(local_metadata_workspace):
    root, plan, roster = local_metadata_workspace
    with pytest.raises(PermissionError, match="逃出"):
        owner.initialize(root, "../escape", plan, roster)
    assert not (root.parent / "escape").exists()


def test_reviewer_claim_without_current_content_is_rejected():
    with pytest.raises(ValueError, match="当前实际内容"):
        owner.checked_review(
            {"review": {"status": "reviewed", "reviewer_id": "owner", "content_sha256": "0" * 64}},
            None,
        )


def test_draft_version_cannot_escape_its_namespace(local_metadata_workspace):
    root, plan, roster = local_metadata_workspace
    with pytest.raises(ValueError, match="版本名"):
        owner.assemble(root, "work", "../elsewhere", plan, roster)
    assert not (root / "work/drafts").exists()


def test_pending_review_cannot_carry_signature_fields(local_metadata_workspace):
    root, plan, roster = local_metadata_workspace
    path = root / "work/owner-positive-001.json"
    item = json.loads(path.read_bytes())
    item["review"]["reviewer_id"] = "owner"
    path.write_text(json.dumps(item), encoding="utf-8")
    assert owner.check(root, "work", plan, roster)["invalid_work_items"] == 1


def test_real_runuser_missing_account_failure_is_never_counted_as_access_denial(monkeypatch):
    evidence = ROOT / "docs/implementation/2026-10-09-p3-owner-annotation-workspace-evidence"
    # Windows 不提供 pwd；此用例只回放实际失败 stderr，不模拟 Linux 权限结论。
    monkeypatch.setitem(sys.modules, "pwd", types.ModuleType("pwd"))
    helper = runpy.run_path(str(evidence / "permissions.py"))["read_denied"]
    error = next(
        line
        for line in (evidence / "account-name-mismatch/final-permissions.log")
        .read_bytes()
        .splitlines()
        if line.startswith(b"runuser:")
    )
    with pytest.raises(ValueError, match="execution failed"):
        helper(1, error)
    assert helper(42, b"") is True
    assert helper(0, b"") is False
