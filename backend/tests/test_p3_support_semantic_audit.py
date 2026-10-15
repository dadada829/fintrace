"""实际 Train 分歧保持原标签、失败和未知，禁止读 Dev 或改变原生分值。"""

import copy
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_support_position_probe import compare, paired_schedule
from scripts.p3_support_semantic_audit import classify, original_train_row

FIXTURE = Path(__file__).parent / "fixtures/p3/support-semantic-train-v1.zip"


def case(index):
    with zipfile.ZipFile(FIXTURE) as archive:
        return json.loads(archive.read(f"{index:03d}.json"))


@pytest.mark.parametrize("index", [148, 280])
def test_source_incomplete_nominal_positive_is_not_relabelled_as_approved_negative(index):
    record = case(index)
    before = copy.deepcopy(record)
    verdict = classify(record["plan"], record["row"], record["original"])
    assert record == before
    assert verdict["classification"] == "fp"
    assert verdict["disagreement_kind"] == "nominal_positive_full_source_incomplete"
    assert record["plan"]["support_label"] == 0
    assert not record["original"]["full_source_score"]["complete"]


@pytest.mark.parametrize(
    "index,lookup,decision", [(6, False, "unsupported"), (52, True, "unknown")]
)
def test_actual_reject_and_unknown_both_keep_positive_denominator(index, lookup, decision):
    record = case(index)
    verdict = classify(record["plan"], record["row"], record["original"])
    assert verdict["classification"] == "fn" and verdict["decision"] == decision
    assert verdict["source_lookup_question"] == lookup


def test_real_invalid_response_is_measurement_failure_not_a_negative_judgment():
    record = case(19)
    verdict = classify(record["plan"], record["row"], record["original"])
    assert verdict == {"classification": "measurement_failure", "decision": None}


def test_independently_approved_control_stays_separate_from_retrieval_miss():
    with zipfile.ZipFile(FIXTURE) as archive:
        i = json.loads(archive.read("index.json"))["approved_negative_control_index"]
    record = case(i)
    assert not record["original"]["nominal_positive"]
    verdict = classify(record["plan"], record["row"], record["original"])
    assert verdict["classification"] == "tn"


@pytest.mark.parametrize("split", ["dev", "holdout"])
def test_non_train_rows_rejected_before_classification(split):
    record = case(148)
    record["original"]["split"] = split
    with pytest.raises(ValueError, match="dev_or_holdout_forbidden"):
        classify(record["plan"], record["row"], record["original"])


@pytest.mark.parametrize("name", ["samples/540.json", "../samples/001.json", "samples/x.json"])
def test_non_train_baseline_path_rejected_before_file_read(tmp_path, name):
    with pytest.raises(ValueError, match="non_train_file"):
        original_train_row({"sample_file": name}, tmp_path)


def test_window_identity_mismatch_is_rejected():
    record = case(148)
    record["row"]["query_id"] = "different-window"
    with pytest.raises(ValueError, match="window_identity_mismatch"):
        classify(record["plan"], record["row"], record["original"])


def test_actual_pair_projection_keeps_all_original_fields_and_alternates_order():
    plans = [case(i)["plan"] for i in [6, 52]]
    before = copy.deepcopy(plans)
    schedule = paired_schedule(plans)
    assert plans == before
    assert [p["arm"] for p in schedule] == ["old", "new", "new", "old"]
    for old, new in [(schedule[0], schedule[1]), (schedule[3], schedule[2])]:
        assert old["query_id"] == new["query_id"]
        assert old["model_input"]["constraints"] == new["model_input"]["constraints"]
        assert "task_scope" not in old["model_input"]
        assert new["model_input"]["task_scope"]["kind"] == "text_support"
        assert all(
            "locators" in f for item in new["model_input"]["items"] for f in item["fragments"]
        )


@pytest.mark.parametrize("failure", [False, True])
def test_pair_comparison_preserves_failure_and_reports_no_threshold_fit(failure):
    record = case(6)
    schedule = paired_schedule([record["plan"]])
    old = record["row"]
    new = {**copy.deepcopy(old), "verification": "supported"}
    if failure:
        new.update(status="measurement_error", verification="failed")
    result = compare(schedule, [old, new])
    assert result["registered_pairs"] == 1 and result["thresholds_fitted"] == 0
    assert result["incomparable_failure"] == int(failure)
    assert result["improved"] == int(not failure)


def test_pair_comparison_rejects_missing_arm_and_changed_identity():
    record = case(6)
    schedule = paired_schedule([record["plan"]])
    with pytest.raises(ValueError, match="denominator_changed"):
        compare(schedule, [record["row"]])
    changed = {**record["row"], "query_id": "different"}
    with pytest.raises(ValueError, match="identity_changed"):
        compare(schedule, [record["row"], changed])
