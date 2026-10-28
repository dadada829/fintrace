"""拒绝原文歧义、重复标签与同人复核，排除工程夹具。"""

# ruff: noqa: S101
import importlib.util
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

BASE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("eligibility_audit", BASE / "audit.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_frozen_sources_and_result_replay():
    assert audit.build() == json.loads((BASE / "result.json").read_bytes())


def test_missing_and_ambiguous_source_rejected():
    for text in ("other", "exact exact"):
        with pytest.raises(ValueError, match="唯一命中"):
            audit.witness(text, "exact")


def test_duplicate_gold_rejected():
    rows = json.loads(audit.GOLD.read_bytes())
    with pytest.raises(ValueError, match="重复Gold"):
        audit.labels(json.dumps(rows + rows[:1]).encode())


def test_self_review_rejected():
    rows = json.loads(audit.GOLD.read_bytes())
    rows[0]["review_actor"] = rows[0]["annotation_actor"]
    with pytest.raises(ValidationError, match="独立复核"):
        audit.labels(json.dumps(rows).encode())


def test_fixture_cannot_fill_real_label_gap():
    rows = json.loads(audit.GOLD.read_bytes())
    rows[0]["kind"] = "engineering_fixture"
    result = audit.labels(json.dumps(rows).encode())
    assert result["real_gold"] == 73
    assert result["engineering_fixture_excluded"] == 1
    assert result["positive"] == 35
