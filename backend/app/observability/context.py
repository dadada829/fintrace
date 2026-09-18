"""请求级上下文（contextvar）。

为什么要用 contextvar 而不是全局变量：
asyncio 下每个请求是一个 Task，contextvar 天然按 Task 隔离，不会串号。
这让"日志自动带 trace_id"成为默认行为，而不是每个函数都要手动传参。

不变量：任何一次请求处理，都必须能通过 get_trace_id() 拿到 trace_id。
由 TraceIdMiddleware 保证（见 app/api/middleware/trace.py）。
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar, Token
from typing import Any

_trace_id: ContextVar[str | None] = ContextVar("fintrace_trace_id", default=None)
_bound: ContextVar[dict[str, Any] | None] = ContextVar("fintrace_bound_context", default=None)

# 这些 key 会被绑定到日志上下文里，且不允许被业务覆盖 trace_id。
RESERVED_KEYS = frozenset({"trace_id"})


def set_trace_id(trace_id: str) -> Token[str | None]:
    """设置当前上下文的 trace_id，返回重置用 token。"""
    return _trace_id.set(trace_id)


def reset_trace_id(token: Token[str | None]) -> None:
    _trace_id.reset(token)


def get_trace_id() -> str | None:
    """取当前上下文的 trace_id；不在请求上下文里时返回 None。"""
    return _trace_id.get()


def bind_context(**kwargs: Any) -> Token[dict[str, Any] | None]:
    """把业务上下文（run_id / doc_id / step_id 等）并入日志。

    与 trace_id 一样是 Task 隔离的，退出作用域自动恢复。
    trace_id 是保留字段，传入会被忽略，避免与中间件设置的值冲突。
    """
    payload = {k: v for k, v in kwargs.items() if k not in RESERVED_KEYS and v is not None}
    current = _bound.get() or {}
    return _bound.set({**current, **payload})


def reset_context(token: Token[dict[str, Any] | None]) -> None:
    _bound.reset(token)


def get_bound_context() -> dict[str, Any]:
    """取当前绑定的业务上下文字典（副本）。"""
    return dict(_bound.get() or {})


@contextmanager
def log_context(**kwargs: Any) -> Iterator[None]:
    """with 块内临时附加日志上下文。"""
    token = bind_context(**kwargs)
    try:
        yield
    finally:
        reset_context(token)


def current_context() -> dict[str, Any]:
    """trace_id + 业务上下文的合并快照，供日志格式化器使用。"""
    ctx: dict[str, Any] = dict(_bound.get() or {})
    trace_id = _trace_id.get()
    if trace_id is not None:
        ctx["trace_id"] = trace_id
    return ctx
