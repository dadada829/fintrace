"""固定十原件的真实候选、共享身份、ORM 与工程执行边界。"""

# ruff: noqa: S101
import asyncio
import socket
import sys
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run
import source

from app.db.models.facts import Fact
from app.facts.extractor import extract_facts
from app.facts.models import PeriodType, Scope
from app.ingest.parser import parse_document


@pytest.fixture(scope="module")
def actual():
    result = {}
    for document in source.spec()["documents"]:
        source_id = document["source"]["source_id"]
        raw = source.original(source_id)
        parsed = parse_document(raw, filename=source_id + ".htm")
        selected = source.selected(parsed, raw, source_id)
        all_facts, gaps = extract_facts(parsed.tables, parsed.blocks)
        result[source_id] = (raw, parsed, selected, all_facts, gaps)
    return result


def test_actual_ten_documents_produce_twenty_complete_candidates(actual):
    assert len(actual) == 10
    assert sum(len(row[2]) for row in actual.values()) == 20
    assert all(
        f.is_complete() and f.source_authority == "statement"
        for row in actual.values()
        for f in row[2]
    )
    assert {g["ticker"]: len(g["expected"]) for g in source.spec()["cases"]} == {
        "MSFT": 7,
        "ORCL": 5,
        "WMT": 7,
    }
    assert sum(d["duplicates"] for d in source.spec()["documents"]) == 1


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
        "period_type",
        "source_concept",
    ],
)
def test_changed_native_candidate_cannot_be_selected(actual, monkeypatch, field):
    raw, parsed, selected, facts, gaps = actual["msft-2025"]
    first = selected[0]
    updates = {
        "value": first.value + Decimal(1),
        "scale": 1000,
        "currency": "HKD",
        "source_cell": (0, 0),
        "source_authority": "unknown",
        "scope": Scope.PARENT,
        "period_start": date(1900, 1, 1),
        "period_end": date(1900, 12, 31),
        "period_type": PeriodType.POINT_IN_TIME if first.period_start else PeriodType.DURATION,
        "source_concept": "Assets",
    }
    changed = [replace(f, **{field: updates[field]}) if f == first else f for f in facts]
    monkeypatch.setattr("app.facts.extractor.extract_facts", lambda *_: (changed, gaps))
    with pytest.raises(ValueError, match="原生候选"):
        source.selected(parsed, raw, "msft-2025")


def test_different_original_bytes_are_rejected(actual):
    raw, parsed, *_ = actual["msft-2025"]
    with pytest.raises(ValueError, match="原件绑定"):
        source.selected(parsed, raw + b" ", "msft-2025")


@pytest.mark.parametrize("ticker", ["MSFT", "ORCL", "WMT"])
@pytest.mark.parametrize("change", ["none", "value", "document", "period_kind", "source_cell"])
def test_actual_orm_period_source_and_value(ticker, change):
    documents = {
        d["source"]["source_id"]: {"doc_id": str(uuid5(NAMESPACE_URL, d["source"]["sha256"]))}
        for d in source.spec()["documents"]
    }
    facts, locations = [], {}
    for item in source.case_spec(ticker)["expected"]:
        c = item["candidate"]
        cell_id = uuid5(
            NAMESPACE_URL,
            item["source_id"] + str(c["source_table_ordinal"]) + str(c["source_cell"]),
        )
        locations[cell_id] = (
            c["source_table_ordinal"],
            *c["source_cell"],
            documents[item["source_id"]]["doc_id"],
        )
        facts.append(
            Fact(
                metric_code=c["metric_code"],
                value_num=Decimal(c["value"]),
                period_start=date.fromisoformat(c["period_start"]) if c["period_start"] else None,
                period_end=date.fromisoformat(c["period_end"]),
                period_type=c["period_type"],
                period_precision="exact",
                currency="USD",
                scale=1_000_000,
                scope="consolidated",
                source_authority="statement",
                source_table_ordinal=c["source_table_ordinal"],
                source_row=c["source_cell"][0],
                source_col=c["source_cell"][1],
                source_cell_id=cell_id,
            )
        )
    if change == "value":
        facts[0].value_num += 1
    elif change == "document":
        old = locations[facts[0].source_cell_id]
        locations[facts[0].source_cell_id] = (*old[:3], str(UUID(int=0)))
    elif change == "source_cell":
        facts[0].source_cell_id = UUID(int=0)
    elif change == "period_kind":
        facts[0].period_type = (
            "duration" if facts[0].period_type == "point_in_time" else "point_in_time"
        )
    if change == "none":
        run.verify_written(ticker, facts, documents, locations)
    else:
        with pytest.raises(ValueError, match="实际落库事实"):
            run.verify_written(ticker, facts, documents, locations)


def test_owner_token_cannot_run_engineering_write(monkeypatch):
    monkeypatch.setattr(source, "actor", lambda: {"sid": "owner", "name": "owner"})
    with pytest.raises(ValueError, match="真实 Windows"):
        source.engineering_actor()


def test_old_meta_database_cannot_be_reused(tmp_path, monkeypatch):
    value = source.plan() | {"database": "fintrace_p5_r06_meta_b60c38b811dc4cac"}
    (tmp_path / "environment-plan.json").write_bytes(source.encoded(value))
    monkeypatch.setattr(source, "BASE", tmp_path)
    with pytest.raises(ValueError, match="新建专用库"):
        source.plan()


@pytest.mark.parametrize("method", ["connect", "connect_ex"])
def test_other_network_is_denied(method):
    with (
        source.database_network_only(),
        socket.socket() as sock,
        pytest.raises(ValueError, match="仅允许"),
    ):
        getattr(sock, method)(("example.com", 443))


def test_event_loop_exists_before_network_guard(monkeypatch):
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
