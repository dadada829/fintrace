"""统一错误码。

编码规则：<类别>_<段号><序号>
  SYS  系统级（框架、配置、参数）
  INF  基础设施（DB / Redis / LLM / 存储）
  DOC  文档与摄取（P1 起用）
  RUN  任务与状态机（P4 起用）
  GATE 治理与审批（P6 起用）

为什么要分段而不是一个大枚举：前端、监控、告警都需要按类别做不同处理
（INF_2xxx 该重试，SYS_1001 该让用户改输入，GATE_5xxx 该弹审批框）。
前 3 个字符就是类别，路由器不需要额外维护映射表。

新增错误码的纪律：
1. 先确认前 4 段里没有语义相同的码，不要造近义词（如同时存在 NOT_FOUND 与
   RESOURCE_MISSING）；
2. 必须同时补 _DEFAULT_MESSAGES 与 _HTTP_STATUS，否则启动即报错（见文件末尾断言）。
"""

from __future__ import annotations

from enum import StrEnum


class ErrorCode(StrEnum):
    """全系统错误码。成功用 OK，其余均为异常路径。"""

    OK = "OK"

    # --- SYS_1xxx 系统级 ---
    INTERNAL_ERROR = "SYS_1000"
    VALIDATION_ERROR = "SYS_1001"
    NOT_FOUND = "SYS_1002"
    METHOD_NOT_ALLOWED = "SYS_1003"
    UNAUTHORIZED = "SYS_1004"
    FORBIDDEN = "SYS_1005"
    RATE_LIMITED = "SYS_1006"
    CONFIG_ERROR = "SYS_1007"
    PAYLOAD_TOO_LARGE = "SYS_1008"
    NOT_IMPLEMENTED = "SYS_1009"
    REQUEST_TIMEOUT = "SYS_1010"

    # --- INF_2xxx 基础设施 ---
    DB_UNAVAILABLE = "INF_2001"
    DB_ERROR = "INF_2002"
    REDIS_UNAVAILABLE = "INF_2003"
    LLM_UNAVAILABLE = "INF_2004"
    LLM_ERROR = "INF_2005"
    STORAGE_ERROR = "INF_2006"
    # 向量化是**独立的外部依赖**（ADR-0019：云端 OpenAI 兼容 embedding 服务），
    # 不复用 LLM_* 两个码：两者的故障域不同（换供应商 / 换模型 / 限流额度各自独立），
    # 合并成一个码会让\"哪条链路挂了\"在监控上无法区分。
    EMBEDDING_UNAVAILABLE = "INF_2007"
    EMBEDDING_ERROR = "INF_2008"
    # 重排（rerank）与向量化同为检索链路的外部依赖，但是**不同的模型角色与故障域**：
    # 向量化是摄取期批量调用，重排是检索期按查询调用；限流额度、模型可用性各自独立。
    # 复用 EMBEDDING_* 会让"挂的是向量化还是重排"在监控上无法区分。
    RERANK_UNAVAILABLE = "INF_2009"
    RERANK_ERROR = "INF_2010"

    # --- DOC_3xxx 文档与摄取（P1） ---
    DOCUMENT_NOT_FOUND = "DOC_3001"
    DOCUMENT_PARSE_FAILED = "DOC_3002"
    DOCUMENT_TYPE_UNSUPPORTED = "DOC_3003"

    # --- RUN_4xxx 任务与状态机（P4） ---
    RUN_NOT_FOUND = "RUN_4001"
    RUN_STATE_CONFLICT = "RUN_4002"
    RUN_BUDGET_EXHAUSTED = "RUN_4003"

    # --- GATE_5xxx 治理与审批（P6） ---
    APPROVAL_REQUIRED = "GATE_5001"
    APPROVAL_DENIED = "GATE_5002"

    @property
    def category(self) -> str:
        """错误类别（SYS / INF / DOC / RUN / GATE），供监控与重试策略使用。"""
        return self.value.split("_", 1)[0]


