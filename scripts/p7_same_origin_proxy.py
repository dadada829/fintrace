"""P7 同源反向代理（开发/验收用，不替代生产入口）。

冻结的 F0 缺口 G-01/G-02/G-03 不能靠放宽后端 `same_origin` 解决：

- G-01：Next rewrites 改写 Host，后端看到 Origin=前端、Host=后端而拒绝写请求；
- G-02：Next headers() 不作用于外部转发响应，认证 JSON 缺 `no-store`；
- G-03：Next 外部转发默认 30s 超时会截断 SSE。

本代理保留浏览器原始 Host（因此后端 Origin==Host 仍然成立）、为认证 JSON 加
`Cache-Control: no-store`，并以无读超时的流式转发承载 SSE。后端鉴权、来源校验与
CORS/Origin 检查完全不变；代理只转发，不注入令牌、不改业务正文。

用法：

    python scripts/p7_same_origin_proxy.py \
      --listen 127.0.0.1:3000 --frontend 127.0.0.1:3001 --backend 127.0.0.1:8000

浏览器只访问 3000；`/api/v1/*` 转到 8000，其余转到 Next（3001）。
"""

from __future__ import annotations

import argparse
import http.client
import json
import sys
import urllib.parse
from collections.abc import Iterable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOP_BY_HOP = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
}
CHUNK = 64 * 1024


def _split(address: str) -> tuple[str, int]:
    parsed = urllib.parse.urlsplit(f"//{address}")
    if not parsed.hostname or parsed.port is None:
        raise SystemExit(f"地址必须为 host:port：{address!r}")
    return parsed.hostname, parsed.port


class ProxyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    wbufsize = 0  # 不缓冲 SSE/大文件分块
    server_version = "fintrace-p7-proxy"
    sys_version = ""

    frontend_host: str = "127.0.0.1"
    frontend_port: int = 3001
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000

    def log_message(self, fmt: str, *args: object) -> None:
        sys.stderr.write(f"[p7-proxy] {self.address_string()} {fmt % args}\n")

    def _read_request_body(self) -> bytes:
        if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
            chunks: list[bytes] = []
            while True:
                line = self.rfile.readline(65537)
                size = int(line.split(b";", 1)[0].strip() or b"0", 16)
                if size == 0:
                    while self.rfile.readline(65537) not in (b"\r\n", b"\n", b""):
                        pass
                    break
                chunks.append(self.rfile.read(size))
                self.rfile.read(2)
            return b"".join(chunks)
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b""

    def _upstream(self) -> tuple[str, int]:
        path = urllib.parse.urlsplit(self.path).path
        if path == "/api/v1" or path.startswith("/api/v1/"):
            return self.backend_host, self.backend_port
        return self.frontend_host, self.frontend_port

    def _response_headers(
        self, status: int, headers: Iterable[tuple[str, str]]
    ) -> list[tuple[str, str]]:
        keep: list[tuple[str, str]] = []
        content_length: str | None = None
        content_type = ""
        for key, value in headers:
            lower = key.lower()
            if lower == "content-length":
                content_length = value
            elif lower == "content-type":
                content_type = value
            if lower in HOP_BY_HOP:
                continue
            keep.append((key, value))
        # HEAD/204/304 不应伪造 chunked；其余无长度响应按 chunked 流式转发。
        if content_length is None and status not in (204, 304) and self.command != "HEAD":
            keep.append(("Transfer-Encoding", "chunked"))
        if self.headers.get("Authorization") and "application/json" in content_type.lower():
            keep = [(key, value) for key, value in keep if key.lower() != "cache-control"]
            keep.append(("Cache-Control", "no-store"))
            if not any(key.lower() == "vary" for key, _ in keep):
                keep.append(("Vary", "Authorization"))
        keep.append(("Connection", "close"))
        return keep

    def _proxy(self) -> None:
        body = self._read_request_body()
        upstream_host, upstream_port = self._upstream()
        conn = http.client.HTTPConnection(upstream_host, upstream_port, timeout=None)
        try:
            conn.putrequest(self.command, self.path, skip_host=True, skip_accept_encoding=True)
            original_host = (
                self.headers.get("Host")
                or f"{self.server.server_address[0]}:{self.server.server_address[1]}"
            )
            conn.putheader("Host", original_host)
            for key, value in self.headers.items():
                lower = key.lower()
                if lower in HOP_BY_HOP or lower in {"host", "expect"}:
                    continue
                conn.putheader(key, value)
            conn.endheaders(body or None)
            response = conn.getresponse()
            headers = self._response_headers(response.status, response.getheaders())
            self.send_response_only(response.status, response.reason)
            for key, value in headers:
                self.send_header(key, value)
            self.end_headers()
            self.close_connection = True
            if self.command == "HEAD" or response.status in (204, 304):
                return
            chunked = any(
                key.lower() == "transfer-encoding" and "chunked" in value.lower()
                for key, value in headers
            )
            length_header = next(
                (value for key, value in headers if key.lower() == "content-length"),
                None,
            )
            remaining = int(length_header) if length_header is not None else None
            while True:
                if remaining is not None:
                    if remaining <= 0:
                        break
                    data = response.read(min(CHUNK, remaining))
                    remaining -= len(data)
                else:
                    # SSE and Next streaming responses can remain open between small writes.
                    data = response.read1(CHUNK)
                if not data:
                    break
                if chunked:
                    self.wfile.write(f"{len(data):X}\r\n".encode("ascii"))
                    self.wfile.write(data)
                    self.wfile.write(b"\r\n")
                else:
                    self.wfile.write(data)
                self.wfile.flush()
            if chunked:
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            # 浏览器取消/断线：关闭上游连接即可；不把半截响应当成功。
            self.close_connection = True
        except (http.client.HTTPException, OSError) as exc:
            self.log_error("upstream failed: %s", exc)
            if not self.wfile.closed:
                try:
                    self.send_response_only(502, "Bad Gateway")
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    payload = json.dumps(
                        {"code": "SYS_1000", "message": "同源代理无法连接上游"}
                    ).encode()
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                except OSError:
                    pass
        finally:
            conn.close()

    do_GET = _proxy
    do_POST = _proxy
    do_PUT = _proxy
    do_PATCH = _proxy
    do_DELETE = _proxy
    do_HEAD = _proxy
    do_OPTIONS = _proxy


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--listen", default="127.0.0.1:3000")
    parser.add_argument("--frontend", default="127.0.0.1:3001")
    parser.add_argument("--backend", default="127.0.0.1:8000")
    args = parser.parse_args()
    listen_host, listen_port = _split(args.listen)
    frontend_host, frontend_port = _split(args.frontend)
    backend_host, backend_port = _split(args.backend)
    ProxyHandler.frontend_host = frontend_host
    ProxyHandler.frontend_port = frontend_port
    ProxyHandler.backend_host = backend_host
    ProxyHandler.backend_port = backend_port
    server = ThreadingHTTPServer((listen_host, listen_port), ProxyHandler)
    server.daemon_threads = True
    print(
        f"p7 same-origin proxy http://{listen_host}:{listen_port} "
        f"-> frontend {frontend_host}:{frontend_port}, backend {backend_host}:{backend_port}",
        flush=True,
    )
    server.serve_forever()


if __name__ == "__main__":
    main()
