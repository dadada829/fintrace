/**
 * F2 任务页静态渲染测试（服务端渲染，无 DOM 依赖）。
 * 重点：状态/阶段/事件/操作只来自服务端字段；失败与空态不互相冒充。
 */
import { createElement } from "react";
import { readFileSync } from "node:fs";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { EventTimeline } from "@/features/tasks/EventTimeline";
import { LiveIndicator } from "@/features/tasks/LiveIndicator";
import { RunActions } from "@/features/tasks/RunActions";
import { StepsTable } from "@/features/tasks/StepsTable";
import { TaskHeader } from "@/features/tasks/TaskHeader";
import { DeliveryOverview } from "@/features/tasks/TaskDetail";
import { WorkflowPanel } from "@/features/tasks/WorkflowPanel";
import { ApiError } from "@/lib/api/errors";
import type { RunSnapshot } from "@/lib/api/schemas";
import type { LiveState } from "@/lib/tasks/live";
import { initialLiveState } from "@/lib/tasks/live";
import { parseReportPayload } from "@/lib/reports/payload";

const NOW = "2026-11-04T10:00:00+00:00";

/** 静态渲染不会点击按钮；回调只用于满足类型。 */
const unusedCommand = async () => ({
  kind: "failed" as const,
  error: new ApiError({ kind: "unavailable", message: "静态渲染未调用" }),
});

function snapshot(overrides: Partial<RunSnapshot> = {}): RunSnapshot {
  return {
    schema_version: "p7-run-read-v1",
    run_id: "8a1d5f7c-0d1e-4a3b-9c2f-6b5a4d3e2f10",
    kind: "due_diligence",
    status: "running",
    created_at: NOW,
    updated_at: NOW,
    trace_id: "trace-1",
    consumption_stopped: false,
    lease_held: false,
    budget_limits: { tokens: "0", tool_calls: "0", replans: "2" },
    budget_snapshot: {
      tokens: { limit: "0", spent: "0", reserved: "0", released: "0", available: "0" },
      tool_calls: { limit: "0", spent: "0", reserved: "0", released: "0", available: "0" },
      replans: { limit: "2", spent: "1", reserved: "0", released: "0", available: "1" },
    },
    event_watermark: 4,
    steps: [
      {
        step_id: "11111111-1111-4111-8111-111111111111",
        step_seq: 0,
        logical_step_id: "workflow/bootstrap",
        operation: "workflow.control@1",
        status: "succeeded",
        attempt: 1,
        error: null,
        started_at: NOW,
        finished_at: NOW,
      },
    ],
    workflow: {
      phase: "state_executor",
      version: 7,
      block_reason: null,
      states: [
        {
          state_id: "22222222-2222-4222-8222-222222222222",
          kind: "analysis",
          status: "running",
          inner_phase: "step_executor",
        },
      ],
    },
    report: { state: "not_published", readable: false, read_access: "not_published" },
    context_audit: { enabled: null, policy_version: null, template_version: null, audit_count: 0 },
    allowed_operations: ["cancel"],
    ...overrides,
  };
}

function live(overrides: Partial<LiveState> = {}): LiveState {
  return {
    ...initialLiveState("8a1d5f7c-0d1e-4a3b-9c2f-6b5a4d3e2f10"),
    phase: "connected",
    snapshot: snapshot(),
    cursor: 4,
    watermark: 4,
    lastSyncedAt: NOW,
    ...overrides,
  };
}

function render(element: ReturnType<typeof createElement>): string {
  return renderToStaticMarkup(element);
}

