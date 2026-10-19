"""P6 MCP stdio 协议、schema 变化、断连与消息上限测试。"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app.mcp.client import (
    McpClientPool,
    McpError,
    McpNotSentError,
    McpProtocolError,
    McpRegistryMismatch,
    McpTimeoutError,
    McpUnavailableError,
    StdioMcpClient,
)
from app.mcp.types import build_default_registry


async def _client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **env: str) -> StdioMcpClient:
    journal = tmp_path / "journal.jsonl"
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(journal))
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    client = StdioMcpClient(command=["python", "-m", "app.mcp.fake_server"])
    await client.start()
    return client


async def test_real_stdio_handshake_list_and_call(tmp_path, monkeypatch) -> None:
    client = await _client(tmp_path, monkeypatch)
    try:
        tools = await client.list_tools()
        assert len(tools) == 9
        assert build_default_registry().compared_with(tools) == []
        fingerprint = "b" * 64
        result = await client.call_tool(
            "query_facts",
            {"subject": "ACME", "period": "2025", "metric": "revenue"},
            request_fingerprint=fingerprint,
            call_id="00000000-0000-0000-0000-000000000001",
        )
        assert result.is_error is False
        assert result.structured["tool"] == "query_facts"
        assert result.structured["request_fingerprint"] == fingerprint
        # 相同指纹重放返回原回执，不产生第二次假动作。
        replay = await client.call_tool(
            "query_facts",
            {"subject": "ACME", "period": "2025", "metric": "revenue"},
            request_fingerprint=fingerprint,
            call_id="00000000-0000-0000-0000-000000000001",
        )
        assert replay.structured["receipt"] == result.structured["receipt"]
        receipt = await client.call_tool(
            "get_tool_receipt",
            {"request_fingerprint": fingerprint, "call_id": "00000000-0000-0000-0000-000000000001"},
            request_fingerprint=fingerprint,
            call_id="00000000-0000-0000-0000-000000000001",
        )
        assert receipt.structured["result"]["found"] is True
        assert receipt.structured["result"]["original_result"]["subject"] == "ACME"
    finally:
        await client.close()


async def test_unknown_tool_is_error_result_and_does_not_execute(tmp_path, monkeypatch) -> None:
    client = await _client(tmp_path, monkeypatch)
    try:
        with pytest.raises(McpProtocolError, match="结构化结果"):
            await client.call_tool(
                "execute_sql_write",
                {"sql": "delete from runs"},
                request_fingerprint="c" * 64,
            )
    finally:
        await client.close()


async def test_schema_change_stops_capability(tmp_path, monkeypatch) -> None:
    client = await _client(tmp_path, monkeypatch, P6_FAKE_TOOLS_VARIANT="changed")
    try:
        registry = build_default_registry()
        advertised = await client.list_tools()
        problems = registry.compared_with(advertised)
        assert any("schema" in problem for problem in problems)
    finally:
        await client.close()


async def test_pool_rejects_changed_tool_list(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(tmp_path / "journal.jsonl"))
    monkeypatch.setenv("P6_FAKE_TOOLS_VARIANT", "extra")
    pool = McpClientPool(
        registry=build_default_registry(), command=["python", "-m", "app.mcp.fake_server"]
    )
    try:
        with pytest.raises(McpRegistryMismatch):
            await pool.ensure()
        assert pool.disabled_reason is not None
    finally:
        await pool.close()


async def test_close_then_call_is_not_sent(tmp_path, monkeypatch) -> None:
    client = await _client(tmp_path, monkeypatch)
    await client.close()
    with pytest.raises(McpUnavailableError, match="已断开"):
        await client.call_tool(
            "query_facts", {"subject": "A", "period": "2025"}, request_fingerprint="d" * 64
        )


async def test_minimal_env_does_not_inherit_application_secrets(monkeypatch) -> None:
    monkeypatch.setenv("FINTRACE_LLM_API_KEY", "sk-fixture-should-not-leak")
    monkeypatch.setenv("P6_FAKE_JOURNAL", "x")
    env = StdioMcpClient._minimal_env(str(Path.cwd()))
    assert "FINTRACE_LLM_API_KEY" not in env
    assert "P6_FAKE_JOURNAL" in env


async def test_partial_write_failure_is_not_confirmed_unsent(monkeypatch) -> None:
    """写入已开始后出现管道错误，不能释放 unknown 的效果/费用占位。"""
    from unittest.mock import Mock

    process = Mock()
    process.poll.return_value = None
    client = StdioMcpClient(command=["unused"])
    client._process = process

    def partially_written(*_args):
        raise BrokenPipeError("write may already have reached the peer")

    monkeypatch.setattr(client, "_write_sync", partially_written)
    with pytest.raises(McpError) as raised:
        await client._write({"jsonrpc": "2.0", "method": "tools/call"})
    assert not isinstance(raised.value, McpNotSentError)
    assert not raised.value.not_sent


def test_short_pipe_writes_are_completed_before_flush() -> None:
    from unittest.mock import Mock

    process = Mock()
    received = bytearray()

    def write_chunk(data):
        count = min(3, len(data))
        received.extend(data[:count])
        return count

    process.stdin.write.side_effect = write_chunk
    payload = b'{"jsonrpc":"2.0"}\n'
    StdioMcpClient._write_sync(process, payload)
    assert bytes(received) == payload
    process.stdin.flush.assert_called_once()


async def test_request_timeout_also_bounds_stdin_write(monkeypatch) -> None:
    client = StdioMcpClient(command=["unused"])

    async def blocked_write(_message):
        await asyncio.Event().wait()

    monkeypatch.setattr(client, "_write", blocked_write)
    async with asyncio.timeout(0.5):
        with pytest.raises(McpTimeoutError):
            await client._request("tools/call", {}, timeout_s=0.01)
