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
SOURCE_HTML_SCHEMA = "p7-source-html-v1"
SOURCE_PDF_SCHEMA = "p7-source-pdf-v1"
CONTEXT_AUDIT_SCHEMA = "p7-context-audit-v1"
APPROVAL_READ_SCHEMA = "p7-approval-read-v1"
SIGNOFF_READ_SCHEMA = "p7-signoff-read-v1"
REPLAY_PAGED_SCHEMA = "p7-replay-paged-v1"

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100
DEFAULT_EVENT_LIMIT = 100
MAX_EVENT_LIMIT = 256
#: 单个回放请求最多读取的事件数。超过时受控失败，不静默截断历史。
MAX_REPLAY_EVENTS = 2000
#: 冻结水位回放分页的页大小与整体扫描上限。分页本身只返回一页事件；
#: 尝试重建会扫描完整历史，超过上限时受控失败而不是静默漏项。
MAX_REPLAY_PAGE_SIZE = 256
MAX_REPLAY_SCAN_EVENTS = 50_000
#: 审批/签核列表单页上限。
MAX_APPROVAL_PAGE_SIZE = 100
#: 引用/数字来源响应的单次字节上限；报告本身上限沿用 P5 的 1 MiB。
MAX_SOURCE_RESPONSE_BYTES = 1_048_576
#: SSE 每次批量读取上限，与 P4 既有 256 一致。
SSE_BATCH = 256

REPORT_STATE = Literal["published", "unregistered", "not_published"]
#: 当前主体对已发布报告的读取状态；`never_granted` 与 `revoked` 分开，
#: 前者没有授权行，后者保留撤权后的空授权行。
REPORT_READ_ACCESS = Literal["not_published", "unregistered", "never_granted", "revoked", "granted"]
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
    #: 当前主体是否能真正进入报告正文；`report_available` 只表示已发布。
    report_readable: bool = False
    report_read_access: REPORT_READ_ACCESS = "not_published"
    #: 当前主体报告授权版本；没有授权行时为 None。
    report_grant_version: int | None = None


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
    #: 当前主体读取状态；`state` 只描述发布登记，不描述个人授权。
    readable: bool = False
    read_access: REPORT_READ_ACCESS = "not_published"
    grant_version: int | None = None


class ContextAuditSummary(_Response):
    """run 级上下文审计摘要；只报告已冻结配置与实际产物计数。"""

    enabled: bool | None = None
    policy_version: str | None = None
    template_version: str | None = None
    audit_count: int = 0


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
    #: 服务端建议的可用命令（`cancel`/`resume`）；命令端点仍是最终判定点。
    #: 兼容扩展：旧客户端可忽略，不提升 schema_version。
    allowed_operations: list[str] = Field(default_factory=list)
    #: 上下文审计的冻结配置与实际产物计数；没有产物时不补造压缩结论。
    context_audit: ContextAuditSummary = Field(default_factory=ContextAuditSummary)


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


class ReplayPage(_Response):
    """冻结水位下的回放事件分页。

    `watermark` 在首次请求时冻结；后续游标同时绑定 run、过滤条件、schema 与水位，
    追加事件不会改变该历史页，也不会造成重复或漏项。
    """

    schema_version: Literal["p7-replay-paged-v1"] = "p7-replay-paged-v1"
    run_id: UUID
    watermark: int
    event_total: int
    after: int
    limit: int
    type: str | None = None
    step_id: UUID | None = None
    event_types: list[str] = Field(default_factory=list)
    next_after: int
    next_cursor: str | None = None
    has_more: bool
    timeline: list[EventView]


class ReplayAttemptsPage(_Response):
    schema_version: Literal["p7-replay-paged-v1"] = "p7-replay-paged-v1"
    run_id: UUID
    watermark: int
    event_total: int
    incomplete: bool
    incomplete_reasons: list[str]
    attempts: list[AttemptView]


class ApprovalReportRef(_Response):
    report_key: str
    source_run_id: UUID
    signoff_id: UUID | None = None
    signoff_version: int | None = None
    approver_id: str | None = None


class ApprovalGrantRef(_Response):
    grant_id: UUID
    status: str
    expires_at: str
    attempts: int


