"""SQLite 本地执行端契约与边界；受控字节，不冒充真实报告业务验收。"""

import base64
import hashlib
import json
import sqlite3
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import ValidationError

from app.config.models import ReportExportSection
from app.errors import ValidationError as InputValidationError
from app.mcp.report_store import ReportStore, ReportStoreError, initialize_store
from app.mcp.report_types import (
    MAX_REPORT_BYTES,
    MAX_WIRE_BYTES,
    ReportExportIntent,
    ReportResult,
    ReportWire,
    build_report_registry,
    business_scope,
    digest,
    effect_key,
)
from app.runs.canonical import canonical_json


def manifest(tmp_path, **limits):
    return ReportExportSection.model_validate(
        {
            "deployment_id": "a" * 32,
            "storage_id": "b" * 32,
            "database_file": str(tmp_path / uuid.uuid4().hex / "report.sqlite3"),
            "max_storage_bytes": 10 * MAX_REPORT_BYTES,
            "max_receipt_rows": 100,
            "call_timeout_s": 5,
            **limits,
        }
    ).model_dump(mode="json")


def wire_for(config, *, data=None, principal="reviewer", intent=None):
    data = data if data is not None else canonical_json({"text": "受控存储字节"}).encode()
    value = intent or ReportExportIntent(
        source_run_id=str(uuid.uuid4()),
        artifact_id=str(uuid.uuid4()),
        report_sha256="a" * 64,
        bytes_sha256=hashlib.sha256(data).hexdigest(),
        signoff_id=str(uuid.uuid4()),
        signoff_version=1,
        target="exports/report.json",
    )
    return ReportWire(
        deployment_id=config["deployment_id"],
        storage_id=config["storage_id"],
        principal_id=principal,
        intent=value,
        effect_key=effect_key(config["deployment_id"], principal, value),
        business_sha256=digest(business_scope(value)),
        body_base64=base64.b64encode(data).decode(),
    )


def execute(store, wire, *, call_id=None, fingerprint="c" * 64):
    return store.execute(wire, call_id=call_id or str(uuid.uuid4()), fingerprint=fingerprint)


def test_created_reused_have_one_blob_and_distinct_call_receipts(tmp_path):
    config = manifest(tmp_path)
    initialize_store(config)
    store = ReportStore(config)
    wire = wire_for(config)
    a = execute(store, wire)
    b = execute(store, wire, fingerprint="d" * 64)
    assert a["result"]["outcome"] == "created" and b["result"]["outcome"] == "reused"
    assert a["receipt"]["call_id"] != b["receipt"]["call_id"]
    assert b["result"]["created_call_id"] == a["receipt"]["call_id"]
    assert b["result"]["new_stored_bytes"] == 0
    with store.connection(readonly=True) as connection:
        assert connection.execute("SELECT count(*) FROM artifacts").fetchone()[0] == 1
        assert connection.execute("SELECT count(*) FROM calls").fetchone()[0] == 2
    assert ReportStore(config).lookup(b["receipt"]["call_id"], "d" * 64) == b


def test_same_call_replay_and_changed_binding(tmp_path):
    config = manifest(tmp_path)
    initialize_store(config)
    store = ReportStore(config)
    wire = wire_for(config)
    call_id = str(uuid.uuid4())
    a = execute(store, wire, call_id=call_id)
    assert execute(store, wire, call_id=call_id) == a
    with pytest.raises(ReportStoreError):
        execute(store, wire, call_id=call_id, fingerprint="d" * 64)
    assert store.lookup(call_id, "c" * 64) == a


def test_new_signoff_reuses_same_business_effect(tmp_path):
    config = manifest(tmp_path)
    initialize_store(config)
    store = ReportStore(config)
    wire = wire_for(config)
    execute(store, wire)
    new_intent = wire.intent.model_copy(
        update={"signoff_id": str(uuid.uuid4()), "signoff_version": 3}
    )
    new_wire = wire_for(config, data=wire.checked_bytes(), intent=new_intent)
    assert new_wire.effect_key == wire.effect_key
    assert execute(store, new_wire)["result"]["outcome"] == "reused"


