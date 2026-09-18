"""统一响应信封。

不变量：任何 HTTP 响应（成功或失败）的 body 都是
    {"code": ..., "message": ..., "data": ..., "trace_id": ...}

为什么用信封而不是裸返回 payload：
1. 前端只需要一套解析逻辑，不需要为每个接口判断成功/失败结构；
2. trace_id 随响应回传，用户报障时可以直接把 trace_id 给到后端定位；
3. 错误码是结构化字符串而非 HTTP 状态码，HTTP 状态码无法表达
   "同一个 409 到底是审批待处理还是状态冲突"。

生成方式由 EnvelopeAPIRoute 自动完成（见 app/api/envelope.py），
业务路由只需 return 业务对象，不需要手写信封。
"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

from app.observability.context import get_trace_id

T = TypeVar("T")

OK_CODE = "OK"
OK_MESSAGE = "success"


class ApiResponse(BaseModel, Generic[T]):
    """统一响应信封。"""

    code: str = Field(description="错误码，成功固定为 OK")
    message: str = Field(description="人类可读的简短说明")
    data: T | None = Field(default=None, description="业务数据，失败时为 null")
    trace_id: str | None = Field(default=None, description="全链路追踪 ID，与后端日志一致")
    details: dict[str, Any] | None = Field(
        default=None, description="结构化补充信息（已脱敏），仅失败时可能出现"
    )

    @property
    def is_ok(self) -> bool:
        return self.code == OK_CODE


def ok(
    data: T | None = None,
    *,
    message: str = OK_MESSAGE,
    trace_id: str | None = None,
) -> ApiResponse[T]:
    """构造成功信封。"""
    return ApiResponse[T](
        code=OK_CODE,
        message=message,
        data=data,
        trace_id=trace_id if trace_id is not None else get_trace_id(),
    )


def fail(
    *,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    trace_id: str | None = None,
) -> ApiResponse[Any]:
    """构造失败信封。"""
    return ApiResponse[Any](
        code=code,
        message=message,
        data=None,
        trace_id=trace_id if trace_id is not None else get_trace_id(),
        details=details,
    )


class PageMeta(BaseModel):
    """分页元信息。列表类接口的 data 统一用 {"items": [...], "page": PageMeta}。"""

    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    has_more: bool = False
