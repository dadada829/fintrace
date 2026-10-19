"""官方 MCP stdio 传输的严格客户端适配层（ADR-0057 D3）。

首版只启动**经过审查的本地假 MCP 服务**，但协议握手、tools/list、tools/call、
断连和消息上限必须是真实的 stdio JSON-RPC，而不是“调用一个 Python 函数”。

信任边界：

- 子进程只继承显式最小环境，不继承 `.env`、审批凭据、主库写 DSN 或签名材料；
- 服务端发起的 sampling / elicitation / roots 一律拒绝，不提供隐式模型调用、
  额外人工授权或递归工具通道；
- 传输字节上限由有界读缓冲在 JSON 解析前执行；
- 工具清单/ schema 变化时停用受影响能力，不静默接纳新工具；
- 断连后不静默重连重放：调用方必须把已发送的结果当作 unknown 处理。
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.mcp.types import ToolRegistry
from app.observability.redaction import redact_text

PROTOCOL_VERSION = "2025-11-25"
MAX_STDERR_BYTES = 65_536
_CLIENT_INFO = {"name": "fintrace-p6-gateway", "version": "1.0"}
_ENV_ALLOWLIST = (
    "PATH",
    "SYSTEMROOT",
    "SYSTEMDRIVE",
    "WINDIR",
    "TEMP",
    "TMP",
    "PATHEXT",
    "PYTHONIOENCODING",
    "LANG",
    "LC_ALL",
)


class McpError(RuntimeError):
    """MCP 调用失败；是否已发送由具体子类说明。"""

    not_sent = False


class McpUnavailableError(McpError):
    not_sent = True


class McpProtocolError(McpError):
    """协议/结构错误；在发送后出现时按可能已执行处理。"""


class McpTimeoutError(McpError):
    """等待响应超时；请求可能已发送。"""


class McpNotSentError(McpError):
    """明确在写入/发送前失败；只有此类错误可确认未发送。"""

    not_sent = True


class McpServerError(McpError):
    """服务端返回 JSON-RPC error；请求可能已执行。"""

    def __init__(self, message: str, *, code: int | None = None, data: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.data = data


class McpRegistryMismatch(McpError):  # noqa: N818 - 保持既有协议错误名
    """远端 tools/list 与本地冻结注册表不一致：停用能力，不自动接纳。"""


@dataclass(frozen=True)
class McpCallResult:
    structured: dict[str, Any]
    content_text: str
    is_error: bool
    raw: dict[str, Any]


@dataclass
class _Pending:
    future: asyncio.Future[Any]
    sent: bool = False


@dataclass
class StdioMcpClient:
    """一个受管 stdio MCP 服务进程。调用方负责串行复用与关闭。"""

    command: list[str]
    cwd: str | None = None
    handshake_timeout_s: float = 10.0
    call_timeout_s: float = 15.0
    max_message_bytes: int = 1_048_576
    max_tools: int = 64
    max_pages: int = 8
    stderr_limit_bytes: int = MAX_STDERR_BYTES
    connect: bool = True

    _process: subprocess.Popen[bytes] | None = field(default=None, init=False)
    _reader_thread: threading.Thread | None = field(default=None, init=False)
    _stderr_thread: threading.Thread | None = field(default=None, init=False)
    _loop: asyncio.AbstractEventLoop | None = field(default=None, init=False)
    _pending: dict[int, _Pending] = field(default_factory=dict, init=False)
    _next_id: int = field(default=1, init=False)
    _write_lock: asyncio.Lock = field(default_factory=asyncio.Lock, init=False)
    _started: bool = field(default=False, init=False)
    _broken: bool = field(default=False, init=False)
    _stderr: bytearray = field(default_factory=bytearray, init=False)
    _stderr_truncated: bool = field(default=False, init=False)
    tools: list[dict[str, Any]] = field(default_factory=list, init=False)
    tools_changed: bool = field(default=False, init=False)

    async def start(self) -> None:
        if self._started:
            return
        if not self.command:
            raise McpUnavailableError("MCP 命令为空")
        argv = list(self.command)
        if argv[0] in {"python", "python3"}:
            argv[0] = sys.executable
        backend_dir = str(Path(__file__).resolve().parents[2])  # noqa: ASYNC240 - 启动边界
        env = self._minimal_env(backend_dir)
        try:
            # 这里刻意使用标准库 subprocess 而不是 asyncio.create_subprocess_exec：
            # Windows 的 Proactor 事件循环会用命名管道实现 stdio，受限桌面/沙箱
            # 下可能直接 PermissionError；标准库匿名管道在同样环境可用。读写由
            # 独立线程完成，协议仍是真正的换行分隔 JSON-RPC stdio。
            self._process = subprocess.Popen(  # noqa: ASYNC220, S603 - 命令由服务端冻结
                argv,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=self.cwd or backend_dir,
                env=env,
                bufsize=0,
            )
        except (OSError, ValueError) as exc:
            raise McpUnavailableError(f"MCP 服务启动失败：{type(exc).__name__}") from exc
        self._started = True
        self._loop = asyncio.get_running_loop()
        self._reader_thread = threading.Thread(
            target=self._read_loop, name="p6-mcp-reader", daemon=True
        )
        self._reader_thread.start()
        self._stderr_thread = threading.Thread(
            target=self._stderr_loop, name="p6-mcp-stderr", daemon=True
        )
        self._stderr_thread.start()
        try:
            await self._handshake()
        except Exception:
            # 握手失败必须回收子进程/管道，不能留下孤儿服务。
            await self.close()
            raise

    @staticmethod
    def _minimal_env(backend_dir: str) -> dict[str, str]:
        env = {key: value for key, value in os.environ.items() if key in _ENV_ALLOWLIST}
        # 仅测试装置的假服务变体开关；不继承任何 FINTRACE_* 密钥/DSN。
        env.update({key: value for key, value in os.environ.items() if key.startswith("P6_FAKE_")})
        env["PYTHONPATH"] = backend_dir
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUNBUFFERED"] = "1"
        return env

    async def _handshake(self) -> None:
        result = await self._request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": _CLIENT_INFO,
            },
            timeout_s=self.handshake_timeout_s,
        )
        if not isinstance(result, dict):
            raise McpProtocolError("initialize 结果不是对象")
        if result.get("protocolVersion") != PROTOCOL_VERSION:
            raise McpProtocolError(
                "MCP 协议版本不一致",
                # 只暴露版本字符串，不回显服务端任意内容
            )
        capabilities = result.get("capabilities")
        if not isinstance(capabilities, dict) or "tools" not in capabilities:
            raise McpProtocolError("服务端未声明 tools 能力")
        # 只协商 tools；显式拒绝其它能力（不把它们当成可用能力）。
        for forbidden in ("sampling", "elicitation", "roots"):
            if forbidden in capabilities:
                # 记录但不使用；服务器若发起请求，_read_loop 会拒绝。
                pass
        await self._notify("notifications/initialized", {})

    async def list_tools(self) -> list[dict[str, Any]]:
        collected: list[dict[str, Any]] = []
        cursor: str | None = None
        seen_cursors: set[str] = set()
        for _ in range(self.max_pages):
            params: dict[str, Any] = {}
            if cursor is not None:
                params["cursor"] = cursor
            result = await self._request("tools/list", params, timeout_s=self.handshake_timeout_s)
            if not isinstance(result, dict) or not isinstance(result.get("tools"), list):
                raise McpProtocolError("tools/list 结果结构非法")
            for item in result["tools"]:
                if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                    raise McpProtocolError("tools/list 工具项结构非法")
                if not isinstance(item.get("inputSchema"), dict):
                    raise McpProtocolError("tools/list 工具缺少 inputSchema")
                collected.append(item)
                if len(collected) > self.max_tools:
                    raise McpProtocolError("MCP 工具数超过上限")
            cursor_value = result.get("nextCursor")
            if cursor_value is None:
                self.tools = collected
                return collected
            if not isinstance(cursor_value, str) or cursor_value in seen_cursors:
                raise McpProtocolError("tools/list 分页游标非法或循环")
            seen_cursors.add(cursor_value)
            cursor = cursor_value
        raise McpProtocolError("tools/list 分页超过上限")

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any],
        *,
        request_fingerprint: str | None = None,
        call_id: str | None = None,
        timeout_s: float | None = None,
    ) -> McpCallResult:
        meta: dict[str, Any] = {}
        if request_fingerprint:
            meta["request_fingerprint"] = request_fingerprint
        if call_id:
            meta["call_id"] = call_id
        result = await self._request(
            "tools/call",
            {"name": name, "arguments": arguments, "_meta": meta},
            timeout_s=timeout_s or self.call_timeout_s,
        )
        if not isinstance(result, dict):
            raise McpProtocolError("tools/call 结果不是对象")
        is_error = bool(result.get("isError"))
        structured = result.get("structuredContent")
        content_text = _content_text(result.get("content"))
        if structured is None:
            # 兼容只返回 text content 的服务端：文本必须是 JSON 对象。
            try:
                structured = json.loads(content_text) if content_text else None
            except ValueError:
                structured = None
        if not isinstance(structured, dict):
            raise McpProtocolError("tools/call 缺少结构化结果")
        return McpCallResult(
            structured=structured,
            content_text=content_text,
            is_error=is_error,
            raw=result,
        )

    async def close(self) -> None:
        self._broken = True
        process = self._process
        if process is not None and process.poll() is None:
            with contextlib.suppress(OSError):
                process.terminate()
            try:
                await asyncio.to_thread(process.wait, 2.0)
            except subprocess.TimeoutExpired:
                with contextlib.suppress(OSError):
                    process.kill()
                with contextlib.suppress(Exception):
                    await asyncio.to_thread(process.wait, 2.0)
        streams = (process.stdin, process.stdout, process.stderr) if process is not None else ()
        for stream in streams:
            if stream is None:
                continue
            with contextlib.suppress(Exception):
                stream.close()
        for thread in (self._reader_thread, self._stderr_thread):
            if thread is not None and thread.is_alive():
                thread.join(timeout=2.0)
        self._failed(McpUnavailableError("MCP 客户端已关闭"))
        self._started = False

    def stderr_tail(self) -> str:
        text = self._stderr.decode("utf-8", errors="replace")
        if self._stderr_truncated:
            text = "[stderr truncated] " + text
        return redact_text(text)

    # ------------------------------------------------------------------
    # JSON-RPC
    # ------------------------------------------------------------------

    async def _request(self, method: str, params: dict[str, Any], *, timeout_s: float) -> Any:
        if self._broken:
            raise McpUnavailableError("MCP 连接已断开")
        request_id = self._next_id
        self._next_id += 1
        future: asyncio.Future[Any] = asyncio.get_running_loop().create_future()
        self._pending[request_id] = _Pending(future=future)
        message = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        try:
            # 写入管道也可能阻塞；超时覆盖发送和等响应的整个请求窗口。
            async with asyncio.timeout(timeout_s):
                await self._write(message)
                self._pending[request_id].sent = True
                return await future
        except TimeoutError as exc:
            await self.close()
            raise McpTimeoutError(f"MCP {method} 超时") from exc
        finally:
            self._pending.pop(request_id, None)
            if not future.done():
                future.cancel()
            elif not future.cancelled():
                # 写入阶段失败时 future 可能尚未被 await；消费关闭通知的异常，
                # 避免遗留 “Future exception was never retrieved”。
                future.exception()

    async def _notify(self, method: str, params: dict[str, Any]) -> None:
        await self._write({"jsonrpc": "2.0", "method": method, "params": params})

    async def _write(self, message: dict[str, Any]) -> None:
        process = self._process
        if process is None or process.stdin is None or process.poll() is not None:
            raise McpNotSentError("MCP 进程不可用，请求未发送")
        data = (
            json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
        )
        if len(data) > self.max_message_bytes:
            raise McpNotSentError("MCP 请求超过消息字节上限，未发送")
        async with self._write_lock:
            try:
                await asyncio.to_thread(self._write_sync, process, data)
            except (BrokenPipeError, ConnectionResetError, OSError, ValueError) as exc:
                self._broken = True
                raise McpError("MCP 写入失败，无法确认请求是否已发送") from exc

    @staticmethod
    def _write_sync(process: subprocess.Popen[bytes], data: bytes) -> None:
        stream = process.stdin
        if stream is None:  # pragma: no cover - Popen 已保证 PIPE
            raise McpNotSentError("MCP stdin 不可用，请求未发送")
        remaining = memoryview(data)
        while remaining:
            written = stream.write(remaining)
            if written is None or written <= 0:
                raise OSError("MCP 管道写入未取得进展")
            remaining = remaining[written:]
        stream.flush()

    def _read_loop(self) -> None:
        process = self._process
        if process is None or process.stdout is None:
            return
        buffer = bytearray()
        try:
            while True:
                chunk = process.stdout.read(65536)
                if not chunk:
                    break
                buffer.extend(chunk)
                while True:
                    newline = buffer.find(b"\n")
                    if newline < 0:
                        break
                    line = bytes(buffer[:newline]).strip()
                    del buffer[: newline + 1]
                    if not line:
                        continue
                    if len(line) > self.max_message_bytes:
                        self._broken = True
                        self._failed(McpProtocolError("MCP 消息超过字节上限"))
                        return
                    try:
                        message = json.loads(line)
                    except ValueError:
                        self._broken = True
                        self._failed(McpProtocolError("MCP 返回非法 JSON"))
                        return
                    if not isinstance(message, dict):
                        self._broken = True
                        self._failed(McpProtocolError("MCP 消息不是对象"))
                        return
                    self._dispatch(message)
                if len(buffer) > self.max_message_bytes:
                    self._broken = True
                    self._failed(McpProtocolError("MCP 消息超过字节上限"))
                    return
        except Exception as exc:  # noqa: BLE001 - 读线程任何异常都让在途请求失败
            self._broken = True
            self._failed(McpProtocolError(f"MCP 读循环失败：{type(exc).__name__}"))
        finally:
            self._broken = True
            self._failed(McpUnavailableError("MCP 服务已断开"))

    def _dispatch(self, message: dict[str, Any]) -> None:
        if "id" in message and ("result" in message or "error" in message):
            request_id = message.get("id")
            pending = self._pending.get(request_id) if isinstance(request_id, int) else None
            if pending is None or pending.future.done():
                return
            if "error" in message:
                error = message.get("error")
                code = error.get("code") if isinstance(error, dict) else None
                text = str(error.get("message")) if isinstance(error, dict) else "MCP 错误"
                self._settle(pending.future, McpServerError(redact_text(text), code=code))
            else:
                self._settle(pending.future, message.get("result"))
            return
        method = message.get("method")
        if isinstance(method, str):
            # 服务端发起的请求/通知：首版一律拒绝，不提供隐式模型调用/审批通道。
            if method == "notifications/tools/list_changed":
                self.tools_changed = True
                return
            if "id" in message:
                response = {
                    "jsonrpc": "2.0",
                    "id": message["id"],
                    "error": {"code": -32601, "message": "client does not support this method"},
                }
                loop = self._loop
                if loop is not None:
                    loop.call_soon_threadsafe(lambda: asyncio.ensure_future(self._write(response)))

    def _settle(self, future: asyncio.Future[Any], value: Any) -> None:
        loop = self._loop
        if loop is None:
            return

        def apply() -> None:
            if future.done():
                return
            if isinstance(value, Exception):
                future.set_exception(value)
            else:
                future.set_result(value)

        loop.call_soon_threadsafe(apply)

    def _failed(self, error: Exception) -> None:
        for pending in list(self._pending.values()):
            if not pending.future.done():
                self._settle(pending.future, error)

    def _stderr_loop(self) -> None:
        process = self._process
        if process is None or process.stderr is None:
            return
        while True:
            try:
                chunk = process.stderr.read(8192)
            except Exception:  # noqa: BLE001 - stderr 收集失败不影响协议
                return
            if not chunk:
                return
            self._stderr.extend(chunk)
            if len(self._stderr) > self.stderr_limit_bytes:
                keep = self.stderr_limit_bytes
                self._stderr = bytearray(self._stderr[-keep:])
                self._stderr_truncated = True


def _content_text(content: Any) -> str:
    if not isinstance(content, list):
        return ""
    parts: list[str] = []
    for item in content:
        if isinstance(item, dict) and item.get("type") == "text":
            text = item.get("text")
            if isinstance(text, str):
                parts.append(text)
    return "\n".join(parts)


class McpClientPool:
    """进程内单连接；启动时对照本地注册表，不一致即停用（不自动接纳新工具）。"""

    def __init__(
        self,
        *,
        registry: ToolRegistry,
        command: list[str],
        cwd: str | None = None,
        handshake_timeout_s: float = 10.0,
        call_timeout_s: float = 15.0,
        max_message_bytes: int = 1_048_576,
        max_tools: int = 64,
        max_pages: int = 8,
        stderr_limit_bytes: int = MAX_STDERR_BYTES,
        enabled: bool = True,
    ) -> None:
        self._registry = registry
        self._command = command
        self._cwd = cwd
        self._handshake_timeout_s = handshake_timeout_s
        self._call_timeout_s = call_timeout_s
        self._max_message_bytes = max_message_bytes
        self._max_tools = max_tools
        self._max_pages = max_pages
        self._stderr_limit_bytes = stderr_limit_bytes
        self._client: StdioMcpClient | None = None
        self._lock = asyncio.Lock()
        # 配置显式关闭 MCP 时也保留同一失败语义：工具不可用而不是静默放行。
        self._disabled_reason: str | None = None if enabled else "MCP 已由配置禁用"

    @property
    def disabled_reason(self) -> str | None:
        return self._disabled_reason

    async def ensure(self) -> StdioMcpClient:
        async with self._lock:
            if self._disabled_reason is not None:
                raise McpRegistryMismatch(self._disabled_reason)
            if self._client is not None and not self._client._broken:
                return self._client
            if self._client is not None:
                await self._client.close()
                self._client = None
            client = StdioMcpClient(
                command=self._command,
                cwd=self._cwd,
                handshake_timeout_s=self._handshake_timeout_s,
                call_timeout_s=self._call_timeout_s,
                max_message_bytes=self._max_message_bytes,
                max_tools=self._max_tools,
                max_pages=self._max_pages,
                stderr_limit_bytes=self._stderr_limit_bytes,
            )
            try:
                await client.start()
                advertised = await client.list_tools()
            except Exception:
                await client.close()
                raise
            problems = self._registry.compared_with(advertised)
            if problems:
                await client.close()
                self._disabled_reason = "；".join(problems[:10])
                raise McpRegistryMismatch(self._disabled_reason)
            self._client = client
            return client

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any],
        *,
        request_fingerprint: str | None = None,
        call_id: str | None = None,
    ) -> McpCallResult:
        client = await self.ensure()
        if client.tools_changed:
            # 工具清单变化先停用受影响能力，不自动接纳新工具/静默改变旧语义。
            self._disabled_reason = "MCP 服务端 tools/list 发生变化，已停用"
            await client.close()
            self._client = None
            raise McpRegistryMismatch(self._disabled_reason)
        return await client.call_tool(
            name,
            arguments,
            request_fingerprint=request_fingerprint,
            call_id=call_id,
            timeout_s=self._call_timeout_s,
        )

    async def close(self) -> None:
        async with self._lock:
            if self._client is not None:
                await self._client.close()
                self._client = None


__all__ = [
    "PROTOCOL_VERSION",
    "McpCallResult",
    "McpClientPool",
    "McpError",
    "McpNotSentError",
    "McpProtocolError",
    "McpRegistryMismatch",
    "McpServerError",
    "McpTimeoutError",
    "McpUnavailableError",
    "StdioMcpClient",
]