class ApprovalSummary(_Response):
    """工具动作许可的只读摘要；当前有效待办与历史决定共用同一投影。"""

    approval_id: UUID
    run_id: UUID
    call_id: UUID
    status: str
    tool: str
    risk: str
    generation: int
    intent_sha256: str
    impact_summary: str
    resource_scope: dict[str, Any]
    target_scope: dict[str, Any]
    budget_scope: dict[str, Any]
    expires_at: str
    call_deadline_at: str | None = None
    expected_version: int
    renewal_count: int
    created_at: str
    decided_by: str | None = None
    decided_at: str | None = None
    reason: str | None = None
    call_status: str
    call_attempt: int
    call_version: int
    run_status: str
    run_kind: str
    is_expired: bool
    can_decide: bool
    report: ApprovalReportRef | None = None
    grant: ApprovalGrantRef | None = None


class ApprovalHistoryItem(_Response):
    approval_id: UUID
    generation: int
    status: str
    risk: str
    expected_version: int
    created_at: str
    expires_at: str
    decided_by: str | None = None
    decided_at: str | None = None
    reason: str | None = None
    renewal_count: int


class ApprovalCallView(_Response):
    call_id: UUID
    step_id: UUID
    tool: str
    operation: str
    capability_family: str
    risk: str
    status: str
    attempt: int
    version: int
    args_preview: dict[str, Any]
    result_digest: str | None = None
    receipt: dict[str, Any] | None = None
    error: str | None = None
    created_at: str
    dispatched_at: str | None = None
    finished_at: str | None = None
    deadline_at: str | None = None


class ApprovalDetail(_Response):
    schema_version: Literal["p7-approval-read-v1"] = "p7-approval-read-v1"
    server_time: str
    approval: ApprovalSummary
    call: ApprovalCallView
    history: list[ApprovalHistoryItem]
    #: 当前主体能否决策的说明；最终仍由命令端点判定。
    decision_blockers: list[str] = Field(default_factory=list)


class ApprovalListPage(_Response):
    schema_version: Literal["p7-approval-read-v1"] = "p7-approval-read-v1"
    server_time: str
    items: list[ApprovalSummary]
    next_offset: int | None = None


class SignoffDecisionView(_Response):
    decision_id: UUID
    report_key: str
    version: int
    decision: str
    actor_id: str
    reason: str
    bytes_sha256: str
    serialization_version: str
    policy_version: str
    created_at: str


class SignoffSummary(_Response):
    run_id: UUID
    report_key: str
    artifact_id: UUID
    published_sha256: str
    bytes_sha256: str | None = None
    version: int
    decision_id: UUID | None = None
    current_decision: str | None = None
    can_read: bool
    can_sign: bool
    read_grant_version: int | None = None
    signoff_grant_version: int | None = None
    run_status: str
    run_kind: str
    latest: SignoffDecisionView | None = None


class SignoffListPage(_Response):
    schema_version: Literal["p7-signoff-read-v1"] = "p7-signoff-read-v1"
    server_time: str
    items: list[SignoffSummary]
    next_offset: int | None = None


class SignoffDetail(_Response):
    schema_version: Literal["p7-signoff-read-v1"] = "p7-signoff-read-v1"
    server_time: str
    item: SignoffSummary
    history: list[SignoffDecisionView]
    #: 可执行动作的说明；最终仍由服务端签核事务判定。
    blockers: list[str] = Field(default_factory=list)


class OperationAccepted(_Response):
    run_id: UUID
    accepted: bool
    status: str
    duplicate: bool = False
    cancel_requested_at: str | None = None
    detail: dict[str, Any] = Field(default_factory=dict)


class ClaimMetricView(_Response):
    """从冻结输入事实解析出的指标身份；不改变已发布报告内容。"""

    claim_id: UUID
    metric_code: str
    metric_name: str | None = None


class DocumentNameView(_Response):
    """与报告登记文档同 doc_id 且同 file_sha256 的已登记文件名。"""

    doc_id: UUID
    filename: str | None = None


class InputPeriodView(_Response):
    kind: str
    start: str | None = None
    end: str


class InputSummaryView(_Response):
    """当前主体可用于创建 run 的已登记输入；不返回事实/来源正文。"""

    input_sha256: str
    schema_version: str
    entity_id: UUID
    currency: str
    periods: list[InputPeriodView]
    document_count: int
    subject_name: str | None = None
    #: 服务端天花板；创建请求只能 <= 这些值。
    budget_limits: dict[str, str]
    grant_version: int


