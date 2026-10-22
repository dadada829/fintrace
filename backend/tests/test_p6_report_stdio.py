"""独立真实 stdio 进程与 SQLite 持久终态；不调用外部服务或模型。"""

import json
import sys
import uuid
from pathlib import Path

import pytest

from app.mcp.client import McpClientPool, McpError
from app.mcp.report_store import ReportStore, initialize_store
from app.mcp.report_types import MAX_REPORT_BYTES, MAX_WIRE_BYTES, build_report_registry
from app.runs.canonical import canonical_json
from tests.test_p6_report_store import manifest, wire_for


def client_for(config):
    return McpClientPool(
        registry=build_report_registry(config),
        command=[sys.executable, "-m", "app.mcp.report_server", "--manifest", json.dumps(config)],
        max_message_bytes=MAX_WIRE_BYTES,
    )


async def test_actual_stdio_restart_recovers_reused_call_receipt(tmp_path):
    config = manifest(tmp_path)
    initialize_store(config)
    wire = wire_for(config)
    a_id, b_id = str(uuid.uuid4()), str(uuid.uuid4())
    client = client_for(config)
    try:
        a = await client.call_tool(
            "export_report",
            wire.model_dump(mode="json"),
            call_id=a_id,
            request_fingerprint="a" * 64,
        )
        b = await client.call_tool(
            "export_report",
            wire.model_dump(mode="json"),
            call_id=b_id,
            request_fingerprint="b" * 64,
        )
        assert a.structured["result"]["outcome"] == "created"
        assert b.structured["result"]["outcome"] == "reused"
        assert b.structured["receipt"]["call_id"] == b_id
    finally:
        await client.close()
    restarted = client_for(config)
    try:
        query = await restarted.call_tool(
            "get_tool_receipt",
            {
                "deployment_id": config["deployment_id"],
                "storage_id": config["storage_id"],
                "call_id": b_id,
                "request_fingerprint": "b" * 64,
            },
            call_id=str(uuid.uuid4()),
            request_fingerprint="c" * 64,
        )
        assert query.structured["result"]["original_result"] == b.structured["result"]
        assert query.structured["result"]["receipt"]["call_id"] == b_id
    finally:
        await restarted.close()


async def test_service_does_not_echo_invalid_report_body(tmp_path):
    config = manifest(tmp_path)
    initialize_store(config)
    wire = wire_for(config).model_dump(mode="json")
    marker = "PRIVATE_REPORT_BODY_MUST_NOT_ESCAPE"
    wire["body_base64"] = marker
    client = client_for(config)
    try:
        with pytest.raises(McpError) as raised:
            await client.call_tool(
                "export_report", wire, call_id=str(uuid.uuid4()), request_fingerprint="a" * 64
            )
        assert marker not in str(raised.value)
    finally:
        await client.close()


async def test_service_refuses_missing_storage_without_recreating(tmp_path):
    config = manifest(tmp_path)
    client = client_for(config)
    try:
        with pytest.raises(McpError):
            await client.ensure()
        assert not Path(config["database_file"]).exists()  # noqa: ASYNC240 - 本地失败后的单次检查
    finally:
        await client.close()


@pytest.mark.parametrize("size", [70000, MAX_REPORT_BYTES])
async def test_actual_stdio_accepts_bounded_large_report_and_readback(tmp_path, size):
    config = manifest(tmp_path)
    initialize_store(config)
    data = canonical_json({"text": "x" * (size - 11)}).encode()
    assert len(data) == size
    wire = wire_for(config, data=data)
    client = client_for(config)
    try:
        result = await client.call_tool(
            "export_report",
            wire.model_dump(mode="json"),
            call_id=str(uuid.uuid4()),
            request_fingerprint="a" * 64,
        )
        assert result.structured["result"]["outcome"] == "created"
        assert result.structured["result"]["exported_bytes"] == size
        store = ReportStore(config, readonly=True)
        assert store.read(wire.effect_key, wire.principal_id, wire.intent.report_id) == data
    finally:
        await client.close()
