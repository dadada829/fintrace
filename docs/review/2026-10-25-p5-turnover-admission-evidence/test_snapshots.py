"""三份真实快照的十九源格事实、五组算式及共享身份验收。"""

# ruff: noqa: S101
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay
import source

from app.diligence.contracts import SnapshotArtifact
from app.facts.models import Scope


@pytest.fixture(scope="module")
def actual():
    return {
        ticker: SnapshotArtifact.model_validate_json(
            (source.OUT / ticker / "snapshot.json").read_bytes()
        )
        for ticker in source.CIKS
    }


@pytest.mark.parametrize("ticker,expected", [("MSFT", 7), ("ORCL", 5), ("WMT", 7)])
def test_real_qualified_facts_by_entity(actual, ticker, expected):
    assert len(replay.validate(actual[ticker], ticker)) == expected


@pytest.mark.parametrize(
    "field",
    [
        "value",
        "scale",
        "currency",
        "scope",
        "authority",
        "period",
        "start",
        "row",
        "raw_hash",
        "file_hash",
        "chunk_id",
        "source_format",
        "cell_value",
    ],
)
def test_rehashed_fact_tampering_is_rejected(actual, field):
    artifact = actual["MSFT"]
    fact = artifact.snapshot.facts[0]
    if field in {"row", "raw_hash", "file_hash", "chunk_id", "cell_value"}:
        changes = {
            "row": {"row": fact.source.row + 1},
            "raw_hash": {"raw_sha256": "0" * 64},
            "file_hash": {"file_sha256": "0" * 64},
            "chunk_id": {"chunk_id": None},
            "cell_value": {"cell_value": fact.value + Decimal(1)},
        }[field]
        changed = fact.model_copy(update={"source": fact.source.model_copy(update=changes)})
    elif field in {"period", "start"}:
        changes = {"end": date(1900, 12, 31)} if field == "period" else {"start": date(1900, 1, 1)}
        changed = fact.model_copy(update={"period": fact.period.model_copy(update=changes)})
    else:
        changes = {
            "value": {"value": fact.value + Decimal(1)},
            "scale": {"scale": 1000},
            "currency": {"currency": "HKD"},
            "scope": {"scope": Scope.PARENT},
            "authority": {"source_authority": "note"},
            "source_format": {"source_format": "xbrl"},
        }[field]
        changed = fact.model_copy(update=changes)
    snapshot = artifact.snapshot.model_copy(
        update={"facts": (changed, *artifact.snapshot.facts[1:])}
    )
    changed_artifact = artifact.model_copy(
        update={"snapshot": snapshot, "snapshot_sha256": snapshot.sha256}
    )
    with pytest.raises(ValueError, match=r"事实原值|指标年度"):
        replay.validate(changed_artifact, "MSFT")


def test_duplicate_inputs_cannot_replace_missing_period(actual):
    artifact = actual["MSFT"]
    snapshot = artifact.snapshot.model_copy(update={"facts": (artifact.snapshot.facts[0],) * 7})
    changed = artifact.model_copy(update={"snapshot": snapshot, "snapshot_sha256": snapshot.sha256})
    with pytest.raises(ValueError, match="指标年度缺失或重复"):
        replay.validate(changed, "MSFT")


def test_all_five_actual_calculations_and_shared_ids(actual):
    result = replay.build()
    assert result["qualified_primary_facts"] == 19 and len(result["comparisons"]) == 5
    assert result["shared_fact_identities_verified"]
    assert not result["threshold_selected"] and result["new_gold"] == 0
    assert [Decimal(c["delta_days"]) > 0 for c in result["comparisons"]] == [
        True,
        False,
        True,
        False,
        True,
    ]


def test_actual_jobs_commits_and_original_review_identity():
    receipt = json.loads((source.OUT / "ingestion.json").read_bytes())
    reader = json.loads((source.OUT / "readback.json").read_bytes())
    assert receipt["actor"]["sid"] == source.plan()["engineering_sid"]
    assert (
        len(receipt["documents"])
        == reader["counts"]["documents"]
        == reader["counts"]["ingest_jobs"]
        == 10
    )
    assert reader["counts"]["facts"] == 19 and reader["counts"]["entities"] == 3
    assert reader["transaction_read_only"] == "on" and not reader["reader_has_insert"]
    assert reader["counts"]["chunk_embeddings"] == receipt["model_send_attempts"] == 0
    assert sum(r["commit"]["written"] for r in receipt["commits"]) == 19
    assert sum(r["commit"]["duplicates"] for r in receipt["commits"]) == 1
    response = json.loads((source.BASE / "review-response.json").read_bytes())
    assert response["response_exact"] == "值得提醒 已核对原文"
    notices = json.loads((source.BASE / "review-notices.json").read_bytes())
    assert [
        n["display_id"]
        for n in notices
        if n["rule_gold_projection"] == "deferred_direction_mismatch"
    ] == ["T2", "T4"]
