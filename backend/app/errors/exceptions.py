"""应用异常体系。

设计意图：业务代码只需要 `raise RunNotFound(run_id=..., details={...})`，
HTTP 状态码、错误码、对外文案、日志级别全部由异常类自己声明。这样"抛错误码"
就是零决策行为，而不是每个路由都要想一遍该返回什么。

三层结构：
  AppError                所有可预期错误的基类（会被异常处理器转成信封响应）
   ├── SystemError-ish     参数/配置/权限类（由 SYS_* 承载）—— 用 AppError 直出
   ├── InfraError          基础设施类，带 `retryable` 语义
   └── 业务错误（P1+ 按模块扩展）

约定：details 只放结构化、已脱敏的补充信息；对外的 message 不含内部实现细节
（堆栈、SQL、文件路径），这些只进日志。
"""

from __future__ import annotations

from typing import Any, ClassVar

from app.errors.codes import ErrorCode, default_message, http_status_for


class AppError(Exception):
    """所有可预期错误的基类。

    类属性 code / http_status 由子类声明；实例可以覆盖（少数需要动态决定
    状态码的场景，例如同一异常在不同上下文返回不同码）。
    """

    code: ClassVar[ErrorCode] = ErrorCode.INTERNAL_ERROR
    http_status: ClassVar[int | None] = None
    retryable: ClassVar[bool] = False

    def __init__(
        self,
        message: str | None = None,
        *,
        details: dict[str, Any] | None = None,
        code: ErrorCode | None = None,
        http_status: int | None = None,
    ) -> None:
        self.error_code: ErrorCode = code or self.code
        self.message: str = message or default_message(self.error_code)
        self.details: dict[str, Any] = dict(details or {})
        self.http_status_value: int = (
            http_status
            if http_status is not None
            else (self.http_status or http_status_for(self.error_code))
        )
        super().__init__(self.message)

    def __str__(self) -> str:
        return f"[{self.error_code}] {self.message}"

    def to_public_dict(self) -> dict[str, Any]:
        """对外的错误描述。details 由调用方决定是否暴露（默认暴露，已脱敏）。"""
        payload: dict[str, Any] = {
            "code": str(self.error_code),
            "message": self.message,
        }
        if self.details:
            payload["details"] = self.details
        return payload


# ---------------------------------------------------------------------------
# 系统级
# ---------------------------------------------------------------------------
class ValidationError(AppError):
    code = ErrorCode.VALIDATION_ERROR


class NotFoundError(AppError):
    code = ErrorCode.NOT_FOUND


class UnauthorizedError(AppError):
    code = ErrorCode.UNAUTHORIZED


class ForbiddenError(AppError):
    code = ErrorCode.FORBIDDEN


class RateLimitedError(AppError):
    code = ErrorCode.RATE_LIMITED
    retryable = True


class ConfigError(AppError):
    """配置缺失或非法。进程启动阶段就会抛，属于 fail-fast 的一部分。"""

    code = ErrorCode.CONFIG_ERROR


class InternalInvariantError(AppError):
    """内部不变量被破坏——代码路径组合出了一个"不该存在"的状态。

    与 `ValidationError` 的分界：调用方改输入修不好，只能后端改代码，所以走
    `SYS_1000` 且**不可重试**（重试一百次也是同一个坏状态）。

    为什么需要这个类而不是裸 `ValueError`：项目对外的硬承诺是"任何接口（含
    错误）的响应体结构一致"（`{code, message, data, trace_id}`）。裸
    `ValueError` 会绕过 `app/api/middleware/errors.py` 的 AppError 处理器，
    直接落进 Starlette 的 500，响应体既不是信封、也不带 trace 头，排障时
    拿不到 trace_id。不变量类错误恰恰是最需要 trace 的那一类。
    """

    code = ErrorCode.INTERNAL_ERROR
    retryable = False


class RetrievalBudgetExhaustedError(AppError):
    """检索子预算耗尽——按 ADR-0013 显式失败，不产出可疑的 `insufficient`。

    复用 `SYS_1010`（请求处理超时）而不新增错误码：对外语义就是"这次请求
    没在预算内跑完"，调用方该重试或调大 `http.request_timeout_s`。

    为什么必须抛而不是"返回空结果"：探针空结果会被 `decide_route` 解释成
    "库里没有这个事实"，产出合法的 `insufficient` 200 —— 一次超时就伪装成了
    一次业务结论，而两者的处置完全不同（一个是加预算，一个是补数据）。
    可重试：预算耗尽多数是瞬时负载，换个时间点大概率能过。
    """

    code = ErrorCode.REQUEST_TIMEOUT
    retryable = True


