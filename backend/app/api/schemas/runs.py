"""`/runs` 的请求/响应 schema（ADR-0034 D1 最小 API）。

- **创建**：`plan` 非空（空计划拒绝，失败不留零步骤 run）；`budget_limits`
  三维非负整数（十进制字符串，与规范化协议一致；也接受整数便于测试）；
  P4-A 固定 `kind=linear_audit`，`replans` 必须为 0（无动态重规划）。
- **查询/SSE**：响应是 run 视图 + 步骤列表；事件流与 P1 ingest-events 同构
  （`Last-Event-ID` / `after` 游标、终态收敛）。
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.db.models.runs import BudgetDimension


class PlanStepRequest(BaseModel):
    """计划内一个逻辑动作（未落库的业务参数）。"""

    logical_step_id: str = Field(min_length=1, max_length=200)
    operation: str = Field(min_length=1, max_length=200)
    canonical_args: dict[str, Any] = Field(default_factory=dict)


class CreateRunRequest(BaseModel):
    """POST /runs 请求体。"""

    kind: str = Field(default="linear_audit", max_length=64)
    plan: list[PlanStepRequest] = Field(min_length=1)
    budget_limits: dict[str, Any]

    @field_validator("budget_limits")
    @classmethod
    def _check_limits(cls, value: dict[str, Any]) -> dict[str, Any]:
        for dimension in BudgetDimension:
            if dimension.value not in value:
                raise ValueError(f"budget_limits 缺少维度：{dimension.value}")
            raw = value[dimension.value]
            if isinstance(raw, bool):
                raise ValueError(f"budget_limits[{dimension.value}] 不能是布尔")
            try:
                amount = Decimal(str(raw))
            except Exception as exc:
                raise ValueError(f"budget_limits[{dimension.value}] 不是十进制数：{raw!r}") from exc
            if amount < 0 or amount != amount.to_integral_value():
                raise ValueError(f"budget_limits[{dimension.value}] 必须是非负整数：{raw!r}")
            value[dimension.value] = str(amount)
        return value

    @field_validator("kind")
    @classmethod
    def _check_kind(cls, value: str) -> str:
        if value != "linear_audit":
            raise ValueError("P4-A 仅支持 linear_audit（P4-B 扩展 due_diligence）")
        return value


class RunStepView(BaseModel):
    step_id: uuid.UUID
    step_seq: int
    logical_step_id: str
    operation: str
    status: str
    attempt: int
    error: str | None = None


class RunView(BaseModel):
    """GET /runs/{id} 的 data。"""

    run_id: uuid.UUID
    kind: str
    status: str
    trace_id: str | None = None
    last_event_id: int
    budget_limits: dict[str, Any]
    budget_snapshot: dict[str, Any]
    lease_owner: str | None = None
    lease_expires_at: str | None = None
    fencing_token: int
    cancel_requested_at: str | None = None
    finished_at: str | None = None
    steps: list[RunStepView] = Field(default_factory=list)


__all__ = ["CreateRunRequest", "PlanStepRequest", "RunStepView", "RunView"]
