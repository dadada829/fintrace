"""真实本地报告 MCP stdio 服务。协议输出只含元数据，不回显报告正文或凭据。"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from app.config.models import ReportExportSection
from app.mcp.client import PROTOCOL_VERSION
from app.mcp.report_store import ReportStore, initialize_store
from app.mcp.report_types import (
    MAX_WIRE_BYTES,
    ReportReceiptQuery,
    ReportWire,
    build_report_registry,
    validate_call_identity,
)
from app.mcp.types import ToolRegistry


def response(request_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def handle(
    message: dict[str, Any], store: ReportStore, registry: ToolRegistry
) -> dict[str, Any] | None:
    request_id = message.get("id")
    if request_id is None:
        return None
    if type(request_id) not in (str, int) or (
        isinstance(request_id, str) and len(request_id) > 200
    ):
        return error(None, -32600, "invalid request identity")
    method = message.get("method")
    params = message.get("params", {})
    if message.get("jsonrpc") != "2.0" or not isinstance(params, dict):
        return error(request_id, -32600, "invalid request")
    if method == "initialize":
        if params.get("protocolVersion") != PROTOCOL_VERSION:
            return error(request_id, -32602, "unsupported protocol")
        return response(
            request_id,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "fintrace-local-report", "version": "1"},
            },
        )
    if method == "ping":
        return response(request_id, {})
    if method == "tools/list":
        return response(
            request_id,
            {
                "tools": [
                    {
                        "name": spec.name,
                        "description": spec.description,
                        "inputSchema": spec.input_schema,
                        "outputSchema": spec.output_schema,
                    }
                    for spec in registry.tools()
                ]
            },
        )
    if method != "tools/call":
        return error(request_id, -32601, "method not found")
    meta = params.get("_meta", {})
    call_id, fingerprint = meta.get("call_id", ""), meta.get("request_fingerprint", "")
    validate_call_identity(call_id, fingerprint)
    if params.get("name") == "export_report":
        wire = ReportWire.model_validate(params.get("arguments"))
        output = store.execute(wire, call_id=call_id, fingerprint=fingerprint)
    elif params.get("name") == "get_tool_receipt":
        query = ReportReceiptQuery.model_validate(params.get("arguments"))
        if (
            query.deployment_id != store.manifest["deployment_id"]
            or query.storage_id != store.manifest["storage_id"]
        ):
            return error(request_id, -32602, "storage identity mismatch")
        original = store.lookup(query.call_id, query.request_fingerprint)
        body: dict[str, Any] = {
            "found": original is not None,
            "request_fingerprint": query.request_fingerprint,
        }
        if original is not None:
            body.update(
                is_error=False,
                original_result=original["result"],
                receipt=original["receipt"],
                usage=original["usage"],
            )
        output = {
            "ok": True,
            "tool": "get_tool_receipt",
            "request_fingerprint": fingerprint,
            "result": body,
            "usage": {"tokens": 0, "tool_calls": 1},
            "receipt": {"call_id": call_id, "request_fingerprint": fingerprint},
        }
    else:
        return error(request_id, -32602, "unregistered tool")
    return response(request_id, {"isError": False, "structuredContent": output, "content": []})


def serve(store: ReportStore, registry: ToolRegistry) -> None:
    while True:
        raw = sys.stdin.buffer.readline(MAX_WIRE_BYTES + 1)
        if not raw:
            return
        if len(raw) > MAX_WIRE_BYTES or not raw.endswith(b"\n"):
            return  # 截断/超限关闭连接，禁止解析或回显不完整正文。
        if not raw.strip():
            continue
        request_id: Any = None
        output: dict[str, Any] | None
        try:
            message = json.loads(raw)
            if not isinstance(message, dict):
                output = error(None, -32600, "invalid request")
            else:
                request_id = message.get("id")
                output = handle(message, store, registry)
        except Exception as exc:  # noqa: BLE001 - 只回传固定错误与类型，不写正文或异常链
            if type(request_id) not in (str, int) or (
                isinstance(request_id, str) and len(request_id) > 200
            ):
                request_id = None
            output = error(request_id, -32603, "report operation failed: " + type(exc).__name__)
        if output is not None:
            encoded = json.dumps(output, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"
            if len(encoded) > MAX_WIRE_BYTES:
                return
            sys.stdout.buffer.write(encoded)
            sys.stdout.buffer.flush()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--initialize", action="store_true", help="仅受信任部署显式初始化一次")
    args = parser.parse_args()
    try:
        manifest = ReportExportSection.model_validate(json.loads(args.manifest)).model_dump(
            mode="json"
        )
        if args.initialize:
            initialize_store(manifest)
            return 0
        serve(ReportStore(manifest), build_report_registry(manifest))
    except Exception as exc:  # noqa: BLE001 - 禁止将配置/报告正文放入终端
        sys.stderr.write("report service failed: " + type(exc).__name__ + "\n")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
