"""真实11案全分母、原件身份、适用期间及资格撤销的拒绝路径。"""

# ruff: noqa: S101
import importlib.util
import json
import socket
from pathlib import Path
from unittest.mock import patch

import pytest

BASE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("r11_matrix", BASE / "evaluate.py")
matrix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(matrix)


@pytest.fixture(scope="module")
def gold():
    return [
        matrix.RuleGold.model_validate(row)
        for row in json.loads(matrix.GOLD.read_bytes())
        if row["rule_code"] == "R11"
    ]


def test_all_cases_replay_without_network():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("禁止联网")):
        result = matrix.build()
    assert result == json.loads((BASE / "result.json").read_bytes())
    assert len(result["cases"]) == 11
    assert len(result["native_results"]) == 10
    assert result["score"]["fn"] == result["score"]["unassessed"] == 1
    assert result["score"]["ready"] is False


def test_excluding_image_gap_is_rejected(gold):
    rows = json.loads((BASE / "result.json").read_bytes())["cases"]
    with pytest.raises(ValueError, match="全分母"):
        matrix.score(gold, [row for row in rows if row["prediction_produced"]])


def test_duplicate_case_is_rejected(gold):
    rows = json.loads((BASE / "result.json").read_bytes())["cases"]
    with pytest.raises(ValueError, match="全分母"):
        matrix.score(gold, rows + rows[:1])


def test_wrong_original_hash_is_rejected(gold):
    item = gold[0]
    bundle = matrix.DiligenceInputs.model_validate_json(matrix.input_path(item).read_bytes())
    data = item.model_dump(mode="json") | {"source_sha256": "0" * 64}
    with pytest.raises(ValueError, match="原件SHA"):
        matrix.select_result(matrix.RuleGold.model_validate(data), bundle)


def test_wrong_period_is_rejected(gold):
    item = gold[0]
    bundle = matrix.DiligenceInputs.model_validate_json(matrix.input_path(item).read_bytes())
    data = item.model_dump(mode="json")
    data["case_id"] = item.case_id.rsplit(":", 1)[0] + ":2000-01-01"
    with pytest.raises(ValueError, match="期间"):
        matrix.select_result(matrix.RuleGold.model_validate(data), bundle)


def test_withdrawn_receipt_not_counted_as_supported_prediction(gold):
    item = gold[0]
    data = json.loads(matrix.input_path(item).read_bytes())
    data["policy"]["qualification_hashes"] = []
    with pytest.raises(ValueError, match="合格审计意见"):
        matrix.select_result(item, matrix.DiligenceInputs.model_validate(data))


def test_unknown_source_cannot_inherit_gold_as_prediction(gold):
    item = gold[-1]
    data = item.model_dump(mode="json")
    data["case_id"] = data["case_id"].replace("ltry-2022", "unknown-source")
    with pytest.raises(ValueError, match="没有登记"):
        matrix.input_path(matrix.RuleGold.model_validate(data))
