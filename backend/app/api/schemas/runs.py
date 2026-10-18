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

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.runs.budget import BudgetError, parse_limits
from app.workflow.domain import WorkflowRequest


class PlanStepRequest(BaseModel):
    """计划内一个逻辑动作（未落库的业务参数）。"""

    logical_step_id: str = Field(min_length=1, max_length=200)
    operation: str = Field(min_length=1, max_length=200)
    canonical_args: dict[str, Any] = Field(default_factory=dict)


#: 单请求最大步骤数。ADR D2 要求"非空、**有限**计划"：创建事务一次性写 run + N 步骤 +
#: N+1 事件，无上界时一个超大 plan 能长时间占着连接与 run 行锁。
MAX_PLAN_STEPS = 500


class DiligenceReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    create_request_id: uuid.UUID
    input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class CreateRunRequest(BaseModel):
    """POST /runs 请求体。"""

    model_config = ConfigDict(extra="forbid")

    kind: str = Field(default="linear_audit", max_length=64)
    plan: list[PlanStepRequest] = Field(default_factory=list, max_length=MAX_PLAN_STEPS)
    workflow: WorkflowRequest | None = None
    diligence: DiligenceReference | None = None
    budget_limits: dict[str, Any]
    #: 故障注入（测试装置/崩溃矩阵专用）：
    #: `{logical_step_id: {force_new_send|usage_missing|drop_response: bool}}`。
    #: **故意不放在 `canonical_args` 里**：那是参与 hash 与动作身份的可恢复业务参数，
    #: 掺注入键会污染身份、让调用方绕过供应商幂等并双扣预算，还会通过 result echo
    #: 改变业务 digest。注入走进程内侧信道，不落库、不进 digest。
    #: 仅当 `runs.allow_test_inject=true` 时被接受，否则 422（生产默认关闭）。
    inject: dict[str, dict[str, bool]] | None = None

    @field_validator("budget_limits")
    @classmethod
    def _check_limits(cls, value: dict[str, Any]) -> dict[str, Any]:
        try:
            limits = parse_limits(value)
        except BudgetError as exc:
            raise ValueError(str(exc)) from exc
        return {**value, **{dimension.value: str(amount) for dimension, amount in limits.items()}}

    @field_validator("kind")
    @classmethod
    def _check_kind(cls, value: str) -> str:
        if value not in ("linear_audit", "due_diligence"):
            raise ValueError("不支持的 run kind")
        return value

    @model_validator(mode="after")
    def _check_request_kind(self) -> CreateRunRequest:
        if self.workflow is not None and self.workflow.diligence_input_sha256 is not None:
            raise ValueError("公开 workflow 不能携带业务输入；请使用服务端登记的 diligence 引用")
        if self.kind == "linear_audit" and (
            not self.plan or self.workflow is not None or self.diligence is not None
        ):
            raise ValueError("线性 run 需要非空 plan，不能携带 workflow")
        if self.kind == "due_diligence" and (
            self.plan
            or (self.workflow is None) == (self.diligence is None)
            or self.inject is not None
        ):
            raise ValueError("尽调 run 只能携带 workflow，不接受调用方 plan 或故障注入")
        return self


class ResumeRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_id: uuid.UUID = Field(strict=False)
    expected_version: int = Field(ge=0)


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
    workflow: dict[str, Any] | None = None
    goal: dict[str, Any] | None = None
    goal_sha256: str | None = None
    goal_locked_at: str | None = None


__all__ = ["CreateRunRequest", "PlanStepRequest", "RunStepView", "RunView"]
