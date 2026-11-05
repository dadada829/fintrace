"""P7 同源代理探针：Host/Origin、认证 JSON no-store、SSE 长连接/终止/断线。

不依赖 Next 或业务数据库：本地起一个受控上游，再经真实代理转发。
"""

from __future__ import annotations

import argparse
import http.client
import json
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class StubHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    wbufsize = 0

    def log_message(self, fmt: str, *args: object) -> None:
        pass

    def _chunk(self, data: bytes) -> None:
        self.wfile.write(f"{len(data):X}\r\n".encode("ascii") + data + b"\r\n")
        self.wfile.flush()

    def do_GET(self) -> None:
        if self.path == "/api/v1/json":
            payload = json.dumps(
                {
                    "host": self.headers.get("Host"),
                    "origin": self.headers.get("Origin"),
                    "authorization": bool(self.headers.get("Authorization")),
                }
            ).encode()
            self.send_response_only(200, "OK")
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if self.path == "/api/v1/sse":
            self.send_response_only(200, "OK")
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            try:
                for index in range(7):
                    self._chunk(
                        f'id: {index + 1}\nevent: tick\ndata: {{"n": {index + 1}}}\n\n'.encode()
                    )
                    time.sleep(5)
                self._chunk(b": terminal\n\n")
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                return
            return
        if self.path == "/api/v1/sse-abrupt":
            self.send_response_only(200, "OK")
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            try:
                self._chunk(b"id: 1\nevent: tick\ndata: {}\n\n")
                time.sleep(0.2)
                self._chunk(b": terminal\n\n")
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            self.close_connection = True
            return
        self.send_response_only(404, "Not Found")
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_POST = do_GET


def _wait_port(host: str, port: int, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            conn = http.client.HTTPConnection(host, port, timeout=1)
            conn.request("GET", "/__none")
            conn.getresponse().read()
            conn.close()
            return
        except OSError:
            time.sleep(0.05)
    raise SystemExit(f"端口未就绪：{host}:{port}")


def _sse_through_proxy(
    port: int, path: str, stop_after_first: bool = False
) -> tuple[float, int, bool]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    conn.request(
        "GET",
        path,
        headers={
            "Accept": "text/event-stream",
            "Authorization": "Bearer probe",
            "Origin": f"http://127.0.0.1:{port}",
        },
    )
    response = conn.getresponse()
    assert response.status == 200, response.status
    started = time.monotonic()
    events = 0
    terminal = False
    while True:
        line = response.readline()
        if not line:
            break
        text = line.decode("utf-8", "replace").strip()
        if text.startswith("event:"):
            events += 1
            if stop_after_first:
                break
        if text == ": terminal":
            terminal = True
    elapsed = time.monotonic() - started
    conn.close()
    return elapsed, events, terminal


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--upstream-port", type=int, default=9101)
    parser.add_argument("--proxy-port", type=int, default=9102)
    args = parser.parse_args()

    upstream = ThreadingHTTPServer(("127.0.0.1", args.upstream_port), StubHandler)
    upstream.daemon_threads = True
    threading.Thread(target=upstream.serve_forever, daemon=True).start()
    proxy = subprocess.Popen(
        [
            sys.executable,
            str(ROOT / "scripts/p7_same_origin_proxy.py"),
            "--listen",
            f"127.0.0.1:{args.proxy_port}",
            "--frontend",
            f"127.0.0.1:{args.upstream_port}",
            "--backend",
            f"127.0.0.1:{args.upstream_port}",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        _wait_port("127.0.0.1", args.proxy_port)
        conn = http.client.HTTPConnection("127.0.0.1", args.proxy_port, timeout=5)
        conn.request(
            "GET",
            "/api/v1/json",
            headers={
                "Authorization": "Bearer probe",
                "Origin": f"http://127.0.0.1:{args.proxy_port}",
            },
        )
        response = conn.getresponse()
        body = json.loads(response.read())
        assert body["host"] == f"127.0.0.1:{args.proxy_port}", body
        assert body["origin"] == f"http://127.0.0.1:{args.proxy_port}", body
        assert response.getheader("Cache-Control") == "no-store", response.getheaders()
        conn.close()
        print("PASS proxy JSON: Host/Origin preserved, Cache-Control no-store")

        elapsed, events, terminal = _sse_through_proxy(args.proxy_port, "/api/v1/sse")
        assert elapsed >= 30, f"SSE 被提前截断：{elapsed:.1f}s"
        assert events >= 7 and terminal, (events, terminal)
        print(f"PASS proxy SSE: {elapsed:.1f}s, events={events}, terminal={terminal}")

        elapsed, events, _ = _sse_through_proxy(
            args.proxy_port, "/api/v1/sse-abrupt", stop_after_first=True
        )
        assert events == 1, events
        print(f"PASS proxy SSE short terminal: first event in {elapsed:.2f}s, stream closed")

        # 客户端在长流中途断开：代理应释放上游连接并继续服务，不留下卡死线程。
        conn = http.client.HTTPConnection("127.0.0.1", args.proxy_port, timeout=10)
        conn.request(
            "GET",
            "/api/v1/sse",
            headers={
                "Accept": "text/event-stream",
                "Authorization": "Bearer probe",
                "Origin": f"http://127.0.0.1:{args.proxy_port}",
            },
        )
        response = conn.getresponse()
        assert response.status == 200
        # 首事件到达后保持连接，再模拟浏览器取消；不阻塞读整段，避免把探针自身等成超时。
        time.sleep(6)
        conn.close()
        time.sleep(0.2)
        check = http.client.HTTPConnection("127.0.0.1", args.proxy_port, timeout=5)
        check.request("GET", "/api/v1/json", headers={"Authorization": "Bearer probe"})
        assert check.getresponse().status == 200
        check.close()
        print("PASS proxy SSE client disconnect: proxy still serves after cancel")
    finally:
        proxy.terminate()
        try:
            proxy.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proxy.kill()
        upstream.shutdown()


if __name__ == "__main__":
    main()
