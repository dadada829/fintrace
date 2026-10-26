"""Chevron 真实冻结输入的资格、数字及单规则执行边界。"""

# 本目录固定模块须先加入路径；测试不访问数据库。
# ruff: noqa: E402, S101

import copy
import sys
from pathlib import Path

import pytest

sys.path[:0] = [
    str(Path(__file__).resolve().parent),
    str(Path(__file__).resolve().parents[3] / "backend"),
]
from common import BASE, load
from run import checked_result, number_annotations

from app.diligence.inputs import DiligenceInputs
from app.rules.engine import evaluate_rules


def bundle():
    return DiligenceInputs.model_validate(load(BASE / "prepared-inputs.json"))


def test_real_full_year_r12_has_no_borrowed_numeric_facts_or_amounts():
    value = bundle()
    assert [p.model_dump(mode="json") for p in value.target.snapshot.analysis.periods] == [
        {"kind": "duration", "start": "2025-01-01", "end": "2025-12-31"}
    ]
    assert value.target.snapshot.facts == value.target.snapshot.gaps == ()
    assert value.narrative_amounts == ()
    assert value.target.snapshot.analysis.entity_id == value.disclosures[0].entity_id
    assert len(value.target.snapshot.analysis.documents) == 1


def test_original_judgment_and_six_number_annotations_have_exact_whitelist():
    value = bundle()
    assert value.text_numbers == number_annotations(value.disclosures[0])
    assert [n.kind for n in value.text_numbers].count("reference") == 4
    assert [n.kind for n in value.text_numbers].count("date") == 2
    assert set(value.policy.qualification_hashes) == {
        value.disclosures[0].receipt.sha256,
        *(n.sha256 for n in value.text_numbers),
    }
    assert value.policy.policy_change_scope == "current_and_announced_future"
    assert value.policy.information_cutoff.isoformat() == "2026-10-18"


def test_native_single_r12_observation_keeps_original_receipt():
    value = bundle()
    result = checked_result(value)
    assert result.code == "R12" and result.outcome == "triggered"
    assert result.inputs == result.measures == ()
    assert result.qualification_hashes == (value.disclosures[0].receipt.sha256,)
    assert result.model_dump(mode="json") == load(BASE / "preflight-result.json")


def test_without_human_receipt_qualification_result_is_unassessed():
    data = bundle().model_dump(mode="json")
    data["policy"]["qualification_hashes"].remove(bundle().disclosures[0].receipt.sha256)
    (result,) = evaluate_rules(DiligenceInputs.model_validate(data), codes=("R12",))
    assert result.outcome == "unassessed" and result.reason == "unqualified_evidence"


@pytest.mark.parametrize("position", range(6))
def test_each_missing_numeric_qualification_blocks_assessment(position):
    value = bundle()
    data = value.model_dump(mode="json")
    data["policy"]["qualification_hashes"].remove(value.text_numbers[position].sha256)
    (result,) = evaluate_rules(DiligenceInputs.model_validate(data), codes=("R12",))
    assert result.outcome == "unassessed" and result.reason == "unclassified_quote_number"


def test_removed_or_duplicated_numeric_span_cannot_hide_occurrence():
    for numbers in (
        bundle().model_dump(mode="json")["text_numbers"][:-1],
        [
            *bundle().model_dump(mode="json")["text_numbers"],
            bundle().model_dump(mode="json")["text_numbers"][0],
        ],
    ):
        data = bundle().model_dump(mode="json")
        data["text_numbers"] = copy.deepcopy(numbers)
        (result,) = evaluate_rules(DiligenceInputs.model_validate(data), codes=("R12",))
        assert result.outcome == "unassessed" and result.reason == "unclassified_quote_number"


def test_future_information_cutoff_and_unsupported_policy_cannot_be_admitted():
    for changes in ({"information_cutoff": "2026-02-23"}, {"policy_change_scope": None}):
        data = bundle().model_dump(mode="json")
        data["policy"].update(changes)
        with pytest.raises(ValueError, match="变更时点"):
            DiligenceInputs.model_validate(data)


def test_comparison_thresholds_and_peers_remain_unconfigured():
    value = bundle()
    assert value.peers == ()
    for name in (
        "divergence_threshold",
        "receivable_days_increase",
        "inventory_days_increase",
        "goodwill_equity_threshold",
        "peer_minimum",
        "peer_iqr_multiplier",
    ):
        assert getattr(value.policy, name) is None
