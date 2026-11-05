/**
 * 业务枚举的展示标签。只做展示映射；未知值原样显示，不猜语义。
 */
import type { RunStatus } from "@/lib/api/schemas";

export const RUN_STATUS_LABELS: Record<RunStatus, string> = {
  pending: "排队中",
  running: "执行中",
  succeeded: "已成功",
  failed: "已失败",
  canceled: "已取消",
};

const RUN_KIND_LABELS: Record<string, string> = {
  due_diligence: "财务尽调",
  linear_audit: "线性审计",
  governed_tools: "受控工具",
};

export function runKindLabel(kind: string): string {
  return RUN_KIND_LABELS[kind] ?? kind;
}

/** 与后端 `app/workflow/domain.py::Phase` 对齐；未知值原样显示。 */
const WORKFLOW_PHASE_LABELS: Record<string, string> = {
  run_init: "任务初始化",
  ingest_gate: "输入准入",
  entity_resolve: "主体识别",
  goal_lock: "目标锁定",
  plan_generation: "计划生成",
  cursor_router: "步骤调度",
  state_executor: "步骤执行",
  state_evaluate: "结果评估",
  plan_replan: "计划重规划",
  cursor_advance: "阶段推进",
  final_verify: "最终核验",
  report_generation: "报告生成",
  suspended: "已挂起",
  done: "已完成",
};

export function workflowPhaseLabel(phase: string): string {
  return WORKFLOW_PHASE_LABELS[phase] ?? phase;
}

/** 与后端 `app/workflow/domain.py::InnerPhase` 对齐。 */
const INNER_PHASE_LABELS: Record<string, string> = {
  skill_screening: "技能筛选",
  step_plan: "步骤规划",
  step_cursor_router: "步骤路由",
  step_executor: "步骤执行",
  step_merge: "步骤合并",
  step_evaluate: "步骤评估",
  done: "完成",
};

export function innerPhaseLabel(phase: string): string {
  return INNER_PHASE_LABELS[phase] ?? phase;
}

/** 与 `RunState.kind` 对齐（evidence/analysis/repair）。 */
const STATE_KIND_LABELS: Record<string, string> = {
  evidence: "证据",
  analysis: "分析",
  repair: "修复",
};

export function stateKindLabel(kind: string): string {
  return STATE_KIND_LABELS[kind] ?? kind;
}

/** 工作流状态行的实际取值；未知值原样显示。 */
const STATE_STATUS_LABELS: Record<string, string> = {
  pending: "待执行",
  running: "执行中",
  passed: "已通过",
  repaired: "已修复",
  awaiting_approval: "待审批",
  failed: "失败",
  blocked: "阻塞",
};

export function stateStatusLabel(status: string): string {
  return STATE_STATUS_LABELS[status] ?? status;
}

/** 与 `app/db/models/runs.py::StepStatus` 对齐。 */
const STEP_STATUS_LABELS: Record<string, string> = {
  pending: "排队中",
  running: "执行中",
  succeeded: "已成功",
  failed: "已失败",
  unknown: "结果未知",
  denied: "已拒绝",
};

export function stepStatusLabel(status: string): string {
  return STEP_STATUS_LABELS[status] ?? status;
}

/** 常见持久事件类型；未登记的类型原样显示，不猜业务含义。 */
const EVENT_TYPE_LABELS: Record<string, string> = {
  run_created: "任务已创建",
  run_succeeded: "任务成功",
  run_failed: "任务失败",
  run_canceled: "任务取消",
  cancel_requested: "已登记取消",
  resume_requested: "已受理恢复",
  workflow_created: "工作流已创建",
  workflow_progress: "工作流推进",
  workflow_suspended: "工作流挂起",
  plan_committed: "计划已提交",
  step_created: "步骤已创建",
  step_started: "步骤开始",
  step_succeeded: "步骤成功",
  step_failed: "步骤失败",
  step_denied: "步骤被拒绝",
  step_unknown: "步骤结果未知",
  step_retry_scheduled: "步骤重试已安排",
  step_stopped_for_cancel: "步骤因取消停止",
  step_recovery_blocked: "步骤恢复受阻",
  budget_reserved: "预算预留",
  budget_settled: "预算结算",
  budget_released: "预算释放",
  dispatch_intent: "发送意图",
  dispatch_not_sent: "未发送",
  lease_acquired: "获得执行租约",
  consumption_stopped: "已停止消耗",
  parallel_group_registered: "并行组登记",
  parallel_group_joined: "并行组归并",
  model_call_settled: "模型调用结算",
  diligence_query_rejected: "尽调查询被拒绝",
};

export function eventTypeLabel(type: string): string {
  return EVENT_TYPE_LABELS[type] ?? type;
}

const STOP_REASON_LABELS: Record<string, string> = {
  canceled: "用户取消",
  execution_failure: "执行失败",
  unconfirmed_calls: "存在未确认调用，等待对账",
  engine_version_unavailable: "引擎版本不可用，已挂起",
  registry_version_unavailable: "工具注册版本不可用，已挂起",
  approval_required: "等待审批",
};

export function stopReasonLabel(reason: string): string {
  return STOP_REASON_LABELS[reason] ?? reason;
}

/** 当前主体对已发布报告的读取状态；不把“已发布”当成“可读”。 */
const REPORT_READ_ACCESS_LABELS: Record<string, string> = {
  not_published: "尚未发布",
  unregistered: "已发布，未登记读取身份",
  never_granted: "已发布，尚无读取授权",
  revoked: "读取授权已失效或被撤销",
  granted: "可阅读",
};

export function reportReadAccessLabel(access: string): string {
  return REPORT_READ_ACCESS_LABELS[access] ?? access;
}

const APPROVAL_STATUS_LABELS: Record<string, string> = {
  pending: "待决定",
  approved: "已批准",
  denied: "已拒绝",
  expired: "已过期",
  invalidated: "已失效",
};

export function approvalStatusLabel(status: string): string {
  return APPROVAL_STATUS_LABELS[status] ?? status;
}

const TOOL_CALL_STATUS_LABELS: Record<string, string> = {
  pending: "等待执行",
  running: "执行中",
  succeeded: "已执行",
  failed: "执行失败",
  unknown: "结果未知",
  denied: "已拒绝",
};

export function toolCallStatusLabel(status: string): string {
  return TOOL_CALL_STATUS_LABELS[status] ?? status;
}

const RISK_LABELS: Record<string, string> = {
  L0: "L0 只读",
  L1: "L1 外读",
  L2: "L2 需人工确认",
  L3: "L3 破坏性",
};

export function riskLabel(risk: string): string {
  return RISK_LABELS[risk] ?? risk;
}

const TOOL_LABELS: Record<string, string> = {
  import_document: "导入文档",
  export_report: "导出报告",
  delete_document: "删除文档",
  purge_run_data: "清理运行数据",
  query_facts: "查询事实",
  get_table_cells: "读取表格单元格",
  fetch_sec_xbrl: "读取 SEC XBRL",
  fetch_peer_filing: "读取同业申报",
  get_tool_receipt: "查询工具回执",
};

export function toolLabel(tool: string): string {
  return TOOL_LABELS[tool] ?? tool;
}

const SIGNOFF_DECISION_LABELS: Record<string, string> = {
  approve: "内容已批准",
  reject: "内容已拒绝",
  withdraw: "批准已撤回",
};

export function signoffDecisionLabel(decision: string): string {
  return SIGNOFF_DECISION_LABELS[decision] ?? decision;
}