def test_concurrent_process_connections_commit_one_effect(tmp_path):
    config = manifest(tmp_path)
    initialize_store(config)
    wire = wire_for(config)
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(execute, ReportStore(config), wire) for _ in range(2)]
        outcomes = sorted(f.result()["result"]["outcome"] for f in futures)
    assert outcomes == ["created", "reused"]


@pytest.mark.parametrize("reason", ["quota_exhausted", "target_conflict"])
def test_persistent_rejection_is_terminal_and_queryable(tmp_path, reason):
    config = manifest(tmp_path, max_storage_bytes=1 if reason == "quota_exhausted" else 1048576)
    initialize_store(config)
    store = ReportStore(config)
    wire = wire_for(config)
    if reason == "target_conflict":
        execute(store, wire)
        wire = wire_for(config)
    call_id = str(uuid.uuid4())
    result = execute(store, wire, call_id=call_id)
    assert result["result"]["outcome"] == "rejected_not_executed"
    assert result["result"]["reason"] == reason
    assert store.lookup(call_id, "c" * 64) == result
    assert execute(store, wire, call_id=call_id) == result
    assert result["result"]["exported_bytes"] == 0


def test_receipt_capacity_cannot_fake_negative_proof(tmp_path):
    config = manifest(tmp_path, max_receipt_rows=1)
    initialize_store(config)
    store = ReportStore(config)
    wire = wire_for(config)
    a = execute(store, wire)
    call_id = str(uuid.uuid4())
    with pytest.raises(ReportStoreError):
        execute(store, wire, call_id=call_id)
    assert store.lookup(call_id, "c" * 64) is None
    assert store.lookup(a["receipt"]["call_id"], "c" * 64) == a


def test_read_is_scoped_and_sqlite_connection_cannot_write(tmp_path):
    config = manifest(tmp_path)
    initialize_store(config)
    store = ReportStore(config)
    wire = wire_for(config)
    execute(store, wire)
    read = ReportStore(config, readonly=True)
    assert read.read(wire.effect_key, "reviewer", wire.intent.report_id) == wire.checked_bytes()
    with pytest.raises(ReportStoreError):
        read.read(wire.effect_key, "other", wire.intent.report_id)
    with read.connection() as connection, pytest.raises(sqlite3.OperationalError):
        connection.execute("INSERT INTO manifest VALUES ('wrong','wrong')")


def test_missing_or_different_storage_is_never_recreated(tmp_path):
    config = manifest(tmp_path)
    with pytest.raises(ReportStoreError):
        ReportStore(config)
    initialize_store(config)
    with pytest.raises(ReportStoreError):
        initialize_store(config)
    with pytest.raises(ReportStoreError):
        ReportStore({**config, "storage_id": "f" * 32})


@pytest.mark.parametrize("field,table", [("payload", "artifacts"), ("response", "calls")])
def test_sqlite_blocks_history_mutation(tmp_path, field, table):
    config = manifest(tmp_path)
    initialize_store(config)
    store = ReportStore(config)
    execute(store, wire_for(config))
    with store.connection() as connection, pytest.raises(sqlite3.IntegrityError):
        connection.execute(f"UPDATE {table} SET {field}='tampered'")  # noqa: S608 - 固定参数集合


def test_wire_supports_70kb_and_full_maximum_with_protocol_overhead(tmp_path):
    config = manifest(tmp_path)
    for size in (70000, MAX_REPORT_BYTES):
        data = canonical_json({"text": "x" * (size - 11)}).encode()
        assert len(data) == size
        wire = wire_for(config, data=data)
        assert wire.checked_bytes() == data
        message = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "export_report",
                "arguments": wire.model_dump(mode="json"),
                "_meta": {"call_id": str(uuid.uuid4()), "request_fingerprint": "c" * 64},
            },
        }
        assert len(json.dumps(message).encode()) + 1 < MAX_WIRE_BYTES
    with pytest.raises(ValueError):
        wire_for(
            config, data=canonical_json({"text": "x" * MAX_REPORT_BYTES}).encode()
        ).checked_bytes()


@pytest.mark.parametrize(
    "patch",
    [
        {"body_base64": "%%%="},
        {"effect_key": "f" * 64},
        {"business_sha256": "f" * 64},
    ],
)
def test_wire_rejects_modified_bytes_or_scope(tmp_path, patch):
    wire = wire_for(manifest(tmp_path))
    with pytest.raises(ValueError):
        wire.model_copy(update=patch).checked_bytes()


