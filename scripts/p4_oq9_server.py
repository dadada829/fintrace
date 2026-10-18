"""独立持久 HTTP 假供应商；worker 被强制终止时，本服务与回执文件继续运行。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from app.runs.canonical import canonical_json


def serve(port_file: Path, receipts_file: Path) -> None:
    lock = threading.Lock()
    receipts = {}
    if port_file.exists() or receipts_file.exists():
        raise FileExistsError("供应商证据路径已存在")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_POST(self):
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1048576:
                self.send_error(413)
                return
            body = json.loads(self.rfile.read(size))
            call_id = self.headers.get("X-Trace-Id")
            lookup_for = None
            if self.path == "/v1/embeddings":
                payload = {
                    "data": [
                        {"index": index, "embedding": [1.0] + [0.0] * 1023}
                        for index, _ in enumerate(body["input"])
                    ],
                    "usage": {"prompt_tokens": 2 * len(body["input"])},
                }
            elif self.path == "/v1/rerank":
                payload = {
                    "results": [
                        {"index": index, "relevance_score": 0.7}
                        for index, _ in enumerate(body["documents"])
                    ],
                    "meta": {
                        "tokens": {
                            "input_tokens": 4 * len(body["documents"]),
                            "output_tokens": len(body["documents"]),
                        }
                    },
                }
            elif self.path == "/v1/receipts":
                lookup_for = body["input"][0]
                with lock:
                    receipt = receipts.get(lookup_for)
                payload = {"usage": {"prompt_tokens": 0}, "receipt": receipt}
            else:
                self.send_error(404)
                return
            record = {
                "call_id": call_id,
                "path": self.path,
                "lookup_for": lookup_for,
                "request_hash": hashlib.sha256(canonical_json(body).encode()).hexdigest(),
                "response": {"status_code": 200, "payload": payload},
            }
            with lock:
                with receipts_file.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                if call_id:
                    receipts[call_id] = {
                        key: record[key] for key in ("call_id", "request_hash", "response")
                    }
            if (
                self.path == "/v1/embeddings"
                and self.headers.get("Authorization") == "Bearer fixture-drop-response"
            ):
                self.connection.shutdown(socket.SHUT_RDWR)
                self.connection.close()
                return
            encoded = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port_file.write_text(json.dumps({"port": server.server_address[1]}), encoding="utf-8")
    server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port-file", type=Path, required=True)
    parser.add_argument("--receipts", type=Path, required=True)
    args = parser.parse_args()
    serve(args.port_file, args.receipts)
