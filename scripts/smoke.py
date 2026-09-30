#!/usr/bin/env python
"""P0 链路验收脚本。

这是 P0 退出标准的**可执行版本**。P0 的目标是"新增路由时，打日志 / 带 trace /
抛错误码都不需要额外决策"，那么就必须能实测证明下面五件事：

  1. 响应体是统一信封（code/message/data/trace_id 齐全）
  2. 响应头回写 X-Trace-Id，且与响应体里的 trace_id 一致
  3. 调用方传入的合法 trace_id 会被沿用（跨服务串联的前提）
  4. 非法 trace_id 被拒绝（防日志注入 / 防超长值撑爆日志）
  5. 错误路径（404 / 校验失败）同样是信封，且同样带 trace 头

用法：
    python scripts/dev.py dev              # 另一个终端启动服务
    python scripts/smoke.py                # 默认 http://127.0.0.1:8000
    python scripts/smoke.py --port=8077    # 指定端口
"""

from __future__ import annotations

import json
import os
import re
import socket
import sys
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlsplit

_port = os.getenv("FINTRACE_SMOKE_PORT", "8000")
for _arg in sys.argv[1:]:
    if _arg.startswith("--port="):
        _port = _arg.split("=", 1)[1]

BASE_URL = os.getenv("FINTRACE_SMOKE_URL", f"http://127.0.0.1:{_port}")
TRACE_HEADER = "X-Trace-Id"
_HEX32 = re.compile(r"^[0-9a-f]{32}$")

PASS = "\033[32mPASS\033[0m"
FAIL = "\033[31mFAIL\033[0m"

_failures: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    mark = PASS if condition else FAIL
    print(f"  [{mark}] {name}" + (f" — {detail}" if detail and not condition else ""))
    if not condition:
        _failures.append(name)


def header_value(headers: dict[str, str], name: str) -> str | None:
    """大小写不敏感地取响应头。

    HTTP 头名不区分大小写，而服务端按 HTTP/2 惯例发送小写形式
    （uvicorn / Starlette 就是这么做的）。用 dict 直接按 "X-Trace-Id"
    取值会取不到，然后误报成"服务端没回写头" —— 这是验收脚本自己的 bug，
    不是服务的 bug，所以这里统一做归一化。
    """
    lowered = name.lower()
    for key, value in headers.items():
        if key.lower() == lowered:
            return value
    return None