class PayloadTooLargeError(AppError):
    code = ErrorCode.PAYLOAD_TOO_LARGE


class NotImplementedAppError(AppError):
    code = ErrorCode.NOT_IMPLEMENTED


# ---------------------------------------------------------------------------
# 基础设施
# ---------------------------------------------------------------------------
class InfraError(AppError):
    code = ErrorCode.INTERNAL_ERROR
    retryable = True


class DatabaseUnavailableError(InfraError):
    code = ErrorCode.DB_UNAVAILABLE


class DatabaseError(InfraError):
    code = ErrorCode.DB_ERROR
    retryable = False


class RedisUnavailableError(InfraError):
    code = ErrorCode.REDIS_UNAVAILABLE


class LLMUnavailableError(InfraError):
    code = ErrorCode.LLM_UNAVAILABLE


class LLMError(InfraError):
    """模型返回了"能连上但结果不可用"的响应（契约错误 / 坏 JSON / 缺 choices）。

    **不可重试**：必须显式写 `retryable = False`。`InfraError` 的类默认是
    `True`，而 `EmbeddingError` / `RerankError` / `DatabaseError` / `StorageError`
    四个"契约类"错误都显式覆盖成了 False——只有 `LLMError` 漏了。实测确认它
    继承到 `True`，于是"请求被拒绝 / 响应结构不对"会被调用方按"稍后重试"
    处理：重试一百次是同一个坏响应，白烧额度还把真实故障掩盖成网络抖动。
    """

    code = ErrorCode.LLM_ERROR
    retryable = False


class EmbeddingUnavailableError(InfraError):
    """向量化服务不可达/限流/超时 —— 可重试（换一个时间点大概率就好）。"""

    code = ErrorCode.EMBEDDING_UNAVAILABLE


class EmbeddingError(InfraError):
    """向量化服务返回了\"能连上但结果不可用\"的响应（维度不符、条数不匹配、JSON 缺字段）。

    刻意**不可重试**：这类失败重试一百次也是同一个结果，而向量维度写错的代价是
    静默污染检索质量（pgvector 的列有固定维度，写不进去时会报错，但\"维度对了、
    模型换错了\"是写不进去也看不出来的）。所以归类为立即失败，让调用方去查配置。
    """

    code = ErrorCode.EMBEDDING_ERROR
    retryable = False


class RerankUnavailableError(InfraError):
    """重排服务不可达/限流/超时 —— 可重试（同 EmbeddingUnavailableError 的语义）。"""

    code = ErrorCode.RERANK_UNAVAILABLE


class RerankError(InfraError):
    """重排服务返回了"能连上但结果不可用"的响应（条数不符、index 越界、JSON 缺字段）。

    不可重试：重排是"给候选集打分"，响应结构与请求对不上属于契约问题，
    重发一百次也是同一个坏响应。
    """

    code = ErrorCode.RERANK_ERROR
    retryable = False


class StorageError(InfraError):
    code = ErrorCode.STORAGE_ERROR
    retryable = False


# ---------------------------------------------------------------------------
# 文档与摄取（P1 落地时使用）
# ---------------------------------------------------------------------------
class DocumentNotFoundError(AppError):
    code = ErrorCode.DOCUMENT_NOT_FOUND


class DocumentParseError(AppError):
    code = ErrorCode.DOCUMENT_PARSE_FAILED


class DocumentTypeUnsupportedError(AppError):
    code = ErrorCode.DOCUMENT_TYPE_UNSUPPORTED


# ---------------------------------------------------------------------------
# 任务与状态机（P4 落地时使用）
# ---------------------------------------------------------------------------
class RunNotFoundError(AppError):
    code = ErrorCode.RUN_NOT_FOUND


class RunStateConflictError(AppError):
    code = ErrorCode.RUN_STATE_CONFLICT


class RunBudgetExhaustedError(AppError):
    code = ErrorCode.RUN_BUDGET_EXHAUSTED


# ---------------------------------------------------------------------------
# 治理与审批（P6 落地时使用）
# ---------------------------------------------------------------------------
class ApprovalRequiredError(AppError):
    """命中 L2/L3 工具时抛出，触发 HITL 挂起（ARCHITECTURE.md §10.4）。"""

    code = ErrorCode.APPROVAL_REQUIRED


class ApprovalDeniedError(AppError):
    code = ErrorCode.APPROVAL_DENIED
