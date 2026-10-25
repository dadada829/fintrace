"""用已冻结真实候选验证调用方绑定与执行边界，不伪称已运行摄取。"""

# 本目录测试沿用 backend/tests 的断言约定。
# ruff: noqa: S101

from __future__ import annotations

import asyncio
import json
import socket
import sys
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source

from app.db.models.facts import Fact
from app.facts.models import (
    Agreement,
    ExtractorKind,
    FactCandidate,
    PeriodPrecision,
    PeriodType,
    Scope,
    UnitSource,
)
from app.ingest.models import TableData


@pytest.fixture
def captured():
    previous = source.ROOT / "docs/review/2026-10-25-p2-pdf-text-alignment-evidence"
    cases = {}
    for ticker in source.CIKS:
        data = json.loads((previous / f"native-{ticker.lower()}.json").read_bytes())
        tables = [
            TableData(grid=t["grid"], pages=t["pages"], ordinal=t["ordinal"])
            for t in data["statement_page_tables"]
        ]
        facts = []
        for c in source.case_spec(ticker)["expected"]:
            facts.append(
                FactCandidate(
                    metric_code=c["metric_code"],
                    value=Decimal(c["value"]),
                    source_table_ordinal=c["source_table_ordinal"],
                    source_cell=tuple(c["source_cell"]),
                    label=c["label"],
                    header_path=tuple(c["header_path"]),
                    period_end=date.fromisoformat(c["period_end"]),
                    period_start=date.fromisoformat(c["period_start"]),
                    period_type=PeriodType(c["period_type"]),
                    scope=Scope(c["scope"]),
                    unit=c["unit"],
                    scale=c["scale"],
                    currency=c["currency"],
                    extractor=ExtractorKind(c["extractor"]),
                    period_precision=PeriodPrecision(c["period_precision"]),
                    unit_source=UnitSource(c["unit_source"]),
                    confidence=Decimal(c["confidence"]),
                    xbrl_agreement=Agreement(c["xbrl_agreement"]),
                    source_authority=c["source_authority"],
                    source_format=c["source_format"],
                    source_concept=c["source_concept"],
                )
            )
        cases[ticker] = (SimpleNamespace(tables=tables, blocks=[]), facts)
    return cases


@pytest.mark.parametrize("ticker", ["S", "OKTA", "CRWD"])
def test_frozen_real_candidate_binding(captured, monkeypatch, ticker):
    parsed, facts = captured[ticker]
    monkeypatch.setattr("app.facts.extractor.extract_facts", lambda *_: (facts, []))
    actual = source.selected(parsed, source.original(ticker), ticker)
    assert len(actual) == source.case_spec(ticker)["candidate_count"]
    assert {f.metric_code for f in actual} == source.METRICS


@pytest.mark.parametrize("ticker", ["S", "OKTA", "CRWD"])
@pytest.mark.parametrize(
    "field", ["value", "scale", "currency", "source_cell", "source_authority", "period_start"]
)
def test_changed_candidate_cannot_enter_bound_batch(captured, monkeypatch, ticker, field):
    parsed, facts = captured[ticker]
    changes = {
        "value": facts[0].value + 1,
        "scale": 1,
        "currency": "HKD",
        "source_cell": (0, 0),
        "source_authority": "mda",
        "period_start": date(2026, 1, 1),
    }
    altered = [replace(facts[0], **{field: changes[field]}), *facts[1:]]
    monkeypatch.setattr("app.facts.extractor.extract_facts", lambda *_: (altered, []))
    with pytest.raises(ValueError, match="原生候选"):
        source.selected(parsed, source.original(ticker), ticker)


@pytest.mark.parametrize("ticker", ["S", "OKTA", "CRWD"])
def test_original_tampering_is_rejected(captured, ticker):
    with pytest.raises(ValueError, match="登记原件"):
        source.selected(captured[ticker][0], source.original(ticker) + b" ", ticker)


def test_wrong_windows_identity_is_rejected(monkeypatch):
    monkeypatch.setattr(source, "actor", lambda: {"name": "owner", "sid": "different"})
    with pytest.raises(ValueError, match="真实 Windows 工程账户"):
        source.engineering_actor()


def test_business_or_old_batch_database_cannot_be_used(tmp_path, monkeypatch):
    plan = source.plan() | {"database": "fintrace_p5_r10_ce20178df88b4a68"}
    (tmp_path / "environment-plan.json").write_bytes(source.encoded(plan))
    monkeypatch.setattr(source, "BASE", tmp_path)
    with pytest.raises(ValueError, match="新建专用库"):
        source.plan()


@pytest.mark.parametrize("method", ["connect", "connect_ex"])
def test_other_network_is_rejected_without_sending(method):
    with (
        source.database_network_only(),
        socket.socket() as sock,
        pytest.raises(ValueError, match="仅允许登记数据库"),
    ):
        getattr(sock, method)(("example.com", 443))


def test_event_loop_is_created_before_business_network_guard(monkeypatch):
    import run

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


@pytest.mark.parametrize("ticker", ["S", "OKTA", "CRWD"])
@pytest.mark.parametrize("changed", [False, True])
def test_actual_orm_numeric_column_and_primary_source(ticker, changed):
    import run

    facts = [
        Fact(
            metric_code=k,
            value_num=Decimal(c["value"]),
            source_table_ordinal=c["source_table_ordinal"],
            source_row=c["source_cell"][0],
            source_col=c["source_cell"][1],
            source_authority="statement",
            currency="USD",
            scale=c["scale"],
            scope="consolidated",
            period_start=date(2025, 2, 1),
            period_end=date(2026, 1, 31),
            period_precision="exact",
        )
        for k, c in source.primary_expected(ticker).items()
    ]
    if changed:
        facts[0].value_num += Decimal(1)
        with pytest.raises(ValueError, match="实际落库"):
            run.verify_written(ticker, facts)
    else:
        run.verify_written(ticker, facts)
