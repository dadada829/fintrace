"""Task 6/7：真实快照拒绝、必经上下文、scope/space 和生产 tsquery 回归。"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p3_corpus_guard as guard  # noqa: E402
from scripts.p3_build_corpus_manifest import CorpusManifest  # noqa: E402
from scripts.p3_evidence_match import SourceCatalog  # noqa: E402
from scripts.p3_filter_ceiling import (  # noqa: E402
    delivered_candidate,
    eligible_ids,
    possible_member_ids,
)

from app.rag.vector import EvidenceSpace  # noqa: E402


def test_caller_cannot_construct_validated_context_with_a_boolean():
    with pytest.raises(guard.CorpusInvalidError, match="requires_live_guard"):
        guard.ValidatedCorpus(True, None, None, "snapshot")


def test_expired_context_cannot_open_a_retrieval_engine():
    ctx = object.__new__(guard.ValidatedCorpus)
    ctx.active = False
    with pytest.raises(guard.CorpusInvalidError, match="expired"):
        ctx.async_engine()


@pytest.mark.parametrize("mode", ["separate", "driver"])
def test_snapshot_import_preserves_lifetime_and_readonly_isolation(monkeypatch, mode):
    created, callbacks, sql = [], [], []

    def create(_dsn, **kwargs):
        created.append(kwargs)
        return SimpleNamespace(sync_engine=object())

    def listens_for(_engine, name):
        assert name == "begin"

        def register(callback):
            callbacks.append(callback)
            return callback

        return register

    monkeypatch.setattr(guard, "create_async_engine", create)
    monkeypatch.setattr(
        guard, "runtime_dsn", lambda role: "registered_reader" if role == "reader" else None
    )
    monkeypatch.setattr(guard, "event", SimpleNamespace(listens_for=listens_for))
    ctx = object.__new__(guard.ValidatedCorpus)
    ctx.active, ctx.snapshot = True, "0000AB-0000CD-1"
    ctx.async_engine(transaction_start=mode)
    callbacks[0](SimpleNamespace(exec_driver_sql=sql.append))
    snapshot_sql = "SET TRANSACTION SNAPSHOT '0000AB-0000CD-1'"
    if mode == "driver":
        assert created == [
            {
                "isolation_level": "REPEATABLE READ",
                "connect_args": {
                    "timeout": 10,
                    "server_settings": {"default_transaction_read_only": "on"},
                },
            }
        ]
        assert sql == [snapshot_sql]
    else:
        assert created == [{"connect_args": {"timeout": 10}}]
        assert sql == ["SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY", snapshot_sql]
    ctx.active = False
    with pytest.raises(guard.CorpusInvalidError, match="expired"):
        callbacks[0](SimpleNamespace(exec_driver_sql=sql.append))


@pytest.mark.parametrize(
    "snapshot,mode", [("bad'; SELECT private", "driver"), ("0000AB-0000CD-1", "unknown")]
)
def test_bad_snapshot_or_transaction_mode_cannot_create_an_engine(monkeypatch, snapshot, mode):
    created = []
    monkeypatch.setattr(
        guard, "create_async_engine", lambda *_args, **_kwargs: created.append(True)
    )
    ctx = object.__new__(guard.ValidatedCorpus)
    ctx.active, ctx.snapshot = True, snapshot
    with pytest.raises(guard.CorpusInvalidError):
        ctx.async_engine(transaction_start=mode)
    assert created == []


def test_rehashed_same_count_corpus_is_still_rejected_against_actual_frozen_content():
    path = ROOT / "docs/review/2026-10-12-p3-corpus-manifest-evidence/manifest.json"
    original = CorpusManifest.model_validate_json(path.read_bytes()).corpus
    data = original.model_dump(mode="json")
    data["tables"]["chunks"]["row_content_sha256"] = "0" * 64
    changed = type(original).model_validate(data)
    assert original.tables["chunks"].rows == changed.tables["chunks"].rows
    with pytest.raises(guard.CorpusInvalidError, match="live_corpus_or_environment_changed"):
        guard.require_same(original, changed)


def test_changed_chunk_snapshot_rejected_before_manifest_is_parsed(tmp_path):
    from scripts.p3_gold_contract import content_sha256

    manifest = (
        ROOT / "docs/review/2026-10-12-p3-corpus-manifest-evidence/manifest.json"
    ).read_bytes()
    (tmp_path / "manifest.json").write_bytes(manifest)
    (tmp_path / "chunks.jsonl").write_bytes(b"changed real snapshot bytes")
    (tmp_path / "files.sha256.json").write_text(
        json.dumps(
            {
                "manifest.json": content_sha256(manifest),
                "chunks.jsonl": "0" * 64,
            }
        )
    )
    with pytest.raises(guard.CorpusInvalidError, match="snapshot_bytes_changed"):
        guard.load_manifest(tmp_path / "manifest.json")


class RecordedConnection:
    """只回放 SQL 控制流；不把该 stub 当作实库权限或性能证据。"""

    def __init__(self, strict_hit):
        self.strict_hit = strict_hit
        self.calls = []

    def execute(self, statement, params):
        self.calls.append((statement.as_string(), params))
        return self

    def fetchone(self):
        return {"hit": self.strict_hit}

    def fetchall(self):
        return []


def test_ceiling_uses_production_union_without_target_dependent_fallback_or_rank_limit():
    ctx = object.__new__(guard.ValidatedCorpus)
    ctx.active = True
    ctx.connection = RecordedConnection(True)
    doc = UUID("3e49a96a-ec86-416e-b66a-008d552f097e")
    query = "cash equivalents'); DROP TABLE facts; --"
    ids, actual_mode = eligible_ids(ctx, query, [doc], EvidenceSpace.TABLE, [])
    assert ids == [] and actual_mode == "strict_union_any_text"
    assert len(ctx.connection.calls) == 1
    final = ctx.connection.calls[0]
    for statement, params in (final,):
        assert query not in statement and params["query"] == query
        assert "doc_id=ANY" in statement and "chunk_type=ANY" in statement
        assert params["docs"] == [doc] and params["types"] == ["row", "intro"]
        assert "LIMIT" not in statement and "ts_rank" not in statement
    assert "replace(plainto_tsquery" in final[0] and " || " in final[0]
    assert "SELECT EXISTS" not in final[0]
    assert "h.is_header" in final[0]


def test_empty_ceiling_query_never_matches_all_documents():
    ctx = object.__new__(guard.ValidatedCorpus)
    ctx.active = True
    ctx.connection = RecordedConnection(False)
    assert eligible_ids(ctx, "!?!", [], EvidenceSpace.NARRATIVE, []) == ([], "empty_query")
    assert ctx.connection.calls == []


@pytest.mark.parametrize("authentic_helper", [True, False])
def test_metadata_uses_engineering_identity_and_actual_helper_digest(monkeypatch, authentic_helper):
    from types import SimpleNamespace

    from scripts.p3_gold_contract import content_sha256

    manifest = CorpusManifest.model_validate_json(
        (ROOT / "docs/review/2026-10-12-p3-corpus-manifest-evidence/manifest.json").read_bytes()
    )
    container = manifest.corpus.environment["container"]
    expected = content_sha256((ROOT / "scripts/p3_public_container_snapshot.sh").read_bytes())
    digest = expected if authentic_helper else "0" * 64

    def run(args, **kwargs):
        assert "fintrace-engineer@192.168.100.128" in args
        assert "root@192.168.100.128" not in args
        assert "sudo -n /usr/local/sbin/fintrace-public-container-snapshot" in args[-1]
        assert "ConnectTimeout=8" in args and kwargs["timeout"] == 30
        return SimpleNamespace(stdout=(digest + "  helper\n" + json.dumps(container)).encode())

    monkeypatch.setattr(guard.subprocess, "run", run)
    if authentic_helper:
        assert guard.container_snapshot().model_dump(mode="json") == container
    else:
        with pytest.raises(guard.CorpusInvalidError, match="metadata_helper_changed"):
            guard.container_snapshot()


def test_actual_pdf_table_body_text_members_are_not_lost_by_old_row_binding():
    path = ROOT / "backend/tests/fixtures/p3/candidate-ceiling-missing-members-v1.json"
    data = json.loads(path.read_bytes())
    catalog = SourceCatalog.model_validate(
        {
            "schema_version": "p3-match-source-v1",
            "parser_version": "real-public-replay",
            "locator_version": "locator-v1",
            "normalization_version": "quote-norm-v1",
            "documents": [data["source_document"]],
            "units": [data["source_unit"]],
        }
    )
    unit = catalog.units[0]
    from types import SimpleNamespace

    live = SimpleNamespace(
        document_ids={unit.document_id: {"doc_id": data["production_document_id"]}},
        units={unit.key: {"chunk_ids": data["original_binding_chunk_ids"]}},
    )
    ctx = object.__new__(guard.ValidatedCorpus)
    ctx.active = True

    class SourcePageConnection:
        def execute(self, statement, params):
            assert "LIMIT" not in statement
            assert "p.doc_id=b.doc_id AND p.page_no=b.page_no" in statement
            assert params == {
                "docs": [UUID(data["production_document_id"])],
                "pages": [unit.locator.page],
            }
            return self

        def fetchall(self):
            return [
                {k: UUID(v) if k in {"doc_id", "chunk_id"} else v for k, v in row.items()}
                for row in data["additional_text_members"]
            ]

    ctx.connection = SourcePageConnection()
    members = possible_member_ids(ctx, catalog, live)
    original = {UUID(x) for x in data["original_binding_chunk_ids"]}
    additional = {UUID(r["chunk_id"]) for r in data["additional_text_members"]}
    assert additional and not (additional & original)
    assert members[unit.document_id] == original | additional


@pytest.mark.parametrize("changed", [False, True])
@pytest.mark.parametrize("original_store_changed", [False, True])
def test_guard_persists_real_before_after_values_even_when_after_check_fails(
    monkeypatch, tmp_path, changed, original_store_changed
):
    manifest = CorpusManifest.model_validate_json(
        (ROOT / "docs/review/2026-10-12-p3-corpus-manifest-evidence/manifest.json").read_bytes()
    )
    after = manifest.corpus.model_dump(mode="json")
    if changed:
        after["tables"]["chunks"]["row_content_sha256"] = "0" * 64
    captures = iter([manifest.corpus, type(manifest.corpus).model_validate(after)])

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, sql):
            return self

        def fetchone(self):
            return {"snapshot": "0000AB-0000CD-1"}

    monkeypatch.setattr(guard, "load_manifest", lambda *args: manifest)
    monkeypatch.setattr(guard, "binding_inputs", lambda *args: ({}, manifest.input_bindings))
    monkeypatch.setattr(guard, "candidate_code", lambda *args: {"code_sha256": "1" * 64})
    monkeypatch.setattr(guard, "public_connection", Connection)
    monkeypatch.setattr(guard, "container_snapshot", lambda: None)
    monkeypatch.setattr(guard, "capture_corpus", lambda *args: next(captures))
    from scripts.p3_build_corpus_manifest import RowInventory

    inventories = iter(
        [
            RowInventory(rows=24, row_content_sha256="1" * 64),
            RowInventory(rows=120, row_content_sha256="2" * 64),
            RowInventory(rows=24, row_content_sha256=("0" if original_store_changed else "1") * 64),
            RowInventory(rows=120, row_content_sha256="2" * 64),
        ]
    )
    monkeypatch.setattr(guard, "row_inventory", lambda *args: next(inventories))

    if changed or original_store_changed:
        with (
            pytest.raises(guard.CorpusInvalidError, match="live_corpus_or_environment_changed"),
            guard.corpus_guard(
                tmp_path / "manifest",
                tmp_path / "binding",
                audit_directory=tmp_path / "audit",
                guard_original_store=True,
            ) as ctx,
        ):
            assert ctx.active
        assert ctx.receipt is None
    else:
        with guard.corpus_guard(
            tmp_path / "manifest",
            tmp_path / "binding",
            audit_directory=tmp_path / "audit",
            guard_original_store=True,
        ) as ctx:
            assert ctx.active
        assert ctx.receipt["before_after_equal"]
        assert ctx.receipt["original_store_before_after_equal"]
    assert not ctx.active
    assert json.loads((tmp_path / "audit/before.json").read_bytes()) == manifest.corpus.model_dump(
        mode="json"
    )
    assert json.loads((tmp_path / "audit/after.json").read_bytes()) == after
    originals_before = json.loads((tmp_path / "audit/original-store-before.json").read_bytes())
    originals_after = json.loads((tmp_path / "audit/original-store-after.json").read_bytes())
    assert (originals_before != originals_after) == original_store_changed


@pytest.mark.parametrize("original_context,expected_type", [(True, "narrative"), (False, "table")])
def test_actual_midea_text_row_uses_online_source_type_conversion(original_context, expected_type):
    from dataclasses import replace

    from app.api.routers.retrieve import _parse
    from app.api.schemas.retrieve import RetrieveRequest
    from app.rag.hydration import HydratedTable, SourceFragment, SourceLocator

    path = ROOT / "backend/tests/fixtures/p3/candidate-ceiling-table-narrative-v1.json"
    data = json.loads(path.read_bytes())
    raw = data["hydrated"]

    def fragment(raw):
        return SourceFragment(
            **{
                **raw,
                "doc_id": UUID(raw["doc_id"]),
                "locators": tuple(SourceLocator(**loc) for loc in raw["locators"]),
            }
        )

    assert raw["numeric_cells"] == []  # 来自实际美的原文行，未制作财务样本。
    row = HydratedTable(
        **{
            **raw,
            "chunk_id": UUID(raw["chunk_id"]),
            "fragment": fragment(raw["fragment"]),
            "numeric_cells": (),
            "context_fragments": tuple(fragment(f) for f in raw["context_fragments"]),
        }
    )
    if not original_context:
        row = replace(row, context_fragments=())
    parsed = _parse(RetrieveRequest(query=data["query"], allowed_doc_ids=[UUID(data["doc_id"])]))

    class InspectSourceType:
        def references(self, actual):
            assert actual["source_type"] == expected_type
            assert actual["value"] is None
            return []  # 这里只验证实际转换；来源目录不齐时仍须拒绝计为命中。

    assert delivered_candidate(row, parsed, InspectSourceType(), row.chunk_id) is None
