"""真实八源格复核与固定原件／保护主体边界。"""

# 固定目录先进入模块搜索路径；assert 仅用于测试。
# ruff: noqa: S101

import copy
import socket
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare import (
    BASE,
    DATASET,
    PRIOR,
    arithmetic,
    build,
    encoded,
    load,
    source_guard,
    validate_candidates,
)


def case():
    return load(BASE / "source-spec.json")["cases"][0]


def test_actual_two_originals_replay_without_network_or_changed_fields():
    with patch.object(socket.socket, "connect", side_effect=ValueError("禁止网络")):
        assert encoded(build()) == (BASE / "source-spec.json").read_bytes()


@pytest.mark.parametrize(
    "field,value",
    [
        ("value", "1"),
        ("source_cell", [0, 0]),
        ("period_end", "2025-12-30"),
        ("source_table_ordinal", 0),
    ],
)
def test_mutated_candidate_cannot_match_reviewed_source(field, value):
    expected = case()["expected"]
    actual = copy.deepcopy(expected)
    actual[0][field] = value
    with pytest.raises(ValueError, match="全字段一致"):
        validate_candidates(expected, actual)


@pytest.mark.parametrize(
    "field,value",
    [
        ("currency", "CNY"),
        ("scale", 1),
        ("scope", "parent_only"),
        ("period_type", "point_in_time"),
        ("period_precision", "inferred"),
    ],
)
def test_matching_but_invalid_scope_or_units_are_rejected(field, value):
    invalid = copy.deepcopy(case()["expected"])
    invalid[0][field] = value
    with pytest.raises(ValueError, match="币种、期间、主体或量级"):
        validate_candidates(invalid, invalid)


def test_protected_entity_is_rejected_before_opening_body():
    source = load(PRIOR / "candidates.json")[0]
    with (
        patch.object(Path, "read_bytes", side_effect=AssertionError("不应读正文")),
        pytest.raises(ValueError, match="保护主体"),
    ):
        source_guard(source, {source["source"]["cik"]}, {"documents": []})


def test_missing_exposure_cannot_open_body():
    source = load(PRIOR / "candidates.json")[0]
    with (
        patch.object(Path, "read_bytes", side_effect=AssertionError("不应读正文")),
        pytest.raises(ValueError, match="已曝光"),
    ):
        source_guard(source, set(), {"documents": []})


def test_exact_source_periods_and_opposite_directions_preserve_original_scope():
    values = load(BASE / "source-spec.json")["cases"]
    assert [c["period_days"] for c in values] == [[366, 365], [364, 364]]
    assert [c["diagnostic_calculation"]["difference_decimal"] for c in values] == [
        "-0.1636587626847437741999322171",
        "0.0519954181296923168269746736",
    ]
    assert values[0]["rule_gold_projection"] == "deferred_direction_mismatch"
    assert all(
        not c["comparison_policy_adopted_for_this_case"] and not c["threshold_selected"]
        for c in values
    )
    assert all(c["new_gold"] == 0 and not c["new_judgment"] for c in values)
    assert load(BASE / "source-spec.json")["dataset_sha256"]
    assert DATASET.exists()


@pytest.mark.parametrize("duplicate", [False, True])
def test_arithmetic_does_not_accept_missing_or_duplicate_annual_input(duplicate):
    value = case()
    with pytest.raises(ValueError, match="指标缺失或重复"):
        candidates = (
            value["expected"][:-1] if not duplicate else [*value["expected"], value["expected"][0]]
        )
        arithmetic(candidates, value["periods"])