def test_registry_uses_distinct_transport_schema_and_frozen_terminal_contract(tmp_path):
    config = manifest(tmp_path)
    registry = build_report_registry(config)
    assert len(registry.tools()) == 2
    spec = registry.get("export_report")
    assert "body_base64" in spec.input_schema["properties"]
    wire = wire_for(config)
    spec.validate_input(wire.intent.model_dump(mode="json"))
    with pytest.raises(InputValidationError):
        spec.validate_input(wire.model_dump(mode="json"))
    assert registry.fingerprint != ""


@pytest.mark.parametrize(
    "patch",
    [
        {"final": False},
        {"outcome": "rejected_not_executed"},
        {"new_stored_bytes": 0},
        {"request_sha256": "fake"},
    ],
)
def test_terminal_schema_refuses_semantically_incomplete_receipts(tmp_path, patch):
    config = manifest(tmp_path)
    initialize_store(config)
    result = execute(ReportStore(config), wire_for(config))["result"]
    with pytest.raises(ValidationError):
        ReportResult.model_validate({**result, **patch})


@pytest.mark.parametrize(
    "field",
    ["schema_version", "capability_version", "serialization_version", "final"],
)
def test_terminal_versions_and_finality_are_explicitly_required(tmp_path, field):
    config = manifest(tmp_path)
    initialize_store(config)
    result = execute(ReportStore(config), wire_for(config))["result"]
    del result[field]
    with pytest.raises(ValidationError):
        ReportResult.model_validate(result)


@pytest.mark.parametrize(
    "patch",
    [
        {"final": 1},
        {"final": "true"},
        {"target": "exports/../report.json"},
        {"target": "exports/another.json"},
        {"report_key": "x" * 73},
        {"published_sha256": "f" * 64},
        {"principal_id": "another"},
        {"business_sha256": "f" * 64},
        {"effect_key": "f" * 64, "artifact_ref": "f" * 64},
    ],
)
def test_terminal_rejects_aliased_or_changed_business_identity(tmp_path, patch):
    config = manifest(tmp_path)
    initialize_store(config)
    result = execute(ReportStore(config), wire_for(config))["result"]
    with pytest.raises(ValidationError):
        ReportResult.model_validate({**result, **patch})


@pytest.mark.parametrize(
    "field,value",
    [
        ("target", "exports/another.json"),
        ("business_sha", "f" * 64),
        ("created_call_id", "00000000-0000-0000-0000-000000000000"),
        ("size", 1),
        ("bytes_sha", "f" * 64),
        ("payload", b"different"),
    ],
)
def test_receipt_read_rejects_corrupted_artifact_binding(tmp_path, field, value):
    config = manifest(tmp_path)
    initialize_store(config)
    store = ReportStore(config)
    result = execute(store, wire_for(config))
    # 故意越过不可变触发器，验证读回也不盲目信任磁盘上的伪回执/产物。
    with store.connection() as connection:
        connection.execute("DROP TRIGGER artifact_no_update")
        connection.execute(f"UPDATE artifacts SET {field}=?", (value,))  # noqa: S608 - 固定参数集合
    with pytest.raises(ReportStoreError):
        store.lookup(result["receipt"]["call_id"], "c" * 64)


def test_noncanonical_principal_cannot_alias_another_effect(tmp_path):
    config = manifest(tmp_path)
    normal = wire_for(config, principal="\u00e9")
    alias = wire_for(config, principal="e\u0301", intent=normal.intent)
    assert normal.effect_key == alias.effect_key
    with pytest.raises(ValueError, match="报告传输字节或身份不一致"):
        alias.checked_bytes()


def test_downgraded_journal_mode_refuses_runtime_connection(tmp_path):
    config = manifest(tmp_path)
    initialize_store(config)
    with sqlite3.connect(config["database_file"]) as connection:
        assert connection.execute("PRAGMA journal_mode=DELETE").fetchone()[0] == "delete"
    with pytest.raises(ReportStoreError, match="WAL"):
        ReportStore(config)
