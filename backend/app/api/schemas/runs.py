"""`/runs` 的请求/响应 schema（ADR-0034 D1 最小 API）。

- **创建**：`plan` 非空（空计划拒绝，失败不留零步骤 run）；`budget_limits`
  三维非负整数（十进制字符串，与规范化协议一致；也接受整数便于测试）；
  P4-A 固定 `kind=linear_audit`，`replans` 必须为 0（无动态重规划）。
- **查询/SSE**：响应是 run 视图 + 步骤列表；事件流与 P1 ingest-events 同构
  （`Last-Event-ID` / `after` 游标、终态收敛）。
"""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.db.models.runs import BudgetDimension


class PlanStepRequest(BaseModel):
    """计划内一个逻辑动作（未落库的业务参数）。"""

    logical_step_id: str = Field(min_length=1, max_length=200)
    operation: str = Field(min_length=1, max_length=200)
    canonical_args: dict[str, Any] = Field(default_factory=dict)


#: 单请求最大步骤数。ADR D2 要求"非空、**有限**计划"：创建事务一次性写 run + N 步骤 +
#: N+1 事件，无上界时一个超大 plan 能长时间占着连接与 run 行锁。
MAX_PLAN_STEPS = 500


class CreateRunRequest(BaseModel):
    """POST /runs 请求体。"""

    kind: str = Field(default="linear_audit", max_length=64)
    plan: list[PlanStepRequest] = Field(min_length=1, max_length=MAX_PLAN_STEPS)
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
            if isinstance(raw, float):
                # JSON 数字 100.0/1e2 会被解析成 float：Decimal(str(raw)) 保留 ".0"，
                # 数值比较又认为它等于 100，于是放行后在 INSERT 时撞
                # ck_runs_budget_limits_dims 的 ^[0-9]+$ —— 调用方自己就能修好的
                # 输入错误被报成 500 而不是 422（实测复现）。
                raise ValueError(
                    f"budget_limits[{dimension.value}] 必须是整数字符串或整数，"
                    f"不接受 float：{raw!r}"
                )
            text = str(raw) if isinstance(raw, int) else raw
            if not isinstance(text, str) or not text.isdigit():
                # isdigit 同时排除 "1.0" / "1e3" / "-1" / " 1" / "Infinity" / "NaN"
                raise ValueError(
                    f"budget_limits[{dimension.value}] 必须是非负整数字符串：{raw!r}"
                    "（不接受小数位、科学计数法、前后空白、前导符号或非有限值）"
                )
            value[dimension.value] = text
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
    # lease_owner（hostname:pid:uuid8）是内部归属凭据，不对外：与 P1 job_info 不暴露
    # owner_token 同口径。只暴露"是否被持有"，排障细节走日志。
    lease_held: bool = False
    lease_expires_at: str | None = None
    fencing_token: int
    cancel_requested_at: str | None = None
    finished_at: str | None = None
    steps: list[RunStepView] = Field(default_factory=list)


__all__ = ["CreateRunRequest", "PlanStepRequest", "RunStepView", "RunView"]
