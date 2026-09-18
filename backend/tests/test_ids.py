"""trace_id 生成与校验测试。

此前这层只有中间件侧的间接覆盖（tests/test_trace.py 走 HTTP），这里直接测函数本身。
重点守两件容易退化的事：

1. **拒绝路径必须留痕**。静默丢弃非法 trace_id 会让"有人在探测 CRLF 注入"
   这件事在日志里不可见 —— 安全信号比丢弃本身更有价值。
2. **日志里不能出现原值**。被拒的理由恰恰可能是"它带换行"，如果原样记进日志，
   防日志注入的校验自己就变成了注入口。第 3 个用例把这一点锁死到
   "格式化后的日志仍是单行"为止。
"""

from __future__ import annotations

import json
import logging

import pytest

from app.observability.logging import ConsoleFormatter, JsonFormatter
from app.utils.ids import TRACE_ID_MAX_LEN, new_trace_id, sanitize_trace_id

LOGGER_NAME = "fintrace.ids"


def _records_for(caplog: pytest.LogCaptureFixture, event: str) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.getMessage() == event]


def _single_record(caplog: pytest.LogCaptureFixture, event: str) -> logging.LogRecord:
    records = _records_for(caplog, event)
    assert len(records) == 1, f"期望恰好 1 条 {event} 日志，实际 {len(records)} 条"
    return records[0]


class TestNewTraceId:
    def test_returns_32_hex_chars(self):
        trace_id = new_trace_id()
        assert len(trace_id) == 32
        int(trace_id, 16)  # 非十六进制会抛 ValueError

    def test_generation_is_logged_at_debug_with_the_id(self, caplog):
        """生成事件只记 debug：每个请求一次，记 info 等于把访问日志量翻倍。"""
        with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
            trace_id = new_trace_id()

        record = _single_record(caplog, "trace_id_generated")
        assert record.levelno == logging.DEBUG
        assert record.trace_id == trace_id  # 显式带上，便于复现时对齐


class TestSanitizeTraceId:
    def test_accepts_valid_value_silently(self, caplog):
        """合法值走的是正常路径，不该产生任何日志噪声。"""
        with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
            assert sanitize_trace_id("client-supplied-abc123") == "client-supplied-abc123"
            assert sanitize_trace_id("x" * TRACE_ID_MAX_LEN) == "x" * TRACE_ID_MAX_LEN

        assert caplog.records == []

    def test_missing_value_is_not_logged(self, caplog):
        """外部没带头是常态（首次调用方），记日志只会刷屏。"""
        with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
            assert sanitize_trace_id(None) is None

        assert caplog.records == []

    def test_illegal_chars_are_logged_without_the_raw_value(self, caplog):
        """CRLF 注入尝试：留痕，但原值不得进入日志。"""
        malicious = "evil\r\nfake-line: injected"
        with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
            assert sanitize_trace_id(malicious) is None

        record = _single_record(caplog, "trace_id_rejected")
        assert record.levelno == logging.WARNING
        assert record.reason == "illegal_chars"
        assert record.length == len(malicious)
        # 白名单外的字符（CR / LF / 冒号 / 空格）一律降级为 "."
        assert record.preview == "evil..fake-line..injected"
        assert "\r" not in record.preview and "\n" not in record.preview

    def test_rejection_stays_single_line_after_formatting(self, caplog):
        """把"不得换行"锁到格式化层：JSON 与 console 两种格式都必须是单行。

        只断言 preview 里没有换行是不够的 —— 真正会出事的是"格式化后多出一行"
        （采集器会把一条日志拆成两条，trace_id 只留在第一条上）。
        """
        with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
            assert sanitize_trace_id("evil\r\ninjected: 1") is None

        record = _single_record(caplog, "trace_id_rejected")
        assert "\n" not in ConsoleFormatter().format(record)
        json_line = JsonFormatter().format(record)
        assert "\n" not in json_line
        assert "\n" not in json.loads(json_line)["preview"]

    def test_too_long_value_logs_length_only(self, caplog):
        """超长值连预览都不给：否则单条日志的体积由攻击者决定。"""
        too_long = "a" * (TRACE_ID_MAX_LEN + 1)
        with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
            assert sanitize_trace_id(too_long) is None

        record = _single_record(caplog, "trace_id_rejected")
        assert record.reason == "too_long"
        assert record.length == TRACE_ID_MAX_LEN + 1
        assert not hasattr(record, "preview")

    def test_blank_value_is_logged_at_debug(self, caplog):
        """带了头但值为空白：属于调用方用法错误，值得留痕但不值得告警。"""
        with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
            assert sanitize_trace_id("   ") is None

        record = _single_record(caplog, "trace_id_rejected")
        assert record.levelno == logging.DEBUG
        assert record.reason == "blank"

    def test_length_boundary(self):
        assert sanitize_trace_id("a" * TRACE_ID_MAX_LEN) is not None
        assert sanitize_trace_id("a" * (TRACE_ID_MAX_LEN + 1)) is None

    def test_surrounding_whitespace_is_stripped(self):
        """首尾空白由我们合法化（不少客户端会加），中间的非法字符仍然拒绝。"""
        assert sanitize_trace_id("  abc123  ") == "abc123"
        assert sanitize_trace_id("  a b  ") is None