class InputListPage(_Response):
    schema_version: Literal["p7-input-read-v1"] = "p7-input-read-v1"
    items: list[InputSummaryView]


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
    #: 只从该报告冻结输入事实解析，缺失时不补造。
    claim_metrics: list[ClaimMetricView] = Field(default_factory=list)
    #: 只返回与报告文档哈希一致的登记文件名。
    document_names: list[DocumentNameView] = Field(default_factory=list)


class ClaimInputView(_Response):
    role: str
    fact_id: UUID
    metric_code: str
    metric_name: str | None = None
    value: str
    unit: str
    scale: int
    currency: str | None = None
    period: dict[str, Any] | None = None
    fact_kind: str | None = None
    source_kind: str | None = None
    source: dict[str, Any] | None = None
    #: 仅返回与该输入源格/段落完全对应的引用，供“查看原文”精确定位。
    citation_ids: list[UUID] = Field(default_factory=list)


class ClaimView(_Response):
    claim_id: UUID
    value: str
    unit: str
    scale: int
    currency: str
    period: dict[str, Any]
    source_kind: str
    source_id: UUID | None = None
    #: 直接值从冻结输入事实解析；派生值为 None。
    metric_code: str | None = None
    metric_name: str | None = None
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


class CostRelatedRun(_Response):
    run_id: UUID
    relationship: Literal["source", "executor"]
    kind: str
    status: str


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
    #: 受治理执行 run 的来源，或来源 run 的执行 run；跨 run 费用只在执行 run 计列。
    authority_run_id: UUID | None = None
    related_runs: list[CostRelatedRun] = Field(default_factory=list)
    cross_run_note: str | None = None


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


class SourceCellView(_Response):
    cell_id: UUID
    row: int
    col: int
    row_span: int = 1
    col_span: int = 1
    text: str
    header_path: list[str] = Field(default_factory=list)
    is_header: bool = False
    value_type: str


class SourceTableView(_Response):
    table_id: UUID
    ordinal: int
    title: str | None = None
    n_rows: int
    n_cols: int
    header_rows: int
    unit: str | None = None
    scale: int | None = None
    currency: str | None = None
    period_hint: str | None = None
    statement_kind: str
    cells: list[SourceCellView]


class SourceTextLocatorView(_Response):
    disclosure_id: str
    element_id: str
    start: int
    end: int
    row_text: str


class SourceTableTargetView(_Response):
    kind: Literal["table_cell", "html_text"] = "table_cell"
    table_id: UUID
    table_ordinal: int
    row: int
    col: int
    cell_id: UUID
    raw_text: str
    header_path: list[str] = Field(default_factory=list)
    #: 同一行中目标格之前最近的非空标签；没有则 None，不猜。
    row_label: str | None = None
    #: 覆盖目标列的最具体表头（优先跨度较小、层级较深）；不把整表跨列标题当分组。
    column_header: str | None = None
    text_locator: SourceTextLocatorView | None = None


class SourceNarrativeTargetView(_Response):
    kind: Literal["narrative"] = "narrative"
    block_ids: list[UUID]
    start: int
    end: int
    raw_text: str
    page: int | None = None
    source_anchor: str | None = None


class SourceParagraphView(_Response):
    block_id: UUID
    order_index: int
    page_no: int | None = None
    block_type: str
    source_anchor: str | None = None
    text: str
    is_target: bool = False
    highlight_start_utf16: int | None = None
    highlight_end_utf16: int | None = None


class SourceHtmlView(_Response):
    schema_version: Literal["p7-source-html-v1"] = "p7-source-html-v1"
    renderer_version: Literal["p7-safe-json-v1"] = "p7-safe-json-v1"
    run_id: UUID
    #: 与 GET /p7/runs/{run_id}/report 同一不可变发布身份；前端必须逐项核对。
    report_key: str
    report_artifact_id: UUID
    report_published_sha256: str
    report_bytes_sha256: str
    doc_id: UUID
    file_sha256: str
    filename: str | None = None
    source_kind: str
    citation_no: int
    citation_id: UUID
    supports: str
    target: SourceTableTargetView | SourceNarrativeTargetView
    table: SourceTableView | None = None
    paragraphs: list[SourceParagraphView] = Field(default_factory=list)


