"""结构化日志测试。

重点验证三件事，它们决定了日志是否真的可用：
1. 每条日志自动带 trace_id（不需要业务代码手写）
2. 日志里的敏感信息被脱敏（否则日志本身就是泄露面）
3. 输出是**单行** JSON（多行会把日志采集器切断，一行变多行）

第 3 点容易被忽略但很致命：带换行的 message 或 traceback 会让
filebeat/fluentd 把一条日志拆成多条，trace_id 只出现在第一条上。
"""

from __future__ import annotations

import json
import logging

from app.observability.context import (
    bind_context,
    log_context,
    reset_context,
    reset_trace_id,
    set_trace_id,
)
from app.observability.logging import (
    ConsoleFormatter,
    ContextFilter,
    JsonFormatter,
    build_formatter,
)


def _record(
    message: str,
    *,
    level: int = logging.INFO,
    extra: dict[str, object] | None = None,
    exc_info: object = None,
) -> logging.LogRecord:
    record = logging.LogRecord(
        name="fintrace.test",
        level=level,
        pathname=__file__,
        lineno=1,
        msg=message,
        args=(),
        exc_info=exc_info,  # type: ignore[arg-type]
    )
    for key, value in (extra or {}).items():
        setattr(record, key, value)
    return record


class TestJsonFormatter:
    def test_produces_single_line_valid_json(self):
        formatter = JsonFormatter()
        token = set_trace_id("trace-abc")
        try:
            out = formatter.format(_record("hello"))
        finally:
            reset_trace_id(token)

        assert "\n" not in out, "JSON 日志必须是单行，否则采集器会把一条拆成多条"
        payload = json.loads(out)
        assert payload["message"] == "hello"
        assert payload["level"] == "INFO"
        assert payload["logger"] == "fintrace.test"
        assert payload["trace_id"] == "trace-abc"
        assert payload["ts"].endswith("Z")

    def test_trace_id_key_always_present_even_outside_request(self):
        """不在请求上下文时 trace_id 也要存在（值为 null）。

        保持字段恒在能让日志系统的 schema 稳定，避免查询时报"字段不存在"。
        """
        payload = json.loads(JsonFormatter().format(_record("startup")))
        assert "trace_id" in payload
        assert payload["trace_id"] is None

    def test_extra_fields_are_included(self):
        formatter = JsonFormatter()
        out = formatter.format(_record("req", extra={"http_status": 200, "duration_ms": 12.5}))
        payload = json.loads(out)
        assert payload["http_status"] == 200
        assert payload["duration_ms"] == 12.5

    def test_none_valued_extras_are_dropped_but_trace_id_kept(self):
        formatter = JsonFormatter()
        payload = json.loads(formatter.format(_record("x", extra={"noise": None})))
        assert "noise" not in payload
        assert "trace_id" in payload

    def test_redacts_secrets_in_message(self):
        payload = json.loads(
            JsonFormatter().format(_record("connect postgresql://u:i7secret@h/db failed"))
        )
        assert "i7secret" not in payload["message"]
        assert "h/db" in payload["message"]

    def test_redacts_secret_keys_in_extras(self):
        payload = json.loads(
            JsonFormatter().format(_record("cfg", extra={"llm_api_key": "sk-fixtureA1b2C3d4E5f6"}))
        )
        assert payload["llm_api_key"] == "[REDACTED]"

    def test_exception_traceback_is_single_line_and_redacted(self):
        """异常也要压成单行，且堆栈里的密钥同样要盖掉。

        堆栈是最容易漏的一处：DSN 经常出现在 SQLAlchemy 的报错信息里。
        """
        try:
            raise ValueError("connect to postgresql://u:topsecret@db.internal/x failed")
        except ValueError:
            import sys

            record = _record("boom", level=logging.ERROR, exc_info=sys.exc_info())

        out = JsonFormatter().format(record)
        assert "\n" not in out
        payload = json.loads(out)
        assert "exception" in payload
        assert "topsecret" not in payload["exception"]
        assert "ValueError" in payload["exception"]


class TestContextFilter:
    def test_injects_trace_id_from_contextvar(self):
        token = set_trace_id("ctx-trace-1")
        try:
            record = _record("no trace here")
            ContextFilter().filter(record)
        finally:
            reset_trace_id(token)
        assert record.trace_id == "ctx-trace-1"

    def test_overrides_forged_trace_id(self):
        """调用方用 extra 伪造 trace_id 时必须被覆盖。

        日志串号比缺字段更糟：会把两条无关的链路混在一起，
        排障时得出完全错误的结论。
        """
        token = set_trace_id("real-trace")
        try:
            record = _record("forged", extra={"trace_id": "fake-trace"})
            ContextFilter().filter(record)
        finally:
            reset_trace_id(token)
        assert record.trace_id == "real-trace"

    def test_injects_bound_business_context(self):
        token = bind_context(run_id="run_1", doc_id="doc_9")
        try:
            record = _record("with context")
            ContextFilter().filter(record)
        finally:
            reset_context(token)
        assert record.run_id == "run_1"
        assert record.doc_id == "doc_9"

    def test_extra_wins_over_bound_context_for_same_key(self):
        """显式 extra 优先于绑定的上下文（更具体的描述胜过环境默认值）。"""
        token = bind_context(step="bound")
        try:
            record = _record("x", extra={"step": "explicit"})
            ContextFilter().filter(record)
        finally:
            reset_context(token)
        assert record.step == "explicit"

    def test_log_context_is_scoped(self):
        with log_context(run_id="scoped"):
            record_inside = _record("inside")
            ContextFilter().filter(record_inside)

        record_outside = _record("outside")
        ContextFilter().filter(record_outside)

        assert record_inside.run_id == "scoped"
        assert not hasattr(record_outside, "run_id")


class TestConsoleFormatter:
    def test_contains_trace_and_is_redacted(self):
        token = set_trace_id("console-trace")
        try:
            out = ConsoleFormatter().format(
                _record("q", extra={"api_key": "sk-fixtureA1b2C3d4E5f6"})
            )
        finally:
            reset_trace_id(token)
        assert "console-trace" in out
        assert "sk-fixtureA1b2C3d4E5f6" not in out


def test_build_formatter_rejects_unknown_format():
    import pytest

    with pytest.raises(ValueError, match="未知的日志格式"):
        build_formatter("xml")
