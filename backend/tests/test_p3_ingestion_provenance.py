"""真实公开语料/生产收据的版本误标回归；驱动替身，不写任何数据库。"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest

from app.facts.committer import CommitReport
from app.facts.pipeline import FactsPipelineReport
from app.ingest.store import StoreOutcome

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p3_public_corpus as corpus  # noqa: E402
from scripts.p3_evidence_match import SourceCatalog  # noqa: E402
from scripts.p3_gold_contract import content_sha256  # noqa: E402

EVIDENCE = ROOT / "docs/implementation/2026-10-10-p3-public-corpus-evidence"
STATE = ROOT / "docs/implementation/2026-10-11-p3-calc-adapter-fix-evidence/corpus-before.json"
READER = "postgresql+asyncpg://fintrace_eval_readonly:fixture@192.168.100.128:15432/fintrace_eval"


@pytest.fixture
def captured():
    state_bytes = STATE.read_bytes()
    receipt_bytes = (EVIDENCE / "msft-2025-ingest.json").read_bytes()
    assert content_sha256(state_bytes) == (
        "440ede4d91eafed59ea8f4f1d80b9fdd67d4cc64d7934d74fd6984d9f7772a7f"
    )
    assert content_sha256(receipt_bytes) == (
        "2c783f4abd3faddb5a051d483a2f4c7fd9f10049c575133de1c1950f7075330f"
    )
    state = json.loads(state_bytes)
    receipt = json.loads(receipt_bytes)
    assert state["tables"]["documents"]["rows"] == 24
    assert receipt["status"] == "production_ingested" and receipt["store"]["created"]
    catalog = SourceCatalog.model_validate_json(
        (ROOT / "docs/evaluation/p3/public-live-binding-v1/sources.json").read_bytes()
    )
    sources = [
        corpus.PublicSource(d, Path(d.document_id + ".htm"), 2025)
        for d in catalog.documents
        if d.document_id == "msft-2025"
    ]
    return state, receipt, sources


class Result:
    def __init__(self, value):
        self.value = value

    def fetchone(self):
        return self.value

    def fetchall(self):
        return self.value


class ReadConnection:
    def __init__(self, counts, *, identity=None, revision=None):
        self.counts = counts
        self.identity = identity or ("fintrace_eval", "fintrace_eval_readonly", "on")
        self.revision = revision or [(corpus.REVISION,)]
        self.statements = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def execute(self, statement):
        text = statement if isinstance(statement, str) else statement.as_string()
        self.statements.append(text)
        if text.startswith("SELECT current_database"):
            return Result(self.identity)
        if "alembic_version" in text:
            return Result(self.revision)
        if text.startswith("SELECT count(*)"):
            name = text.split('"')[1]
            return Result((self.counts[name],) if name in self.counts else None)
        return Result(None)


def reader(monkeypatch, counts, **kwargs):
    connection = ReadConnection(counts, **kwargs)
    connect = Mock(return_value=connection)
    monkeypatch.setattr(corpus.psycopg, "connect", connect)
    return connection, connect


def test_actual_existing_corpus_cannot_be_retained_under_current_producer(
    monkeypatch, tmp_path, captured
):
    state, _, sources = captured
    original = json.loads((EVIDENCE / "producer.json").read_bytes())
    assert original["code_sha256"] != corpus.producer()["code_sha256"]
    counts = {n: v["rows"] for n, v in state["tables"].items()}
    reader(monkeypatch, counts)
    monkeypatch.setattr(
        corpus, "inventory", lambda: (sources, SimpleNamespace(fingerprint="unused"))
    )
    monkeypatch.setattr(corpus, "verified_bytes", lambda _: b"source verified separately")
    monkeypatch.setattr(corpus, "runtime_dsn", lambda role: READER)
    writer = Mock(side_effect=AssertionError("write role must not be opened"))
    parse = Mock(side_effect=AssertionError("existing sources must not be relabelled"))
    monkeypatch.setattr(corpus, "create_async_engine", writer)
    monkeypatch.setattr(corpus, "parse_document", parse)
    with pytest.raises(corpus.PublicProductionError, match="target_not_empty_rebuild_required"):
        asyncio.run(corpus.ingest(tmp_path))
    writer.assert_not_called()
    parse.assert_not_called()
    assert list(tmp_path.iterdir()) == []


def test_empty_target_allows_preseeded_dictionary_but_queries_every_business_table(monkeypatch):
    counts = dict.fromkeys(corpus.TABLES, 0)
    counts["metric_dict"] = 83
    connection, _ = reader(monkeypatch, counts)
    result = corpus.production_preflight(READER)
    assert result["status"] == "empty_public_production_target_verified"
    assert result["table_counts"] == {n: 0 for n in corpus.TABLES if n != "metric_dict"}
    assert connection.statements[0].endswith("REPEATABLE READ READ ONLY")
    assert all(s.startswith(("SET TRANSACTION", "SELECT")) for s in connection.statements)


@pytest.mark.parametrize(
    "url",
    [READER.replace(":15432/", ":5432/"), READER.replace("fintrace_eval_readonly:", "postgres:")],
)
def test_preflight_rejects_wrong_target_or_admin_before_connecting(monkeypatch, url):
    _, connect = reader(monkeypatch, {})
    with pytest.raises(corpus.PublicProductionError, match="requires_registered_reader"):
        corpus.production_preflight(url)
    connect.assert_not_called()


@pytest.mark.parametrize(
    "identity",
    [
        ("fintrace_holdout", "fintrace_eval_readonly", "on"),
        ("fintrace_eval", "postgres", "on"),
        ("fintrace_eval", "fintrace_eval_readonly", "off"),
    ],
)
def test_actual_connection_identity_must_match_registered_readonly_role(monkeypatch, identity):
    connection, _ = reader(monkeypatch, {}, identity=identity)
    with pytest.raises(corpus.PublicProductionError, match="reader_identity_mismatch"):
        corpus.production_preflight(READER)
    assert not any("count(*)" in s for s in connection.statements)


def test_revision_drift_rejects_before_reading_business_tables(monkeypatch):
    connection, _ = reader(monkeypatch, {}, revision=[("20261011_0200_p3_drop_dup_idx",)])
    with pytest.raises(corpus.PublicProductionError, match="schema_revision_mismatch"):
        corpus.production_preflight(READER)
    assert not any("count(*)" in s for s in connection.statements)


def test_missing_count_is_not_treated_as_an_empty_target(monkeypatch):
    reader(monkeypatch, {})
    with pytest.raises(corpus.PublicProductionError, match="business_count_missing"):
        corpus.production_preflight(READER)


@pytest.mark.parametrize("table", [n for n in corpus.TABLES if n != "metric_dict"])
def test_leftover_business_rows_prevent_fresh_production_even_without_documents(
    monkeypatch, captured, table
):
    state, _, _ = captured
    counts = dict.fromkeys(corpus.TABLES, 0)
    # 原实库计数；xbrl/concept 的占用是拒绝性畸形状态，非合成财务答案。
    counts[table] = state["tables"][table]["rows"] or 1
    reader(monkeypatch, counts)
    with pytest.raises(corpus.PublicProductionError, match="target_not_empty_rebuild_required"):
        corpus.production_preflight(READER)


class Transaction:
    def __init__(self):
        self.exit_type = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, *args):
        self.exit_type = exc_type


class Session:
    def __init__(self, values):
        self.values = iter(values)
        self.transactions = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def scalar(self, *args):
        return next(self.values)

    async def flush(self):
        return None

    def begin(self):
        tx = Transaction()
        self.transactions.append(tx)
        return tx


def driver(monkeypatch, captured, *, appeared=False, reused=False):
    state, receipt, sources = captured
    monkeypatch.setattr(
        corpus, "inventory", lambda: (sources, SimpleNamespace(fingerprint="fixed"))
    )
    monkeypatch.setattr(corpus, "verified_bytes", lambda _: b"source verified separately")
    monkeypatch.setattr(corpus, "runtime_dsn", lambda role: READER)
    monkeypatch.setattr(corpus, "production_preflight", lambda _: {"status": "empty_verified"})
    entity = SimpleNamespace(entity_id=UUID(receipt["entity_id"]))
    session = Session([UUID(receipt["store"]["doc_id"])] if appeared else [None, entity])
    engine = SimpleNamespace(dispose=AsyncMock())
    monkeypatch.setattr(corpus, "create_async_engine", lambda *args, **kwargs: engine)
    monkeypatch.setattr(corpus, "async_sessionmaker", lambda *args, **kwargs: lambda: session)
    monkeypatch.setattr(
        corpus, "parse_document", lambda *args, **kwargs: SimpleNamespace(warnings=[])
    )
    store = {**receipt["store"], "doc_id": UUID(receipt["store"]["doc_id"]), "created": not reused}
    monkeypatch.setattr(corpus, "store_document", AsyncMock(return_value=StoreOutcome(**store)))
    facts = AsyncMock(
        return_value=FactsPipelineReport(
            CommitReport(**receipt["facts_commit"]), receipt["extraction_gaps_written"]
        )
    )
    monkeypatch.setattr(corpus, "run_facts_pipeline", facts)
    monkeypatch.setattr(corpus, "snapshot", lambda *args, **kwargs: state)
    return engine, session, facts


@pytest.mark.asyncio
async def test_document_appearing_after_preflight_cannot_be_retained(
    monkeypatch, tmp_path, captured
):
    engine, _, facts = driver(monkeypatch, captured, appeared=True)
    with pytest.raises(corpus.PublicProductionError, match="document_appeared_after_preflight"):
        await corpus.ingest(tmp_path)
    facts.assert_not_awaited()
    engine.dispose.assert_awaited_once()
    assert not (tmp_path / "ingestion.json").exists()
    assert not list(tmp_path.glob("*-ingest.json"))


@pytest.mark.asyncio
async def test_store_dedup_race_rejects_before_fact_pipeline_and_aborts_transaction(
    monkeypatch, tmp_path, captured
):
    engine, session, facts = driver(monkeypatch, captured, reused=True)
    with pytest.raises(corpus.PublicProductionError, match="store_reused_document_not_produced"):
        await corpus.ingest(tmp_path)
    facts.assert_not_awaited()
    assert session.transactions[0].exit_type is corpus.PublicProductionError
    engine.dispose.assert_awaited_once()
    assert not (tmp_path / "ingestion.json").exists()


@pytest.mark.asyncio
async def test_source_code_changed_during_real_receipt_flow_cannot_claim_completion(
    monkeypatch, tmp_path, captured
):
    engine, _, _ = driver(monkeypatch, captured)
    recipe = corpus.producer()
    monkeypatch.setattr(corpus, "producer", Mock(side_effect=[recipe, {**recipe, "changed": True}]))
    with pytest.raises(corpus.PublicProductionError, match="producer_changed_during_ingestion"):
        await corpus.ingest(tmp_path)
    assert (tmp_path / "msft-2025-ingest.json").exists()  # 原真实生产形态的局部收据保留。
    assert not (tmp_path / "ingestion.json").exists()
    engine.dispose.assert_awaited_once()


@pytest.mark.asyncio
async def test_new_document_path_still_runs_store_and_facts_with_current_recipe(
    monkeypatch, tmp_path, captured
):
    _, receipt, _ = captured
    engine, session, facts = driver(monkeypatch, captured)
    result = await corpus.ingest(tmp_path)
    facts.assert_awaited_once()
    engine.dispose.assert_awaited_once()
    assert session.transactions[0].exit_type is None
    record = json.loads((tmp_path / "msft-2025-ingest.json").read_bytes())
    assert record["source_sha256"] == receipt["source_sha256"]
    assert record["store"] == receipt["store"]
    assert record["facts_commit"] == receipt["facts_commit"]
    assert result["producer_code_sha256"] == corpus.producer()["code_sha256"]


@pytest.mark.parametrize("known", [True, False])
def test_cli_exposes_fixed_error_code_without_driver_credentials(
    monkeypatch, tmp_path, capsys, known
):
    monkeypatch.setattr(corpus, "inventory", lambda: ([], None))

    async def failure(output):
        if known:
            raise corpus.PublicProductionError(
                "public_production_target_not_empty_rebuild_required"
            )
        raise ValueError("postgresql://user:never-print-this@host/db")

    monkeypatch.setattr(corpus, "ingest", failure)
    monkeypatch.setattr(sys, "argv", ["corpus", "ingest", "--output", str(tmp_path / "new-output")])
    assert corpus.main() == 1
    text = capsys.readouterr().out
    assert "never-print-this" not in text
    result = json.loads(text)
    assert result["error_code"] == (
        "public_production_target_not_empty_rebuild_required" if known else "unclassified"
    )


def test_public_error_rejects_untrusted_dynamic_messages():
    with pytest.raises(ValueError, match="invalid_public_production_error_code"):
        corpus.PublicProductionError("password=must-not-reach-cli")
