"""以真实 Rubrik 原件验证唯一主表/MD&A 候选绑定及工程写入边界。"""

# pytest 证据不位于 backend/tests，显式沿用测试断言规则。
# ruff: noqa: S101

from __future__ import annotations

import asyncio
import socket
import sys
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import source  # noqa: E402

from app.facts.extractor import extract_facts  # noqa: E402
from app.ingest.parser import parse_document  # noqa: E402


@pytest.fixture(scope="module")
def actual():
    raw = source.original()
    parsed = parse_document(raw, filename="rubrik-fy2026.pdf")
    facts = source.selected(parsed, raw)
    return raw, parsed, facts


def test_real_candidates_keep_low_authority_first_and_primary_complete(actual):
    _raw, _parsed, facts = actual
    assert len(facts) == 6
    assert [f.source_authority for f in facts] == ["mda"] * 3 + ["statement"] * 3
    assert all(f.is_complete() for f in facts)
    assert {f.metric_code for f in facts} == {"total_revenue", "cost_of_revenue", "gross_profit"}


@pytest.mark.parametrize(
    "field", ["value", "scale", "currency", "source_cell", "source_authority", "period_start"]
)
def test_changed_primary_fact_cannot_enter_the_bound_batch(actual, monkeypatch, field):
    raw, parsed, selected = actual
    primary = selected[-1]
    changes = {
        "value": primary.value + Decimal(1),
        "scale": 1_000_000,
        "currency": "HKD",
        "source_cell": (0, 0),
        "source_authority": "mda",
        "period_start": date(2026, 1, 1),
    }
    all_facts, gaps = extract_facts(parsed.tables, parsed.blocks)
    altered = [replace(f, **{field: changes[field]}) if f == primary else f for f in all_facts]
    monkeypatch.setattr("app.facts.extractor.extract_facts", lambda *_a, **_k: (altered, gaps))
    with pytest.raises(ValueError, match="不唯一匹配"):
        source.selected(parsed, raw)


def test_changed_original_cannot_enter_the_bound_batch(actual):
    raw, parsed, _facts = actual
    with pytest.raises(ValueError, match="原件"):
        source.selected(parsed, raw + b" ")


def test_nonengineering_token_is_rejected_before_writes(monkeypatch):
    monkeypatch.setattr(source, "actor", lambda: {"name": "owner", "sid": "different-sid"})
    with pytest.raises(ValueError, match="真实 Windows 工程账户"):
        source.engineering_actor()


def test_existing_business_database_cannot_be_used(tmp_path, monkeypatch):
    environment = source.plan() | {"database": "fintrace"}
    (tmp_path / "environment-plan.json").write_bytes(source.encoded(environment))
    monkeypatch.setattr(source, "BASE", tmp_path)
    with pytest.raises(ValueError, match="专用库"):
        source.plan()


def test_non_database_network_is_rejected_without_sending():
    with (
        source.database_network_only(),
        socket.socket() as sock,
        pytest.raises(ValueError, match="仅允许连接登记的数据库"),
    ):
        sock.connect(("example.com", 443))


def test_event_loop_initializes_before_guard_but_business_network_stays_blocked(monkeypatch):
    import run

    observed = []

    async def ingest():
        observed.append("ingest")
        with socket.socket() as sock, pytest.raises(ValueError, match="仅允许"):
            sock.connect(("example.com", 443))

    async def export(*, check):
        observed.append(("export", check))

    monkeypatch.setattr(run, "ingest", ingest)
    monkeypatch.setattr(run, "export", export)
    asyncio.run(run.execute(True, False))
    assert observed == ["ingest", ("export", False)]


@pytest.mark.parametrize("changed", [False, True])
def test_database_readback_uses_actual_orm_numeric_column(changed):
    import run

    from app.db.models.facts import Fact

    facts = [
        Fact(
            metric_code=c["metric"],
            value_num=Decimal(c["value"]),
            source_table_ordinal=c["table_ordinal"],
            source_row=c["source_cell"][0],
            source_col=c["source_cell"][1],
            source_authority="statement",
            currency=c["currency"],
            scale=c["scale"],
        )
        for c in source.spec()["expected"]
        if c["authority"] == "statement"
    ]
    if changed:
        facts[0].value_num += Decimal(1)
        with pytest.raises(ValueError, match="真实落库来源"):
            run.verify_written(facts)
    else:
        run.verify_written(facts)


@pytest.mark.parametrize(
    "field", ["currency", "scale", "source_authority", "source_page", "source_cell"]
)
def test_actual_snapshot_tampering_cannot_become_qualified_by_rehashing(field):
    import replay

    from app.diligence.contracts import SnapshotArtifact

    artifact = SnapshotArtifact.model_validate_json((source.OUT / "snapshot.json").read_bytes())
    fact = artifact.snapshot.facts[0]
    if field in {"source_page", "source_cell"}:
        changes = {"page": 71} if field == "source_page" else {"row": 0, "col": 0}
        changed = fact.model_copy(update={"source": fact.source.model_copy(update=changes)})
    else:
        changed = fact.model_copy(
            update={
                field: {"currency": "HKD", "scale": 1_000_000, "source_authority": "mda"}[field]
            }
        )
    altered = artifact.snapshot.model_copy(
        update={"facts": (changed, *artifact.snapshot.facts[1:])}
    )
    forged = artifact.model_copy(update={"snapshot": altered, "snapshot_sha256": altered.sha256})
    with pytest.raises(ValueError, match="原值、口径或主表源格"):
        replay.validate(forged)


def test_actual_snapshot_replays_the_independent_equation():
    import replay

    from app.diligence.contracts import SnapshotArtifact

    artifact = SnapshotArtifact.model_validate_json((source.OUT / "snapshot.json").read_bytes())
    result = replay.validate(artifact)
    assert result["qualified_primary_facts"] == 3
    assert Decimal(result["gaap_residual_usd"]) == 0
