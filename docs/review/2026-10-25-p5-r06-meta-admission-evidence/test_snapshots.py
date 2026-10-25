"""真实 Meta 快照的来源、双年度期间和收入/CFO 增速验收。"""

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
from app.facts.models import PeriodType, Scope


@pytest.fixture(scope="module")
def actual():
    return SnapshotArtifact.model_validate_json((source.OUT / "META/snapshot.json").read_bytes())


def test_real_snapshot_independent_growth(actual):
    result = replay.validate(actual)
    assert result["qualified_primary_facts"] == 4
    assert Decimal(result["growth_difference_decimal"]) < 0
    assert abs(Decimal(result["sequential_rounding_delta"])) <= Decimal("1e-26")
    assert not result["threshold_selected"]


@pytest.mark.parametrize(
    "field",
    [
        "value",
        "scale",
        "currency",
        "scope",
        "authority",
        "period",
        "period_start",
        "period_kind",
        "row",
        "raw_hash",
        "file_hash",
        "chunk_id",
        "source_format",
        "cell_value",
    ],
)
def test_rehashed_source_or_scope_tampering_cannot_be_admitted(actual, field):
    fact = actual.snapshot.facts[0]
    if field in {"row", "raw_hash", "file_hash", "chunk_id", "cell_value"}:
        changes = {
            "row": {"row": fact.source.row + 1},
            "raw_hash": {"raw_sha256": "0" * 64},
            "file_hash": {"file_sha256": "0" * 64},
            "chunk_id": {"chunk_id": None},
            "cell_value": {"cell_value": fact.value + Decimal(1)},
        }[field]
        changed = fact.model_copy(update={"source": fact.source.model_copy(update=changes)})
    elif field in {"period", "period_start", "period_kind"}:
        period_changes = {
            "period": {"end": date(2022, 12, 31)},
            "period_start": {"start": date(2022, 1, 1)},
            "period_kind": {"kind": PeriodType.POINT_IN_TIME},
        }[field]
        changed = fact.model_copy(update={"period": fact.period.model_copy(update=period_changes)})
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
    snapshot = actual.snapshot.model_copy(update={"facts": (changed, *actual.snapshot.facts[1:])})
    altered = actual.model_copy(update={"snapshot": snapshot, "snapshot_sha256": snapshot.sha256})
    with pytest.raises(ValueError, match="原值、时点、口径或 HTML 源格"):
        replay.validate(altered)


def test_actual_snapshot_duplicate_input_is_rejected(actual):
    snapshot = actual.snapshot.model_copy(update={"facts": (actual.snapshot.facts[0],) * 4})
    altered = actual.model_copy(update={"snapshot": snapshot, "snapshot_sha256": snapshot.sha256})
    with pytest.raises(ValueError, match="指标年度缺失或重复"):
        replay.validate(altered)


def test_actual_engineering_and_reader_counts():
    receipt = json.loads((source.OUT / "ingestion.json").read_bytes())
    reader = json.loads((source.OUT / "readback.json").read_bytes())
    plan = source.plan()
    assert receipt["actor"]["sid"] == plan["engineering_sid"]
    assert receipt["database_role"] == plan["writer_role"]
    assert receipt["database"] == reader["database"] == plan["database"]
    assert reader["role"] == plan["reader_role"]
    assert reader["transaction_read_only"] == "on"
    assert not reader["reader_has_insert"]
    assert reader["counts"]["facts"] == 4
    assert reader["counts"]["ingest_jobs"] == reader["counts"]["documents"] == 1
    assert reader["counts"]["chunk_embeddings"] == 0
    assert receipt["cases"][0]["commit"]["written"] == 4
    assert receipt["cases"][0]["commit"]["duplicates"] == 0
