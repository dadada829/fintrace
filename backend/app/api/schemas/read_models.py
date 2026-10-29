"""运行、报告、来源和上下文审计的版本化响应契约。

这些模型是前端、回放证据与测试共同依赖的稳定边界：

- 所有时间统一为带时区的 ISO-8601 字符串（UTC 语义由数据源保证）；
- 金额、费用、比例保持十进制字符串，禁止经 JavaScript Number 重新计算；
- schema_version 随契约演进单调提升；新增可忽略字段可以兼容，
  删除/改义必须提升版本，客户端遇到未知版本应显示“版本不兼容”而不是重连。

本模块只做类型与上限，不访问数据库、不读取配置、不发起任何调用。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

RUN_READ_SCHEMA = "p7-run-read-v1"
RUN_EVENT_SCHEMA = "p7-run-event-v1"
REPLAY_SCHEMA = "p7-replay-v1"
REPORT_READ_SCHEMA = "p7-report-read-v1"
CLAIM_READ_SCHEMA = "p7-claim-read-v1"
COST_READ_SCHEMA = "p7-cost-read-v1"
SOURCE_TEXT_SCHEMA = "p7-source-text-v1"
CONTEXT_AUDIT_SCHEMA = "p7-context-audit-v1"

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100
DEFAULT_EVENT_LIMIT = 100
MAX_EVENT_LIMIT = 256
#: 单个回放请求最多读取的事件数。超过时受控失败，不静默截断历史。
MAX_REPLAY_EVENTS = 2000
#: 引用/数字来源响应的单次字节上限；报告本身上限沿用 P5 的 1 MiB。
MAX_SOURCE_RESPONSE_BYTES = 1_048_576
#: SSE 每次批量读取上限，与 P4 既有 256 一致。
SSE_BATCH = 256

REPORT_STATE = Literal["published", "unregistered", "not_published"]
TERMINAL_RUN_STATUSES = frozenset({"succeeded", "failed", "canceled"})


class _Response(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RunSummary(_Response):
    """运行列表的一行；不包含 lease owner、令牌或供应商正文。"""

    run_id: UUID
    kind: str
    status: str
    created_at: str
    updated_at: str
    finished_at: str | None = None
    cancel_requested_at: str | None = None
    report_available: bool
    report_version: int | None = None
    workflow_phase: str | None = None


class RunListPage(_Response):
    schema_version: Literal["p7-run-read-v1"] = "p7-run-read-v1"
    items: list[RunSummary]
    next_cursor: str | None = None


class StepState(_Response):
    step_id: UUID
    step_seq: int
    logical_step_id: str
    operation: str
    status: str
    attempt: int
    error: str | None = None
    started_at: str | None = None
    finished_at: str | None = None


class ReportRef(_Response):
    state: REPORT_STATE
    artifact_id: UUID | None = None
    published_sha256: str | None = None
    version: int | None = None
    decision_id: UUID | None = None


class RunSnapshot(_Response):
    """run 的当前状态；历史重建见 ReplayView，两者不混用。"""

    schema_version: Literal["p7-run-read-v1"] = "p7-run-read-v1"
    run_id: UUID
    kind: str
    status: str
    trace_id: str | None = None
    created_at: str
    updated_at: str
    finished_at: str | None = None
    cancel_requested_at: str | None = None
    consumption_stopped: bool
    lease_held: bool
    lease_expires_at: str | None = None
    budget_limits: dict[str, Any]
    budget_snapshot: dict[str, Any]
    event_watermark: int
    steps: list[StepState]
    workflow: dict[str, Any] | None = None
    report: ReportRef


class EventView(_Response):
    schema_version: Literal["p7-run-event-v1"] = "p7-run-event-v1"
    event_id: int
    type: str
    created_at: str
    payload: dict[str, Any]


class EventPage(_Response):
    schema_version: Literal["p7-run-read-v1"] = "p7-run-read-v1"
    run_id: UUID
    watermark: int
    terminal: bool
    next_after: int
    events: list[EventView]


class AttemptView(_Response):
    """由持久事件重建的一次逻辑动作尝试；不读取 run_steps 的“当前结果”冒充历史。"""

    step_id: str
    logical_step_id: str | None = None
    step_seq: int | None = None
    attempt: int
    status: str
    event_ids: list[int]
    refs: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    started_at: str | None = None
    finished_at: str | None = None
    complete: bool


class ReplayView(_Response):
    schema_version: Literal["p7-replay-v1"] = "p7-replay-v1"
    run_id: UUID
    watermark: int
    incomplete: bool
    incomplete_reasons: list[str]
    timeline: list[EventView]
    attempts: list[AttemptView]
    #: 独立分栏：当前值不是某个过去水位的历史值，不能当作回放结论。
    current_state: RunSnapshot


class OperationAccepted(_Response):
    run_id: UUID
    accepted: bool
    status: str
    duplicate: bool = False
    cancel_requested_at: str | None = None
    detail: dict[str, Any] = Field(default_factory=dict)


class ReportDocument(_Response):
    schema_version: Literal["p7-report-read-v1"] = "p7-report-read-v1"
    source_run_id: UUID
    report_key: str
    artifact_id: UUID
    published_sha256: str
    bytes_sha256: str
    byte_size: int
    version: int
    decision_id: UUID | None = None
    payload: dict[str, Any]


class ClaimInputView(_Response):
    role: str
    fact_id: UUID
    metric_code: str
    value: str
    unit: str
    scale: int
    currency: str | None = None
    period: dict[str, Any] | None = None
    fact_kind: str | None = None
    source_kind: str | None = None
    source: dict[str, Any] | None = None


class ClaimView(_Response):
    claim_id: UUID
    value: str
    unit: str
    scale: int
    currency: str
    period: dict[str, Any]
    source_kind: str
    source_id: UUID | None = None
    formula_id: str | None = None
    formula_version: str | None = None
    inputs: list[ClaimInputView] = Field(default_factory=list)
    source: dict[str, Any] | None = None
    source_kind_detail: str | None = None
    citation_ids: list[UUID] = Field(default_factory=list)
    incomplete: bool = False
    missing_fact_ids: list[UUID] = Field(default_factory=list)


class CitationView(_Response):
    schema_version: Literal["p7-claim-read-v1"] = "p7-claim-read-v1"
    run_id: UUID
    report_sha256: str
    citation_id: UUID
    citation: dict[str, Any]
    claims: list[ClaimView]
    finding_ids: list[UUID] = Field(default_factory=list)
    incomplete: bool = False


class ClaimDocument(_Response):
    schema_version: Literal["p7-claim-read-v1"] = "p7-claim-read-v1"
    run_id: UUID
    report_sha256: str
    claim: ClaimView


class CostUsageView(_Response):
    """供应商回执中的原始计量字段；不把缺失值补成 0。"""

    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    reasoning_tokens: int | None = None
    total_tokens: int | None = None
    #: 账本 settle 的 tokens；它是预算结算依据，不等于供应商账单。
    billable_tokens: str | None = None


class CostCallView(_Response):
    step_id: UUID
    logical_step_id: str
    step_seq: int
    state_id: UUID | None = None
    attempt: int
    attempt_index: int
    ref: str
    status: str
    usage: CostUsageView
    computed_cost: str | None = None
    currency: str | None = None
    cost_status: Literal["computed", "unknown_price", "unknown", "not_sent"]
    price_basis_sha256: str | None = None
    profile_sha256: str | None = None
    model: str | None = None
    provider: str | None = None
    reason: str | None = None
    budget_settled: dict[str, str] = Field(default_factory=dict)
    budget_outstanding: dict[str, str] = Field(default_factory=dict)


class CostCurrencyTotal(_Response):
    currency: str
    computed_cost: str
    call_count: int
    unknown_calls: int


class CostStateView(_Response):
    state_id: UUID | None = None
    call_count: int
    unknown_calls: int
    currency_totals: list[CostCurrencyTotal] = Field(default_factory=list)


class CostBudgetView(_Response):
    limits: dict[str, str]
    spent: dict[str, str]
    reserved: dict[str, str]
    available: dict[str, str]
    reserve_total: dict[str, str]
    settle_total: dict[str, str]
    release_total: dict[str, str]
    unknown_ref_count: int
    exposure: dict[str, str]


class CostView(_Response):
    schema_version: Literal["p7-cost-read-v1"] = "p7-cost-read-v1"
    run_id: UUID
    calls: list[CostCallView]
    currency_totals: list[CostCurrencyTotal]
    states: list[CostStateView]
    unallocated: CostStateView
    budget: CostBudgetView
    unknown_calls: int
    zero_model_confirmed: bool
    notes: list[str]


class SourceBlockView(_Response):
    block_id: UUID
    order_index: int
    page_no: int | None = None
    block_type: str
    bbox: list[float] | None = None
    source_anchor: str | None = None
    text: str


class SourceTextView(_Response):
    schema_version: Literal["p7-source-text-v1"] = "p7-source-text-v1"
    run_id: UUID
    doc_id: UUID
    file_sha256: str
    filename: str | None = None
    source_kind: str
    page_count: int
    total_blocks: int
    offset: int
    limit: int
    truncated: bool
    blocks: list[SourceBlockView]


class ContextRemovedView(_Response):
    item_id: str
    digest: str
    chars: int
    source_refs: list[str] = Field(default_factory=list)


class ContextAuditView(_Response):
    schema_version: Literal["p7-context-audit-v1"] = "p7-context-audit-v1"
    run_id: UUID
    state_id: UUID | None = None
    step_id: UUID | None = None
    policy_version: str
    template_version: str
    input_sha256: str
    output_sha256: str
    before_bytes: int
    after_bytes: int
    before_tokens: int | None = None
    after_tokens: int | None = None
    token_counter_id: str | None = None
    token_counter_version: str | None = None
    token_metrics_available: bool = False
    reduction_ratio: str
    status: Literal["unchanged", "compressed", "fallback", "rejected"]
    protected_fields: list[str] = Field(default_factory=list)
    removed: list[ContextRemovedView] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class ContextAuditPage(_Response):
    schema_version: Literal["p7-context-audit-v1"] = "p7-context-audit-v1"
    run_id: UUID
    step_id: UUID
    items: list[ContextAuditView]


def isoformat(value: datetime | None) -> str | None:
    """统一时区；数据库时间必须带 tz，否则视为契约违规。"""
    if value is None:
        return None
    if value.tzinfo is None:
        raise ValueError("P7 契约要求带时区的时间")
    return value.isoformat()


def decimal_text(value: Any) -> str:
    """十进制定点文本；拒绝 float 经 str() 产生的科学计数法歧义。"""
    if isinstance(value, float):  # pragma: no cover - 防御未来字段误用
        raise TypeError("P7 契约禁止用 float 承载金额")
    return str(value)


__all__ = [
    "CLAIM_READ_SCHEMA",
    "CONTEXT_AUDIT_SCHEMA",
    "COST_READ_SCHEMA",
    "DEFAULT_EVENT_LIMIT",
    "DEFAULT_PAGE_SIZE",
    "MAX_EVENT_LIMIT",
    "MAX_PAGE_SIZE",
    "MAX_REPLAY_EVENTS",
    "REPLAY_SCHEMA",
    "REPORT_READ_SCHEMA",
    "REPORT_STATE",
    "RUN_EVENT_SCHEMA",
    "RUN_READ_SCHEMA",
    "SOURCE_TEXT_SCHEMA",
    "SSE_BATCH",
    "TERMINAL_RUN_STATUSES",
    "AttemptView",
    "CitationView",
    "ClaimDocument",
    "ClaimInputView",
    "ClaimView",
    "ContextAuditPage",
    "ContextAuditView",
    "ContextRemovedView",
    "CostBudgetView",
    "CostCallView",
    "CostCurrencyTotal",
    "CostStateView",
    "CostUsageView",
    "CostView",
    "EventPage",
    "EventView",
    "OperationAccepted",
    "ReplayView",
    "ReportDocument",
    "ReportRef",
    "RunListPage",
    "RunSnapshot",
    "RunSummary",
    "SourceBlockView",
    "SourceTextView",
    "StepState",
    "decimal_text",
    "isoformat",
]
