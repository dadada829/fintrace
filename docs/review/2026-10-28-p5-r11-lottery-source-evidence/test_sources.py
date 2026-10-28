"""补充原件、版本边界、父账本与保护主体的离线拒绝路径。"""

# ruff: noqa: S101
import copy
import importlib.util
import json
import socket
from pathlib import Path
from unittest.mock import patch

import pytest

BASE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("lottery_sources", BASE / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


def test_complete_originals_and_ledgers_replay_without_network():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("禁止联网")):
        result = build.build()
    for name, value in result.items():
        assert value == json.loads((BASE / name).read_bytes())


def test_tampered_source_receipt_rejected(monkeypatch):
    original = build.load

    def changed(path):
        value = original(path)
        if path.name == "consent-20231010-receipt.json":
            value["response_sha256"] = "0" * 64
        return value

    monkeypatch.setattr(build, "load", changed)
    with pytest.raises(ValueError, match="响应字节变化"):
        build.source(original(BASE / "plan.json")[0])


def test_original_witness_cannot_change_year_or_opinion():
    result = build.load(BASE / "source-review.json")
    witness = result["witnesses"][1]
    row = build.source(build.load(BASE / "plan.json")[1])
    bad = witness["exact"].replace("2023 and 2022", "2022 and 2021")
    with pytest.raises(ValueError, match="唯一原文"):
        build.exact(row["text"], bad)
    assert result["same_audit_report"] is False
    assert result["old_case_runtime_blocker_closed"] is False
    assert result["later_report_human_review"] is None


def test_parent_documents_and_dependency_splits_preserved():
    parent = build.load(build.PARENT / "dataset-with-control-review.json")
    successor = build.load(BASE / "dataset-with-lottery-sources.json")
    assert successor["documents"][: len(parent["documents"])] == parent["documents"]
    assert all(row["split"] == "dev" for row in successor["documents"][-2:])
    changed = copy.deepcopy(successor)
    changed["documents"][-1]["split"] = "holdout"
    changed["documents"][-1]["content_exposed"] = False
    with pytest.raises(ValueError, match="泄漏"):
        build.DatasetManifest.model_validate(changed)


def test_protected_issuer_refused_before_metadata_scan(monkeypatch):
    monkeypatch.setattr(build, "protected_entities", lambda: {"1673481"})
    with pytest.raises(ValueError, match="保护主体"):
        build.exposure([], [])
