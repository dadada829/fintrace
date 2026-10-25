"""用 Meta 已曝光完整原件验证双年度四项候选及工程/网络/ORM 写入边界。"""

# ruff: noqa: S101

import asyncio
import socket
import sys
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run
import source

from app.db.models.facts import Fact
from app.facts.extractor import extract_facts
from app.ingest.parser import parse_document


@pytest.fixture(scope="module")
def actual():
    raw = source.original("META")
    with patch.object(socket.socket, "connect", side_effect=AssertionError("预检不允许网络")):
        parsed = parse_document(raw, filename="meta-fy2025.htm")
        selected = source.selected(parsed, raw, "META")
    return raw, parsed, selected


def test_real_primary_inputs_are_complete_and_two_primary_statements(actual):
    _raw, _parsed, selected = actual
    assert len(selected) == 4
    assert all(f.is_complete() for f in selected)
    assert {f.metric_code for f in selected} == {"total_revenue", "cfo_operating"}
    assert {f.source_table_ordinal for f in selected} == {26, 29}
    assert all(f.source_authority == "statement" and f.scope == "consolidated" for f in selected)


def test_same_metric_in_two_years_retains_four_independent_keys(actual):
    _, _, selected = actual
    keys = {(f.metric_code, str(f.period_end)) for f in selected}
    assert len(keys) == 4
    assert set(source.primary_expected("META")) == keys
    assert {f.period_start for f in selected} == {date(2024, 1, 1), date(2025, 1, 1)}


@pytest.mark.parametrize(
    "field",
    [
        "value",
        "scale",
        "currency",
        "source_cell",
        "source_authority",
        "scope",
        "period_start",
        "period_end",
        "source_concept",
    ],
)
def test_changed_native_candidate_is_rejected(actual, monkeypatch, field):
    raw, parsed, selected = actual
    first = selected[0]
    updates = {
        "value": first.value + Decimal(1),
        "scale": 1000,
        "currency": "HKD",
        "source_cell": (0, 0),
        "source_authority": "unknown",
        "scope": "parent",
        "period_start": date(2022, 1, 1),
        "period_end": date(2022, 12, 31),
        "source_concept": "Assets",
    }
    facts, gaps = extract_facts(parsed.tables, parsed.blocks)
    changed = [replace(f, **{field: updates[field]}) if f == first else f for f in facts]
    monkeypatch.setattr("app.facts.extractor.extract_facts", lambda *_: (changed, gaps))
    with pytest.raises(ValueError, match="原生候选"):
        source.selected(parsed, raw, "META")


def test_original_bytes_cannot_be_changed(actual):
    raw, parsed, _ = actual
    with pytest.raises(ValueError, match="登记原件"):
        source.selected(parsed, raw + b" ", "META")


@pytest.mark.parametrize("change", ["none", "value", "period_type"])
def test_real_orm_value_and_duration_period_columns(change):
    facts = [
        Fact(
            metric_code=code[0],
            value_num=Decimal(c["value"]),
            source_table_ordinal=c["source_table_ordinal"],
            source_row=c["source_cell"][0],
            source_col=c["source_cell"][1],
            source_authority="statement",
            currency="USD",
            scale=1_000_000,
            scope="consolidated",
            period_start=date.fromisoformat(c["period_start"]),
            period_end=date.fromisoformat(c["period_end"]),
            period_type="duration",
            period_precision="exact",
        )
        for code, c in source.primary_expected("META").items()
    ]
    if change == "value":
        facts[0].value_num += Decimal(1)
    elif change == "period_type":
        facts[0].period_type = "point_in_time"
    if change == "none":
        run.verify_written("META", facts)
    else:
        with pytest.raises(ValueError, match="实际落库"):
            run.verify_written("META", facts)


def test_owner_token_cannot_be_used_for_engineering_write(monkeypatch):
    monkeypatch.setattr(source, "actor", lambda: {"sid": "owner", "name": "owner"})
    with pytest.raises(ValueError, match="真实 Windows 工程账户"):
        source.engineering_actor()


def test_old_batch_database_is_rejected(tmp_path, monkeypatch):
    value = source.plan() | {"database": "fintrace_p5_r10_peers_76f4cd215851427e"}
    (tmp_path / "environment-plan.json").write_bytes(source.encoded(value))
    monkeypatch.setattr(source, "BASE", tmp_path)
    with pytest.raises(ValueError, match="新建专用库"):
        source.plan()


@pytest.mark.parametrize("method", ["connect", "connect_ex"])
def test_model_or_other_network_cannot_be_used(method):
    with (
        source.database_network_only(),
        socket.socket() as sock,
        pytest.raises(ValueError, match="仅允许"),
    ):
        getattr(sock, method)(("example.com", 443))


def test_event_loop_initializes_before_network_guard(monkeypatch):
    observed = []

    async def ingest():
        observed.append("ingest")
        with socket.socket() as sock, pytest.raises(ValueError, match="仅允许"):
            sock.connect(("example.com", 443))

    async def export(check):
        observed.append(("export", check))

    monkeypatch.setattr(run, "ingest", ingest)
    monkeypatch.setattr(run, "export", export)
    asyncio.run(run.execute(True, False))
    assert observed == ["ingest", ("export", False)]
