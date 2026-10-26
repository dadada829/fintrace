"""两案实际持久快照的金额、来源、期间及诊断算式边界。"""

# 固定执行包模块先进入路径；assert 仅用于测试。
# ruff: noqa: S101

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay import validate
from source import OUT, case_spec

from app.diligence.contracts import FactsSnapshot, SnapshotArtifact


def actual(ticker):
    return SnapshotArtifact.model_validate_json((OUT / ticker / "snapshot.json").read_bytes())


def changed(ticker, kind):
    data = actual(ticker).snapshot.model_dump(mode="json")
    if kind == "missing":
        data["facts"].pop()
    elif kind == "value":
        data["facts"][0]["value"] = "0"
        data["facts"][0]["source"]["cell_value"] = "0"
    elif kind == "cell":
        data["facts"][0]["source"]["row"] = 0
    elif kind == "source":
        data["analysis"]["documents"][0]["file_sha256"] = "0" * 64
        for fact in data["facts"]:
            fact["source"]["file_sha256"] = "0" * 64
    snapshot = FactsSnapshot.model_validate(data)
    return SnapshotArtifact(snapshot_sha256=snapshot.sha256, snapshot=snapshot)


@pytest.mark.parametrize("ticker", ["GOOG", "NVDA"])
def test_actual_four_facts_match_reviewed_cells_and_fraction(ticker):
    result = validate(actual(ticker), ticker)
    expected = case_spec(ticker)["diagnostic_calculation"]
    assert result["growth_difference_decimal"] == expected["difference_decimal"]
    assert result["independent_fraction"] == expected["independent_fraction"]
    assert result["qualified_primary_facts"] == 4
    assert len(set(result["source_fact_ids"].values())) == 4
    assert result["new_gold"] == result["model_send_attempts"] == 0
    assert result["threshold_selected"] is False


@pytest.mark.parametrize("ticker", ["GOOG", "NVDA"])
@pytest.mark.parametrize("kind", ["missing", "value", "cell", "source"])
def test_wrong_value_coordinate_or_source_cannot_replace_actual_snapshot(ticker, kind):
    with pytest.raises(ValueError):
        validate(changed(ticker, kind), ticker)


@pytest.mark.parametrize("ticker,other", [("GOOG", "NVDA"), ("NVDA", "GOOG")])
def test_other_issuer_cannot_reuse_case_source_qualification(ticker, other):
    with pytest.raises(ValueError, match="不符"):
        validate(actual(ticker), other)


def test_actual_batch_counts_and_reader_write_rejection():
    readback = json.loads((OUT / "readback.json").read_bytes())
    assert readback["counts"]["documents"] == readback["counts"]["ingest_jobs"] == 2
    assert readback["counts"]["facts"] == 8
    assert readback["counts"]["chunk_embeddings"] == 0
    assert readback["reader_has_insert"] is False
    assert readback["transaction_read_only"] == "on"