class SourcePdfPageView(_Response):
    """未旋转 CropBox 的页面几何；bbox 只在该坐标系内解释。

    - `cropbox`/`mediabox` 为 PyMuPDF 的 top-left/y-down 表示；
    - `width`/`height` 是未旋转 CropBox 宽高，不含 `/Rotate`；
    - 目标 bbox 以未旋转 CropBox 左上角为原点、x 向右、y 向下；不要用
      `cropbox[3]` 直接作为 PDF.js 的纵向基准（见前端 `pdf-geometry.ts`）。
    """

    page_no: int
    width: float
    height: float
    rotation: int
    cropbox: list[float]
    mediabox: list[float]
    coordinate_system: Literal["pdf_points_top_left"] = "pdf_points_top_left"


class SourcePdfTargetView(_Response):
    kind: Literal["table_cell", "narrative", "page"]
    page_no: int
    bbox: list[float] | None = None
    raw_text: str | None = None
    precision: Literal["region", "page"]
    bbox_source: Literal["citation", "block", "none"]


class SourcePdfView(_Response):
    schema_version: Literal["p7-source-pdf-v1"] = "p7-source-pdf-v1"
    renderer_version: Literal["p7-safe-pdf-v1"] = "p7-safe-pdf-v1"
    run_id: UUID
    #: 与 GET /p7/runs/{run_id}/report 同一不可变发布身份；前端必须逐项核对。
    report_key: str
    report_artifact_id: UUID
    report_published_sha256: str
    report_bytes_sha256: str
    doc_id: UUID
    file_sha256: str
    filename: str | None = None
    source_kind: Literal["native_pdf", "scanned_pdf"]
    citation_no: int
    citation_id: UUID
    supports: str
    page_count: int
    page: SourcePdfPageView
    target: SourcePdfTargetView
    notes: list[str] = Field(default_factory=list)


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
    "APPROVAL_READ_SCHEMA",
    "CLAIM_READ_SCHEMA",
    "CONTEXT_AUDIT_SCHEMA",
    "COST_READ_SCHEMA",
    "DEFAULT_EVENT_LIMIT",
    "DEFAULT_PAGE_SIZE",
    "MAX_APPROVAL_PAGE_SIZE",
    "MAX_EVENT_LIMIT",
    "MAX_PAGE_SIZE",
    "MAX_REPLAY_EVENTS",
    "MAX_REPLAY_PAGE_SIZE",
    "MAX_REPLAY_SCAN_EVENTS",
    "REPLAY_PAGED_SCHEMA",
    "REPLAY_SCHEMA",
    "REPORT_READ_ACCESS",
    "REPORT_READ_SCHEMA",
    "REPORT_STATE",
    "RUN_EVENT_SCHEMA",
    "RUN_READ_SCHEMA",
    "SIGNOFF_READ_SCHEMA",
    "SOURCE_HTML_SCHEMA",
    "SOURCE_PDF_SCHEMA",
    "SOURCE_TEXT_SCHEMA",
    "SSE_BATCH",
    "TERMINAL_RUN_STATUSES",
    "ApprovalCallView",
    "ApprovalDetail",
    "ApprovalGrantRef",
    "ApprovalHistoryItem",
    "ApprovalListPage",
    "ApprovalReportRef",
    "ApprovalSummary",
    "AttemptView",
    "CitationView",
    "ClaimDocument",
    "ClaimInputView",
    "ClaimView",
    "ContextAuditPage",
    "ContextAuditSummary",
    "ContextAuditView",
    "ContextRemovedView",
    "CostBudgetView",
    "CostCallView",
    "CostCurrencyTotal",
    "CostRelatedRun",
    "CostStateView",
    "CostUsageView",
    "CostView",
    "EventPage",
    "EventView",
    "InputListPage",
    "InputPeriodView",
    "InputSummaryView",
    "OperationAccepted",
    "ReplayAttemptsPage",
    "ReplayPage",
    "ReplayView",
    "ReportDocument",
    "ReportRef",
    "RunListPage",
    "RunSnapshot",
    "RunSummary",
    "SignoffDecisionView",
    "SignoffDetail",
    "SignoffListPage",
    "SignoffSummary",
    "SourceBlockView",
    "SourceCellView",
    "SourceHtmlView",
    "SourceNarrativeTargetView",
    "SourceParagraphView",
    "SourcePdfPageView",
    "SourcePdfTargetView",
    "SourcePdfView",
    "SourceTableTargetView",
    "SourceTableView",
    "SourceTextView",
    "StepState",
    "decimal_text",
    "isoformat",
]
