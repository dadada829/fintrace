"""SSE（Server-Sent Events）事件构造。

为什么要单独一层：LangGraph 的节点状态、审批请求、进度上报都要推给前端，
如果每个地方各自拼字符串，必然出现"有的带 trace_id、有的不带"的不一致。
所有事件统一经过 here，保证 trace_id 自动注入（不变量：前端拿到的任何事件
都能反查到后端全链路日志）。

规范要点（RFC 8895 / WHATWG SSE）：
- 每条事件以空行结束
- data 中不允许出现裸换行，必须逐行加 "data: " 前缀
  这里用单行 JSON 规避，从根上避免多行问题

出口必须脱敏：SSE 与日志、错误响应一样是"数据离开进程"的通道。P4 开始推
节点状态与事件帧时，帧里会带工具入参、模型返回片段、连接串片段 —— 只要有一条
路径没脱敏，前面做的两层脱敏（键名 + 值模式）就都白费。因此**所有**构造出的
帧都在这里过一遍 redact_value，作为唯一出口。
"""

from __future__ import annotations

import json
from typing import Any

from app.observability.context import current_context, get_trace_id
from app.observability.redaction import redact_text, redact_value

SSE_MEDIA_TYPE = "text/event-stream"


def _single_line(payload: Any) -> str:
    """序列化为单行 JSON（无换行），SSE 的 data 段必须是单行安全的。"""
    return json.dumps(payload, ensure_ascii=False, default=str, separators=(",", ":"))


def format_sse(
    event: str,
    data: Any,
    *,
    event_id: str | None = None,
    retry_ms: int | None = None,
    include_context: bool = True,
) -> str:
    """构造一条 SSE 事件文本。

    include_context=True 时，会在 data 里注入 trace_id（以及已绑定的
    run_id / doc_id 等业务上下文），便于前端与后端日志对齐。
    """
    if include_context:
        ctx = current_context()
        if not ctx:
            trace_id = get_trace_id()
            if trace_id is not None:
                ctx = {"trace_id": trace_id}
        if ctx:
            # trace_id 放前面，业务字段在后：同一个 run_id 出现两次时，
            # 事件自带的业务值应覆盖上下文里的值
            data = {**ctx, **data} if isinstance(data, dict) else {**ctx, "payload": data}

    lines: list[str] = []
    if event_id is not None:
        lines.append(f"id: {event_id}")
    lines.append(f"event: {event}")
    if retry_ms is not None:
        lines.append(f"retry: {int(retry_ms)}")
    lines.append(f"data: {_single_line(redact_value(data))}")
    return "\n".join(lines) + "\n\n"


def format_comment(text: str) -> str:
    """SSE 注释行（常用作心跳，防止代理断开空闲连接）。

    同样过一遍脱敏：心跳文案常由调用方拼接（如带连接串/参数的排障信息），
    出口只有一处才守得住。
    """
    safe = redact_text(text).replace("\n", " ").replace("\r", " ")
    return f": {safe}\n\n"