describe("任务详情渲染", () => {
  it("调用结果未知时明确提示等待核对，不把预留额度当已确认消费", () => {
    const current = snapshot();
    const html = render(createElement(TaskHeader, {
      snapshot: { ...current, workflow: { ...current.workflow!, block_reason: "unconfirmed_calls" } },
    }));
    expect(html).toContain("等待调用核对");
    expect(html).toContain("不是已确认用量");
    expect(html).toContain("避免重复创建同一任务");
    expect(html).not.toContain("阅读已发布报告");
  });

  it("执行中的任务显示状态，不给出正式报告入口", () => {
    const html = render(createElement(TaskHeader, { snapshot: snapshot() }));
    expect(html).toContain("执行中");
    expect(html).toContain("财务尽调");
    expect(html).not.toContain("/reports/");
    const overview = render(createElement(DeliveryOverview, { snapshot: snapshot(), delivery: null }));
    expect(overview).toContain("尚未发布");
    expect(overview).not.toContain("/reports/");
  });

  it("已发布但无 reader 的历史产物只给底稿入口", () => {
    const payload = parseReportPayload(JSON.parse(readFileSync(new URL("./fixtures/p5-report-v3-dev.json", import.meta.url), "utf-8")));
    const current = snapshot({
      status: "succeeded",
      report: { state: "published", readable: true, read_access: "granted", version: 2 },
    });
    const overview = render(createElement(DeliveryOverview, { snapshot: current, delivery: { phase: "ready", payload } }));
    expect(overview).toContain("/reports/8a1d5f7c-0d1e-4a3b-9c2f-6b5a4d3e2f10");
    expect(overview).toContain("查看规则底稿");
    expect(overview).not.toContain("打开报告");
    const failed = render(createElement(DeliveryOverview, {
      snapshot: current,
      delivery: { phase: "error", message: "正文校验失败" },
    }));
    expect(failed).toContain("正文校验失败");
    expect(failed).not.toContain("/reports/");
  });

  it("工作流阶段与阻塞原因按服务端字段展示", () => {
    const html = render(
      createElement(WorkflowPanel, {
        workflow: {
          phase: "suspended",
          version: 9,
          block_reason: "engine_version_unavailable",
          states: [],
        },
      }),
    );
    expect(html).toContain("已挂起");
    expect(html).toContain("引擎版本不可用，已挂起");
    expect(html).toContain("v9");
    expect(html).toContain("服务端尚未返回工作流状态行");
  });

  it("没有工作流时不伪造阶段", () => {
    const html = render(createElement(WorkflowPanel, { workflow: null }));
    expect(html).toContain("没有提供服务端工作流进度");
    expect(html).not.toContain("已完成");
  });

  it("步骤表展示状态与错误，空列表不显示为“没有任务”", () => {
    const html = render(createElement(StepsTable, { steps: snapshot().steps }));
    expect(html).toContain("workflow/bootstrap");
    expect(html).toContain("已成功");
    const empty = render(createElement(StepsTable, { steps: [] }));
    expect(empty).toContain("尚未返回步骤记录");
    expect(empty).not.toContain("没有任务");
  });

  it("实时状态区分已连接与非实时，重连中保留最后同步时间", () => {
    const connected = render(
      createElement(LiveIndicator, { state: live(), onReconnect: () => {} }),
    );
    expect(connected).toContain("实时已连接");
    expect(connected).not.toContain("不是实时状态");

    const reconnecting = render(
      createElement(LiveIndicator, {
        state: live({
          phase: "reconnecting",
          retryAttempt: 2,
          failure: { kind: "network", message: "连接中断", traceId: null },
        }),
        onReconnect: () => {},
      }),
    );
    expect(reconnecting).toContain("重连中（第 2 次）");
    expect(reconnecting).toContain("不是实时状态");
    expect(reconnecting).toContain("最后同步");
  });

  it("撤权后明确标注内容已清除", () => {
    const html = render(
      createElement(LiveIndicator, {
        state: live({ phase: "stopped", stopReason: "authorization_changed", cleared: true }),
      }),
    );
    expect(html).toContain("权限已撤销");
    expect(html).toContain("已清除");
  });

  it("事件时间标明服务端时间与本地接收时间", () => {
    const html = render(
      createElement(EventTimeline, {
        events: [
          {
            event_id: 3,
            type: "step_started",
            payload: { logical_step_id: "workflow/bootstrap" },
            created_at: NOW,
            received_at: NOW,
          },
          {
            event_id: 4,
            type: "run_succeeded",
            payload: {},
            created_at: null,
            received_at: NOW,
          },
        ],
        watermark: 4,
        historyLimitReached: false,
      }),
    );
    expect(html).toContain("#3");
    expect(html).toContain("步骤开始");
    expect(html).toContain("workflow/bootstrap");
    expect(html).toContain("任务成功");
    expect(html).toContain("接收于");
    expect(html).toContain("（本地）");
  });

  it("操作按钮只按 allowed_operations 展示，终态不给写操作", () => {
    const running = render(
      createElement(RunActions, {
        snapshot: snapshot({ allowed_operations: ["cancel", "resume"], workflow: { phase: "suspended", version: 7 } }),
        onCancel: unusedCommand,
        onResume: unusedCommand,
        onRefresh: () => {},
      }),
    );
    expect(running).toContain("取消任务");
    expect(running).toContain("恢复后台任务");

    const terminal = render(
      createElement(RunActions, {
        snapshot: snapshot({ status: "succeeded", allowed_operations: [] }),
        onCancel: unusedCommand,
        onResume: unusedCommand,
        onRefresh: () => {},
      }),
    );
    expect(terminal).toContain("已进入终态，没有可用的写操作");
    expect(terminal).not.toContain("取消任务");
    expect(terminal).not.toContain("恢复后台任务");
  });

  it("已登记取消时按钮禁用并说明等待收敛", () => {
    const html = render(
      createElement(RunActions, {
        snapshot: snapshot({
          cancel_requested_at: NOW,
          allowed_operations: ["cancel"],
        }),
        onCancel: unusedCommand,
        onResume: unusedCommand,
        onRefresh: () => {},
      }),
    );
    expect(html).toContain("已登记取消，等待确认");
    expect(html).toContain("disabled");
  });
});
