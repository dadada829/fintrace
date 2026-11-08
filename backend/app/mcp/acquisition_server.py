"""Official report discovery MCP stdio process; only its source journal is writable."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from app.acquisition.http import SourceHTTP, source_client
from app.acquisition.service import AcquisitionToolService
from app.acquisition.source_store import SourceStore
from app.mcp.client import PROTOCOL_VERSION

MAX_WIRE_BYTES = 1_048_576


async def handle(message: dict[str, Any], service: AcquisitionToolService) -> dict[str, Any] | None:
    request_id = message.get("id")
    if request_id is None:
        return None
    if type(request_id) not in (str, int) or (
        isinstance(request_id, str) and len(request_id) > 200
    ):
        raise ValueError("invalid request identity")
    params = message.get("params", {})
    if message.get("jsonrpc") != "2.0" or not isinstance(params, dict):
        raise ValueError("invalid request")
    method = message.get("method")
    result: dict[str, Any]
    if method == "initialize":
        if params.get("protocolVersion") != PROTOCOL_VERSION:
            raise ValueError("unsupported protocol")
        result = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "fintrace-official-acquisition", "version": "1"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {
            "tools": [
                {
                    "name": spec.name,
                    "description": spec.description,
                    "inputSchema": spec.input_schema,
                    "outputSchema": spec.output_schema,
                }
                for spec in service.registry.tools()
            ]
        }
    elif method == "tools/call":
        meta = params.get("_meta", {})
        output = await service.execute(
            params.get("name", ""),
            params.get("arguments", {}),
            call_id=meta.get("call_id", ""),
            fingerprint=meta.get("request_fingerprint", ""),
        )
        result = {"isError": not output["ok"], "structuredContent": output, "content": []}
    else:
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32601, "message": "method not found"},
        }
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


async def serve(store: SourceStore) -> None:
    async with source_client() as client:
        service = AcquisitionToolService(store, SourceHTTP(store, client))
        while True:
            raw = await asyncio.to_thread(sys.stdin.buffer.readline, MAX_WIRE_BYTES + 1)
            if not raw:
                return
            if len(raw) > MAX_WIRE_BYTES or not raw.endswith(b"\n"):
                return
            if not raw.strip():
                continue
            request_id: Any = None
            try:
                message = json.loads(raw)
                if not isinstance(message, dict):
                    raise ValueError("invalid request")
                candidate_id = message.get("id")
                if type(candidate_id) in (str, int) and len(str(candidate_id)) <= 200:
                    request_id = candidate_id
                output = await handle(message, service)
            except Exception as exc:  # noqa: BLE001 - protocol boundary returns type only, never source/config content
                output = {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {
                        "code": -32603,
                        "message": "acquisition operation failed: " + type(exc).__name__,
                    },
                }
            if output is not None:
                encoded = (
                    json.dumps(output, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"
                )
                if len(encoded) > MAX_WIRE_BYTES:
                    return
                sys.stdout.buffer.write(encoded)
                sys.stdout.buffer.flush()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--initialize", action="store_true")
    parser.add_argument("--cleanup-expired", action="store_true")
    args = parser.parse_args()
    try:
        if args.initialize:
            SourceStore.initialize(args.manifest, args.sha256)
            return 0
        store = SourceStore(args.manifest, args.sha256)
        if args.cleanup_expired:

            async def cleanup() -> None:
                async with store.transfer_lock():
                    store.cleanup_expired()

            asyncio.run(cleanup())
            return 0
        asyncio.run(serve(store))
    except Exception as exc:  # noqa: BLE001 - no credentials or source content on stderr
        sys.stderr.write("acquisition service failed: " + type(exc).__name__ + "\n")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