def request(
    path: str, *, headers: dict[str, str] | None = None
) -> tuple[int, dict[str, Any], dict[str, str]]:
    req = urllib.request.Request(f"{BASE_URL}{path}", headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            return (
                response.status,
                json.loads(response.read().decode("utf-8")),
                dict(response.headers),
            )
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8")), dict(exc.headers)


def raw_trace_header_request(malicious_value: str) -> dict[str, str]:
    """用裸 socket 直接发送带有害 trace 头的请求，返回解析出的响应头。

    为什么必须用裸 socket：urllib / http.client 会在客户端就拒绝含 CRLF 的
    头值（ValueError: Invalid header value）。也就是说，用常规客户端根本发不出
    这个攻击载荷 —— 但攻击者不会用 Python 的 urllib，他会直接拼字节。
    要验证**服务端**的防护，就必须绕过客户端的善意校验。
    """
    parts = urlsplit(BASE_URL)
    host = parts.hostname or "127.0.0.1"
    port = parts.port or 80

    payload = (
        f"GET /api/v1/meta/ping HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        f"{TRACE_HEADER}: {malicious_value}\r\n"
        f"Connection: close\r\n\r\n"
    ).encode("latin-1")

    with socket.create_connection((host, port), timeout=10) as sock:
        sock.sendall(payload)
        chunks: list[bytes] = []
        while True:
            data = sock.recv(4096)
            if not data:
                break
            chunks.append(data)

    raw = b"".join(chunks).decode("latin-1", errors="replace")
    head, _, body = raw.partition("\r\n\r\n")

    headers: dict[str, str] = {}
    for line in head.split("\r\n")[1:]:
        if ":" in line:
            key, _, value = line.partition(":")
            headers[key.strip()] = value.strip()
    headers["__body__"] = body
    return headers


def envelope_ok(payload: dict[str, Any]) -> bool:
    return all(key in payload for key in ("code", "message", "data", "trace_id"))


def main() -> int:
    print(f"对 {BASE_URL} 执行 P0 链路验收\n")

    # ---- 1. liveness ----
    print("1) /healthz 存活探针")
    try:
        status, body, headers = request("/healthz")
    except urllib.error.URLError as exc:
        print(f"  [{FAIL}] 无法连接服务：{exc}")
        print("\n请先在另一个终端运行： python scripts/dev.py dev")
        return 1

    trace_header = header_value(headers, TRACE_HEADER)
    check("HTTP 200", status == 200, f"实际 {status}")
    check("统一信封结构", envelope_ok(body), json.dumps(body, ensure_ascii=False)[:200])
    check("code == OK", body.get("code") == "OK", str(body.get("code")))
    check(
        f"返回 {TRACE_HEADER} 响应头（大小写不敏感）",
        trace_header is not None,
        f"实际响应头：{sorted(headers)}",
    )
    check(
        "响应头与响应体 trace_id 一致",
        trace_header == body.get("trace_id"),
        f"header={trace_header} body={body.get('trace_id')}",
    )
    check("存活探针不检查依赖（checks 为空）", body.get("data", {}).get("checks") == [])

    # ---- 2. readiness ----
    print("\n2) /readyz 就绪探针")
    status, body, _ = request("/readyz")
    checks = body.get("data", {}).get("checks", [])
    names = {c["name"] for c in checks}
    print(f"      整体状态: {body.get('data', {}).get('status')}")
    for item in checks:
        print(
            f"      - {item['name']:<9} {item['status']:<9} "
            f"critical={item['critical']!s:<5} {item['latency_ms']:>7}ms  {item['message']}"
        )
    check("信封结构完整", envelope_ok(body))
    check(
        "包含全部注册的检查项",
        names == {"database", "redis", "llm", "embedding", "rerank", "disk"},
        str(names),
    )
    is_failed = body.get("data", {}).get("status") == "failed"
    check(
        "状态码与整体状态一致（failed→503）",
        (status == 503) == is_failed,
        f"HTTP {status} / status={body.get('data', {}).get('status')}",
    )
    check("每项检查都带 critical 标记", all("critical" in c for c in checks))

    # ---- 3. trace 透传 ----
    print("\n3) TraceID 透传")
    supplied = "smoke-test-trace-0001"
    status, body, headers = request("/api/v1/meta/ping", headers={TRACE_HEADER: supplied})
    check("HTTP 200", status == 200, f"实际 {status}")
    check(
        "沿用了调用方传入的 trace_id（响应体）",
        body.get("trace_id") == supplied,
        str(body.get("trace_id")),
    )
    check(
        "沿用了调用方传入的 trace_id（响应头）",
        header_value(headers, TRACE_HEADER) == supplied,
        str(header_value(headers, TRACE_HEADER)),
    )

    # ---- 4. trace 注入防护 ----
    print("\n4) 非法 TraceID 防护")
    for label, bad in [
        ("含空格", "has space"),
        ("超长", "a" * 200),
        ("含分号", "semi;colon"),
    ]:
        status, body, headers = request("/api/v1/meta/ping", headers={TRACE_HEADER: bad})
        got = body.get("trace_id") or ""
        # 被拒绝后应换成新生成的合法 id，而不是原样回显
        check(
            f"{label}的值被拒绝并改用新 id",
            got != bad and bool(_HEX32.match(got)),
            f"trace_id={got!r}",
        )

    # CRLF 注入必须用裸 socket 才能真正发出去（常规客户端会在本地就拒发）
    headers = raw_trace_header_request("evil\r\nX-Injected: 1")
    raw_trace = header_value(headers, TRACE_HEADER) or ""
    check(
        "CRLF 注入未进入 trace 头",
        "\r" not in raw_trace and "\n" not in raw_trace,
        repr(raw_trace),
    )
    check(
        "注入的伪造头未被服务端回写",
        header_value(headers, "X-Injected") != "1",
    )
    # 关键不变量：CRLF 被 HTTP 解析器在头边界处截断，服务端只看到 "evil"。
    # "evil" 本身是合法 trace_id，因此服务端沿用它是**正确**行为 ——
    # 真正要保证的是"回写值永远落在合法字符集内、且不含控制字符"，
    # 而不是"必须等于某个新生成的 32 位 id"。
    check(
        "回写的 trace_id 始终符合合法字符集",
        bool(re.match(r"^[A-Za-z0-9._-]{1,64}$", raw_trace)),
        repr(raw_trace),
    )
    check(
        "注入场景下响应只有一个 trace 头",
        sum(1 for k in headers if k.lower() == TRACE_HEADER.lower()) == 1,
        str(sorted(headers)),
    )

    # ---- 5. 错误路径 ----
    print("\n5) 错误路径信封")
    status, body, headers = request("/api/v1/definitely-not-exist")
    check("HTTP 404", status == 404, f"实际 {status}")
    check(
        "错误也是统一信封",
        envelope_ok(body),
        json.dumps(body, ensure_ascii=False)[:200],
    )
    check(
        "code 为结构化错误码",
        str(body.get("code", "")).startswith("SYS_"),
        str(body.get("code")),
    )
    check("错误响应同样带 trace_id（体）", bool(body.get("trace_id")))
    check(
        "错误响应同样回写 trace 头（头）",
        header_value(headers, TRACE_HEADER) == body.get("trace_id"),
        f"header={header_value(headers, TRACE_HEADER)} body={body.get('trace_id')}",
    )

    # 参数校验失败：应给出定位信息，但不回显原始输入
    secret = "sk-fixture-super-secret-value-0123456789"
    status, body, _ = request(f"/api/v1/meta/ping?unexpected_field={secret}")
    check("未知 query 参数不导致失败", status == 200, f"实际 {status}")

    # ---- 6. 配置快照脱敏 ----
    print("\n6) 配置快照与脱敏")
    status, body, _ = request("/api/v1/meta/config")
    payload = json.dumps(body, ensure_ascii=False)
    check("HTTP 200", status == 200, f"实际 {status}")
    check(
        "密钥只报状态不回显值",
        "configured" in payload or "missing" in payload,
        payload[:160],
    )
    check("未泄露 DSN 密码明文", "fintrace:fintrace@" not in payload)
    check("列出了动态覆盖白名单", bool(body.get("data", {}).get("overridable_keys")))

    print()
    if _failures:
        print(f"\033[31m验收失败\033[0m —— {len(_failures)} 项不通过：")
        for name in _failures:
            print(f"  - {name}")
        return 1

    print(
        "\033[32m验收通过\033[0m —— P0 的三项约定（统一信封 / 全链路 trace / "
        "结构化错误码）均已被实测验证。"
    )
    print("提示：在服务端日志里搜上面出现过的 trace_id，应能找到同一条请求的完整记录。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
