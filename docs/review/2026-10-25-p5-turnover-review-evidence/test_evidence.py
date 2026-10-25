"""真实五案的源格、完整原文、实际答复及单侧标签边界回归。"""

# ruff: noqa: S101

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare import BASE, GOLD, encoded, sha
from record_review import project
from verify import inputs, validate


@pytest.fixture(scope="module")
def actual():
    return inputs()


def test_actual_sources_and_all_inline_amounts(actual):
    result = validate(*actual)
    assert (
        result["comparisons"],
        result["originals"],
        result["independent_inline_amounts"],
        result["context_blocks"],
    ) == (5, 10, 50, 16)


@pytest.mark.parametrize(
    "field",
    [
        "case_id",
        "rule_code",
        "period",
        "prior_period",
        "source_cells",
        "proposed_label",
        "review_actor",
        "runtime_admitted",
        "dependency_group",
        "original_case_sha256",
    ],
)
def test_unearned_qualification_or_source_changes_are_rejected(actual, field):
    cases = copy.deepcopy(actual[0])
    changes = {
        "case_id": "other",
        "rule_code": "R08",
        "period": {},
        "prior_period": {},
        "source_cells": {},
        "proposed_label": False,
        "review_actor": "user",
        "runtime_admitted": True,
        "dependency_group": "independent",
        "original_case_sha256": "0" * 64,
    }
    cases[0][field] = changes[field]
    with pytest.raises(ValueError, match="候选、原格或未取得资格"):
        validate(cases, *actual[1:])


def test_changed_calculation_is_rejected(actual):
    cases = copy.deepcopy(actual[0])
    cases[0]["calculation"]["delta_days"] = "0"
    with pytest.raises(ValueError, match="算式"):
        validate(cases, *actual[1:])


@pytest.mark.parametrize("change", ["year", "text", "anchor"])
def test_rehashed_context_does_not_replace_original(actual, change):
    contexts = copy.deepcopy(actual[1])
    if change == "year":
        contexts[0]["source"]["source_id"] = "msft-2024"
    elif change == "text":
        contexts[0]["blocks"][0]["text"] = "shortened"
        contexts[0]["blocks"][0]["sha256"] = sha(b"shortened")
    else:
        contexts[0]["blocks"][0]["source_anchor"] = "other"
    with pytest.raises(ValueError, match=r"语境年度|完整原文块"):
        validate(actual[0], contexts, *actual[2:])


def test_missing_independent_inline_fact_is_rejected(actual):
    indexes = {key: set() for key in actual[3]}
    with pytest.raises(ValueError, match="独立 iXBRL"):
        validate(*actual[:3], indexes, actual[4])


def test_actual_common_response_preserves_five_notices_and_three_gold(actual):
    response = json.loads((BASE / "review-response.json").read_bytes())
    notices, gold = project(actual[0], response, actual[2])
    assert len(notices) == 5 and len(gold) == 3
    assert [
        n["display_id"] for n in notices if n["rule_gold_projection"] == "source_level_positive"
    ] == ["T1", "T3", "T5"]
    assert all(n["user_reason_verbatim"] is None and not n["runtime_admitted"] for n in notices)
    assert all(g["triggered"] and g["review_actor"] == "user" for g in gold)


@pytest.mark.parametrize(
    "field,value",
    [
        ("response_exact", "不值得提醒"),
        ("user_source_checked", False),
        ("case_ids_in_question", []),
    ],
)
def test_different_response_or_scope_cannot_use_actual_receipt(actual, field, value):
    response = json.loads((BASE / "review-response.json").read_bytes())
    response[field] = value
    with pytest.raises(ValueError, match="实际共同答复"):
        project(actual[0], response, actual[2])


def test_old_gold_prefix_is_unchanged_and_no_duplicate_case():
    old = json.loads(GOLD.read_bytes())
    combined = json.loads((BASE / "combined-development-gold.json").read_bytes())
    assert len(old) == 71 and combined[:71] == old
    assert len(combined) == len({g["case_id"] for g in combined}) == 74
    assert sum(g["triggered"] for g in combined) == 36


def test_decreasing_worthy_cases_are_neither_positive_nor_negative_gold(actual):
    notices = json.loads((BASE / "notice-records.json").read_bytes())
    deferred = [n for n in notices if n["rule_gold_projection"] == "deferred_direction_mismatch"]
    assert [n["display_id"] for n in deferred] == ["T2", "T4"]
    gold = json.loads((BASE / "development-gold.json").read_bytes())
    assert not {n["case_id"] for n in deferred} & {g["case_id"] for g in gold}
    assert sha(encoded(actual[0][1])) == deferred[0]["candidate_sha256"]
