"""SSE 事件构造测试。

SSE 的坑集中在"格式细节"上：data 必须是单行、多行要逐行加前缀、
事件之间用空行分隔。这里逐条验证，因为这些细节错了以后表现是
"前端偶尔收不到事件"，极难排查。
"""

from __future__ import annotations

import json

from app.observability.context import bind_context, reset_context, reset_trace_id, set_trace_id
from app.observability.sse import format_comment, format_sse


def test_basic_event_structure():
    out = format_sse("node_started", {"node": "plan_generation"}, include_context=False)
    assert out == 'event: node_started\ndata: {"node":"plan_generation"}\n\n'


def test_event_ends_with_blank_line():
    """每条事件必须以空行结束，否则接收端会一直等后续数据。"""
    assert format_sse("ping", {}, include_context=False).endswith("\n\n")


def test_data_is_single_line_json():
    """data 段必须是单行 —— 换行必须被 JSON 转义，而不是原样落到帧里。

    这里断言的是"线格式"（wire format）而不是解析后的值：解析后 value 里
    当然可以有真实换行，关键是它在传输时被转义了，否则接收端会把一行数据
    当成两条事件（或多出一个非法的字段行）。
    """
    payload = {"text": "第一行\n第二行\r\n第三行", "nested": {"a": [1, 2]}}
    out = format_sse("chunk", payload, include_context=False)

    data_lines = [line for line in out.split("\n") if line.startswith("data: ")]
    assert len(data_lines) == 1, "换行未转义，data 被拆成了多行"

    data_line = data_lines[0]
    assert "\\n" in data_line, "换行应以 JSON 转义形式出现"
    assert json.loads(data_line[len("data: ") :]) == payload


def test_injects_trace_id_by_default():
    token = set_trace_id("sse-trace-1")
    try:
        out = format_sse("approval_required", {"tool": "export_report"})
    finally:
        reset_trace_id(token)

    body = json.loads(out.split("data: ", 1)[1].strip())
    assert body["trace_id"] == "sse-trace-1"
    assert body["tool"] == "export_report"


def test_injects_bound_business_context():
    token = bind_context(run_id="run_42", step_id="s3")
    try:
        out = format_sse("state_transition", {"from": "RUNNING", "to": "WAITING_APPROVAL"})
    finally:
        reset_context(token)

    body = json.loads(out.split("data: ", 1)[1].strip())
    assert body["run_id"] == "run_42"
    assert body["step_id"] == "s3"
    assert body["to"] == "WAITING_APPROVAL"


def test_non_dict_payload_is_wrapped():
    """非 dict 的 data 要包一层，保证始终是 JSON 对象。

    否则前端解析时既要处理对象又要处理裸标量，容易漏分支。
    """
    token = set_trace_id("t")
    try:
        out = format_sse("count", [1, 2, 3])
    finally:
        reset_trace_id(token)

    body = json.loads(out.split("data: ", 1)[1].strip())
    assert body["payload"] == [1, 2, 3]
    assert body["trace_id"] == "t"


def test_optional_id_and_retry():
    """id / retry 是可选字段；顺序对 SSE 语义无影响，但 data 必须在最后。"""
    out = format_sse("evt", {"a": 1}, event_id="42", retry_ms=3000, include_context=False)

    assert "id: 42\n" in out
    assert "retry: 3000\n" in out
    assert "event: evt\n" in out
    assert out.endswith('data: {"a":1}\n\n'), "data 必须是最后一组字段并以空行结束"


def test_include_context_false_omits_trace():
    token = set_trace_id("should-not-appear")
    try:
        out = format_sse("evt", {"a": 1}, include_context=False)
    finally:
        reset_trace_id(token)
    assert "should-not-appear" not in out


def test_comment_has_no_newlines():
    """心跳注释不能含换行，否则会打断前面的事件，破坏帧边界。"""
    assert format_comment("keep\nalive\r\nnow") == ": keep alive  now\n\n"


class TestSseRedaction:
    """R-02：SSE 是与日志并列的对外出口，必须同样过脱敏。

    P4 开始推节点状态与事件帧时，帧里会带工具入参、模型返回片段、连接串；
    只要这条出口没脱敏，前面做的键名 + 值模式两层防线就都绕过了。
    """

    def test_redacts_sensitive_keys_and_values(self):
        out = format_sse(
            "tool_result",
            {
                "api_key": "sk-fixtureA1b2C3d4E5f6G7h8",
                "dsn": "postgresql+asyncpg://u:sup3rs3cret@db.internal:5432/x",
                "tool": "fetch_filing",
            },
            include_context=False,
        )
        assert "sk-fixtureA1b2C3d4E5f6G7h8" not in out
        assert "sup3rs3cret" not in out
        # 非敏感字段不能被误伤（否则 SSE 推送就失去可用性）
        assert "fetch_filing" in out
        assert "db.internal" in out

    def test_llm_usage_counters_survive(self):
        """token 计量字段必须原样送达前端（R-01 的 SSE 侧回归）。"""
        out = format_sse(
            "llm_usage",
            {"prompt_tokens": 1200, "completion_tokens": 340, "max_tokens": 4096},
            include_context=False,
        )
        assert '"prompt_tokens":1200' in out
        assert '"max_tokens":4096' in out

    def test_comment_is_redacted(self):
        out = format_comment("ping postgresql://u:sup3rs3cret@db.internal/x")
        assert "sup3rs3cret" not in out
        assert "db.internal" in out