_DEFAULT_MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.OK: "success",
    # SYS
    ErrorCode.INTERNAL_ERROR: "服务器内部错误",
    ErrorCode.VALIDATION_ERROR: "请求参数校验失败",
    ErrorCode.NOT_FOUND: "请求的资源不存在",
    ErrorCode.METHOD_NOT_ALLOWED: "请求方法不被允许",
    ErrorCode.UNAUTHORIZED: "未认证或凭证无效",
    ErrorCode.FORBIDDEN: "无权限执行该操作",
    ErrorCode.RATE_LIMITED: "请求过于频繁，请稍后重试",
    ErrorCode.CONFIG_ERROR: "配置错误或缺失",
    ErrorCode.PAYLOAD_TOO_LARGE: "请求体超出大小限制",
    ErrorCode.NOT_IMPLEMENTED: "功能尚未实现",
    ErrorCode.REQUEST_TIMEOUT: "请求处理超时",
    # INF
    ErrorCode.DB_UNAVAILABLE: "数据库不可用",
    ErrorCode.DB_ERROR: "数据库操作失败",
    ErrorCode.REDIS_UNAVAILABLE: "缓存/消息组件不可用",
    ErrorCode.LLM_UNAVAILABLE: "模型服务不可用",
    ErrorCode.LLM_ERROR: "模型调用失败",
    ErrorCode.STORAGE_ERROR: "存储操作失败",
    ErrorCode.EMBEDDING_UNAVAILABLE: "向量化服务不可用",
    ErrorCode.EMBEDDING_ERROR: "向量化调用失败",
    ErrorCode.RERANK_UNAVAILABLE: "重排服务不可用",
    ErrorCode.RERANK_ERROR: "重排调用失败",
    # DOC
    ErrorCode.DOCUMENT_NOT_FOUND: "文档不存在",
    ErrorCode.DOCUMENT_PARSE_FAILED: "文档解析失败",
    ErrorCode.DOCUMENT_TYPE_UNSUPPORTED: "不支持的文档类型",
    # RUN
    ErrorCode.RUN_NOT_FOUND: "任务不存在",
    ErrorCode.RUN_STATE_CONFLICT: "任务当前状态不允许该操作",
    ErrorCode.RUN_BUDGET_EXHAUSTED: "任务预算已耗尽",
    # GATE
    ErrorCode.APPROVAL_REQUIRED: "该操作需要人工审批",
    ErrorCode.APPROVAL_DENIED: "该操作已被人工拒绝",
}

_HTTP_STATUS: dict[ErrorCode, int] = {
    ErrorCode.OK: 200,
    # SYS
    ErrorCode.INTERNAL_ERROR: 500,
    ErrorCode.VALIDATION_ERROR: 422,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.METHOD_NOT_ALLOWED: 405,
    ErrorCode.UNAUTHORIZED: 401,
    ErrorCode.FORBIDDEN: 403,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.CONFIG_ERROR: 500,
    ErrorCode.PAYLOAD_TOO_LARGE: 413,
    ErrorCode.NOT_IMPLEMENTED: 501,
    # 504 而不是 408：超时的是**服务端处理**，不是调用方没发数据
    ErrorCode.REQUEST_TIMEOUT: 504,
    # INF —— 一律 503：调用方语义是"稍后重试"，不是"你请求错了"
    ErrorCode.DB_UNAVAILABLE: 503,
    ErrorCode.DB_ERROR: 500,
    ErrorCode.REDIS_UNAVAILABLE: 503,
    ErrorCode.LLM_UNAVAILABLE: 503,
    ErrorCode.LLM_ERROR: 502,
    ErrorCode.STORAGE_ERROR: 500,
    ErrorCode.EMBEDDING_UNAVAILABLE: 503,
    ErrorCode.EMBEDDING_ERROR: 502,
    ErrorCode.RERANK_UNAVAILABLE: 503,
    ErrorCode.RERANK_ERROR: 502,
    # DOC
    ErrorCode.DOCUMENT_NOT_FOUND: 404,
    ErrorCode.DOCUMENT_PARSE_FAILED: 422,
    ErrorCode.DOCUMENT_TYPE_UNSUPPORTED: 415,
    # RUN
    ErrorCode.RUN_NOT_FOUND: 404,
    ErrorCode.RUN_STATE_CONFLICT: 409,
    ErrorCode.RUN_BUDGET_EXHAUSTED: 409,
    # GATE
    ErrorCode.APPROVAL_REQUIRED: 409,
    ErrorCode.APPROVAL_DENIED: 403,
}


def default_message(code: ErrorCode) -> str:
    return _DEFAULT_MESSAGES[code]


def http_status_for(code: ErrorCode) -> int:
    return _HTTP_STATUS[code]


# 启动期自检：错误码、默认文案、HTTP 状态必须三表齐全。
# 放在模块导入时执行，漏配的错误码会在进程启动的第一秒就暴露，
# 而不是等到线上某个分支被触发时才 500。
_missing_messages = [c for c in ErrorCode if c not in _DEFAULT_MESSAGES]
_missing_status = [c for c in ErrorCode if c not in _HTTP_STATUS]
if _missing_messages or _missing_status:  # pragma: no cover - 配置错误
    raise RuntimeError(
        f"错误码表不完整：缺少默认文案 {_missing_messages}，缺少 HTTP 状态 {_missing_status}"
    )
