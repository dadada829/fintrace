"""以真实失效归档验证融合重放、漏题归因及证据拒绝行为。"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p3_hybrid_miss_diagnosis as diagnosis  # noqa: E402
from scripts.p3_hybrid_followup import read_json  # noqa: E402

EVIDENCE = diagnosis.ROOT / "docs/evaluation/p3/hybrid-lexical-followup-v1"
MISS = "public160-narrative-jpm-2025-1"


def row():
    return read_json(EVIDENCE / f"rerank-failed/rerank_failed/candidate/{MISS}.json")


def test_real_four_channel_replay_exposes_one_shared_source_miss_family():
    result = diagnosis.diagnose(EVIDENCE)
    assert result["distinct_miss_retrieval_source_families"] == 1
    for arm, rank in (("baseline", 33), ("candidate", 36)):
        value = result["arms"][arm]
        assert value["executed_cases"] == 60
        assert value["replayed_ranking_cases"] == 42
        assert len(value["misses"]) == 2
        assert value["ranked_reason_codes"] == {"score_uncalibrated": 42}
        for miss in value["misses"]:
            assert miss["miss"]["L1_narrative_rank"] == 6
            assert miss["miss"]["L2_rank"] == rank
            assert miss["miss"]["target_in_captured_normal_rerank_input"] is True
            assert miss["miss"]["target_in_fallback_hydration_input"] is False


def test_changed_frozen_fusion_order_cannot_be_presented_as_production_replay():
    value = row()
    value["frozen_channels"]["rrf"].reverse()
    with pytest.raises(ValueError):
        diagnosis.replay_row(value)


def test_changed_rerank_body_or_removed_channel_is_rejected():
    value = row()
    changed = copy.deepcopy(value)
    changed["normal_rerank_inputs"][0]["body"]["documents"][0] += " tampered"
    with pytest.raises(ValueError):
        diagnosis.replay_row(changed)
    value["frozen_channels"]["channels"].pop()
    with pytest.raises(ValueError):
        diagnosis.replay_row(value)


def test_failed_after_guard_cannot_publish_a_diagnosis(monkeypatch):
    original = diagnosis.read_json

    def invalid(path):
        result = original(path)
        if path == EVIDENCE / "rerank-failed/report.json":
            result["guard"]["before_after_equal"] = False
        return result

    monkeypatch.setattr(diagnosis, "read_json", invalid)
    with pytest.raises(ValueError):
        diagnosis.diagnose(EVIDENCE)
