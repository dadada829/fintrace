"""真实三案快照的独立算式及重算摘要后仍须拒绝的来源篡改。"""

# ruff: noqa: S101

from __future__ import annotations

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


@pytest.fixture(scope="module", params=["S", "OKTA", "CRWD"])
def actual(request):
    ticker = request.param
    artifact = SnapshotArtifact.model_validate_json(
        (source.OUT / ticker / "snapshot.json").read_bytes()
    )
    return ticker, artifact


def test_actual_snapshot_has_three_inputs_and_independent_equation(actual):
    ticker, artifact = actual
    result = replay.validate(artifact, ticker)
    assert result["qualified_primary_facts"] == 3
    assert Decimal(result["gaap_residual_usd"]) == 0
    assert result["peers_admitted"] == result["new_gold"] == 0


@pytest.mark.parametrize(
    "field", ["value", "scale", "currency", "authority", "page", "cell", "period", "hash", "bbox"]
)
def test_rehashed_real_snapshot_tampering_is_rejected(actual, field):
    ticker, artifact = actual
    fact = artifact.snapshot.facts[0]
    if field in {"page", "cell", "hash", "bbox"}:
        changes = {
            "page": {"page": fact.source.page + 1},
            "cell": {"row": fact.source.row + 1},
            "hash": {"file_sha256": "0" * 64},
            "bbox": {"bbox": None},
        }[field]
        changed = fact.model_copy(update={"source": fact.source.model_copy(update=changes)})
    elif field == "period":
        changed = fact.model_copy(
            update={"period": fact.period.model_copy(update={"start": date(2026, 1, 1)})}
        )
    else:
        updates = {
            "value": {"value": fact.value + Decimal(1)},
            "scale": {"scale": fact.scale * 1000},
            "currency": {"currency": "HKD"},
            "authority": {"source_authority": "mda"},
        }[field]
        changed = fact.model_copy(update=updates)
    snapshot = artifact.snapshot.model_copy(
        update={"facts": (changed, *artifact.snapshot.facts[1:])}
    )
    altered = artifact.model_copy(update={"snapshot": snapshot, "snapshot_sha256": snapshot.sha256})
    with pytest.raises(ValueError, match="原值、口径或主表源格"):
        replay.validate(altered, ticker)


def test_duplicate_metric_cannot_replace_an_actual_input(actual):
    ticker, artifact = actual
    facts = artifact.snapshot.facts
    snapshot = artifact.snapshot.model_copy(update={"facts": (facts[0], facts[0], facts[2])})
    altered = artifact.model_copy(update={"snapshot": snapshot, "snapshot_sha256": snapshot.sha256})
    with pytest.raises(ValueError, match="指标身份缺失或重复"):
        replay.validate(altered, ticker)


def test_actual_ingestion_and_reader_receipts_bind_the_same_batch():
    ingestion = json.loads((source.OUT / "ingestion.json").read_bytes())
    reader = json.loads((source.OUT / "readback.json").read_bytes())
    plan = source.plan()
    assert ingestion["actor"]["sid"] == plan["engineering_sid"]
    assert ingestion["database"] == reader["database"] == plan["database"]
    assert ingestion["database_role"] == plan["writer_role"]
    assert reader["role"] == plan["reader_role"]
    assert reader["transaction_read_only"] == "on"
    assert reader["counts"]["facts"] == 9
    assert reader["counts"]["ingest_jobs"] == reader["counts"]["documents"] == 3
    assert reader["counts"]["chunk_embeddings"] == 0
    assert not reader["reader_has_insert"]
    for record in ingestion["cases"]:
        assert record["commit"]["written"] == 3
        assert record["commit"]["duplicates"] == (1 if record["ticker"] == "S" else 0)
