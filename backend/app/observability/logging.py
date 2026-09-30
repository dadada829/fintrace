"""结构化日志。

设计目标：让"打日志"成为零决策行为——业务代码只写 get_logger(__name__).info(...)，
trace_id、时间戳、脱敏、JSON 结构全部由格式化器自动补齐。

关键取舍：
- 不引入 python-json-logger 等依赖，自己写格式化器。原因是脱敏必须在
  "序列化之前、结构还在"的时机做（整条 payload 一起过 redact_mapping），
  第三方库的 formatter 很难插进这个时机。
- uvicorn 的 access log 被关闭，改由 TraceIdMiddleware 输出结构化访问日志，
  这样访问日志也天然带 trace_id 与实际耗时。
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

from app.observability.context import current_context, get_trace_id
from app.observability.redaction import redact_mapping, redact_text

# LogRecord 的内置属性，不属于业务附加字段
_STANDARD_ATTRS = frozenset(
    {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "message",
        "module",
        "msecs",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "stacklevel",
        "taskName",
        "thread",
        "threadName",
    }
)

# 这些第三方 logger 在本地开发时噪声过大，统一压到 WARNING
_NOISY_LOGGERS = (
    "uvicorn.access",
    "sqlalchemy.engine.Engine",
    "httpx",
    "httpcore",
    "asyncio",
    "redis.asyncio",
)


def _iso_now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class ContextFilter(logging.Filter):
    """把 contextvar 里的 trace_id 与业务上下文注入 LogRecord。

    trace_id 强制覆盖：即使调用方用 extra={"trace_id": ...} 伪造，也以
    上下文为准。否则日志会串号，这比缺字段更糟。
    """

    def filter(self, record: logging.LogRecord) -> bool:
        ctx = current_context()
        trace_id = ctx.pop("trace_id", None)
        if trace_id is None:
            trace_id = get_trace_id()
        if trace_id is not None:
            record.trace_id = trace_id
        for key, value in ctx.items():
            record.__dict__.setdefault(key, value)
        return True


class JsonFormatter(logging.Formatter):
    """单行 JSON。字段顺序稳定，便于日志系统解析。

    格式化器自己会兜底读取 contextvar，而不是完全依赖 ContextFilter 已挂载。
    原因：格式化器可能在别处被单独使用（测试、离线脚本、临时 handler），
    如果脱掉 filter 就丢 trace_id，会得到"部分日志有 trace、部分没有"的
    碎片化结果 —— 比完全没有更误导人。
    """

    def format(self, record: logging.LogRecord) -> str:
        trace_id = getattr(record, "trace_id", None) or get_trace_id()

        payload: dict[str, Any] = {
            "ts": _iso_now(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "trace_id": trace_id,
        }

        # 绑定的业务上下文（run_id / doc_id ...）。显式 extra 优先于上下文。
        for key, value in current_context().items():
            if key not in payload and not hasattr(record, key):
                payload[key] = value

        for key, value in record.__dict__.items():
            if key in _STANDARD_ATTRS or key in payload or key.startswith("_"):
                continue
            payload[key] = value

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        if record.stack_info:
            payload["stack"] = redact_text(self.formatStack(record.stack_info))

        payload = redact_mapping(payload)
        # trace_id 即使为空也保留，保证日志 schema 稳定；其余空值丢弃以免刷屏
        cleaned = {
            key: value for key, value in payload.items() if value is not None or key == "trace_id"
        }
        return json.dumps(cleaned, ensure_ascii=False, default=str)


class ConsoleFormatter(logging.Formatter):
    """本地开发用的人类可读格式，但仍然带 trace_id。"""

    def format(self, record: logging.LogRecord) -> str:
        trace_id = getattr(record, "trace_id", None) or get_trace_id() or "-"
        context = current_context()
        context.pop("trace_id", None)

        base = (
            f"{_iso_now()} {record.levelname:<7} "
            f"{record.name} [trace={trace_id}] {record.getMessage()}"
        )
        extras: dict[str, Any] = {
            key: value for key, value in context.items() if not hasattr(record, key)
        }
        extras.update(
            {
                key: value
                for key, value in record.__dict__.items()
                if key not in _STANDARD_ATTRS
                and key not in {"trace_id", "message", "ts"}
                and not key.startswith("_")
            }
        )
        if extras:
            extras = redact_mapping(extras)
            base += " " + " ".join(f"{k}={v!r}" for k, v in extras.items())
        if record.exc_info:
            base += "\n" + self.formatException(record.exc_info)
        return redact_text(base)


_FORMATTERS: dict[str, type[logging.Formatter]] = {
    "json": JsonFormatter,
    "console": ConsoleFormatter,
}


def build_formatter(fmt: str) -> logging.Formatter:
    formatter_cls = _FORMATTERS.get(fmt)
    if formatter_cls is None:
        raise ValueError(f"未知的日志格式: {fmt!r}，可选 {sorted(_FORMATTERS)}")
    return formatter_cls()


def setup_logging(*, level: str = "INFO", fmt: str = "json") -> None:
    """配置根 logger。可重复调用（测试与热重载场景）。"""
    formatter = build_formatter(fmt)
    handler = logging.StreamHandler(stream=sys.stdout)
    handler.setFormatter(formatter)
    handler.addFilter(ContextFilter())

    root = logging.getLogger()
    for existing in list(root.handlers):
        root.removeHandler(existing)
    root.addHandler(handler)
    root.setLevel(level.upper())

    # uvicorn 自带的 handler 会让日志格式不一致，这里统一交还给根 logger
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = True

    for name in _NOISY_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """业务代码获取 logger 的唯一入口。"""
    return logging.getLogger(name)
