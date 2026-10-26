"""真实元数据唯一解析及保护主体曝光资格检查。"""
# ruff: noqa: S101

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from resolve import BASE, METADATA, PARENT, build, load, unique_entity


def test_actual_resolution_replays_and_preserves_old_exclusions():
    result, exclusions = build()
    assert result == load(BASE / "resolution.json")
    assert exclusions == load(BASE / "exposure-exclusions.json")
    assert set(load(PARENT)["exposed_entity_keys"]) <= set(exclusions["exposed_entity_keys"])
    assert len(result["resolved"]) == 10 and len(result["unresolved"]) == 5
    assert not result["new_downloads"] and not result["new_full_bodies_opened"]


def test_salesforce_overlap_cannot_keep_unseen_eligibility():
    result, exclusions = build()
    assert result["protected_overlap"] == ["1108524"]
    salesforce = next(r for r in result["resolved"] if r["ticker"] == "CRM")
    assert salesforce["protected_roster_entity"]
    assert salesforce["exclude_entity_from_unseen"] and not salesforce["unseen_eligible"]
    assert not salesforce["full_body_opened"]
    assert exclusions["protected_incidental_overlap"] == ["1108524"]
    assert not result["sealed_roster_modified"]


def test_unknown_and_old_unresolved_entities_remain_excluded():
    result, exclusions = build()
    assert "CytoDyn" in exclusions["unresolved_entity_dependencies"]
    assert "Trilogy Metals" in exclusions["unresolved_entity_dependencies"]
    assert set(result["unresolved"]) <= set(exclusions["unresolved_entity_dependencies"])


def test_unknown_ticker_is_not_guessed():
    with pytest.raises(ValueError, match="不猜测"):
        unique_entity(load(METADATA), "__unknown__")


def test_duplicate_ticker_is_rejected():
    metadata = {
        "a": {"ticker": "CRM", "cik_str": 1108524, "title": "Salesforce"},
        "b": {"ticker": "CRM", "cik_str": 1, "title": "Other"},
    }
    with pytest.raises(ValueError, match="不猜测"):
        unique_entity(metadata, "CRM")
