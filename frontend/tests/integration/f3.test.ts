/**
 * F3 真实 API 集成检查（隔离环境 + 同源代理入口）。
 *
 * 覆盖：创建者自动读取本人报告、审批列表/详情/历史、签核状态、冻结水位回放分页、
 * 全部尝试、费用与上下文审计读取。测试只读；不提交决定、不启动执行。
 */
import { readFileSync } from "node:fs";

import { beforeAll, describe, expect, it } from "vitest";

import { getApproval, getSignoff, listApprovals, listSignoffs } from "@/lib/api/approvals";
import { ApiError } from "@/lib/api/errors";
import type { ApprovalDetail } from "@/lib/api/schemas";
import {
  getReplayAttempts,
  getReplayPage,
  getRunCost,
  getStepContextAudits,
} from "@/lib/api/replay";
import { fetchReport, fetchReportState } from "@/lib/api/reports";
import { getRunSnapshot, listRuns } from "@/lib/api/runs";

interface Manifest {
  principals: Record<string, { token: string }>;
  runs: Record<string, string[]>;
  run_inputs?: Record<string, string>;
  fixture_runs?: { synthetic_replay?: { run_id: string; event_watermark: number } };
}

const manifestPath = process.env.FINTRACE_DEV_MANIFEST;
const origin = process.env.FINTRACE_WEB_ORIGIN ?? "http://127.0.0.1:3010";
let manifest: Manifest;
let options: { token: string; baseUrl: string; fetchImpl: typeof fetch };
let reportRun: string;
let syntheticRun: string;
let syntheticWatermark: number;

beforeAll(() => {
  if (!manifestPath) throw new Error("需要 FINTRACE_DEV_MANIFEST");
  manifest = JSON.parse(readFileSync(manifestPath, "utf-8"));
  const token = manifest.principals["fe-owner"]?.token;
  if (!token) throw new Error("manifest 缺少 fe-owner 令牌");
  reportRun =
    manifest.runs["fe-owner"]?.find(
      (runId) => manifest.run_inputs?.[runId] === "named",
    ) ?? "";
  const synthetic = manifest.fixture_runs?.synthetic_replay;
  if (!reportRun || !synthetic) throw new Error("manifest 缺少 named 报告或回放夹具");
  syntheticRun = synthetic.run_id;
  syntheticWatermark = synthetic.event_watermark;
  options = { token, baseUrl: origin, fetchImpl: fetch };
});

describe("创建者报告读取闭环", () => {
  it("列表中的报告可读状态与快照一致", async () => {
    const page = await listRuns({ limit: 100 }, options);
    const row = page.items.find((item) => item.run_id === reportRun);
    expect(row?.report_available).toBe(true);
    expect(row?.report_readable).toBe(true);
    expect(row?.report_read_access).toBe("granted");

    const state = await fetchReportState(reportRun, options);
    expect(state.readAccess).toBe("granted");
    expect(state.readable).toBe(true);
  });

  it("无需手工授权脚本即可读取正文", async () => {
    const report = await fetchReport(reportRun, options);
    expect(report.source_run_id).toBe(reportRun);
    expect(report.byte_size).toBeGreaterThan(0);
    expect(report.payload.report).toBeTruthy();
  });
});

describe("审批与签核真实读模型", () => {
  it("审批列表包含服务端真实字段", async () => {
    const page = await listApprovals(
      { statuses: ["pending", "approved", "denied", "expired", "invalidated"], limit: 100 },
      options,
    );
    expect(page.items.length).toBeGreaterThan(0);
    const first = page.items[0];
    if (!first) throw new Error("没有审批记录");
    expect(first.approval_id).toMatch(/^[0-9a-f-]{36}$/);
    expect(first.tool).toBeTruthy();
    expect(first.budget_scope).toBeTruthy();
    expect(typeof first.can_decide).toBe("boolean");
  });

  it("审批详情返回目标、范围、期限与只读历史", async () => {
    const page = await listApprovals(
      { statuses: ["pending", "approved", "denied", "expired", "invalidated"], limit: 100 },
      options,
    );
    let detail: ApprovalDetail | null = null;
    for (const item of page.items.slice(0, 5)) {
      try {
        detail = await getApproval(item.approval_id, options);
        break;
      } catch (error) {
        if (!(error instanceof ApiError) || error.kind !== "not_found") throw error;
      }
    }
    expect(detail).not.toBeNull();
    expect(detail!.history.length).toBeGreaterThan(0);
    expect(detail!.call.args_preview).toBeTruthy();
    expect(detail!.approval.expires_at).toBeTruthy();
    expect(detail!.decision_blockers).toBeInstanceOf(Array);
  });

  it("报告签核状态与历史可读，不依赖导出开关", async () => {
    const page = await listSignoffs({ limit: 100 }, options);
    expect(page.items.some((item) => item.run_id === reportRun)).toBe(true);
    const detail = await getSignoff(reportRun, options);
    expect(detail.item.can_read).toBe(true);
    expect(detail.item.bytes_sha256).toMatch(/^[0-9a-f]{64}$/);
    if (detail.item.current_decision) {
      expect(detail.history.length).toBeGreaterThan(0);
    }
  });
});

describe("冻结水位回放、费用与上下文", () => {
  it("超过 2000 事件按冻结水位分页且尝试保留", async () => {
    expect(syntheticWatermark).toBeGreaterThan(2000);
    const first = await getReplayPage(syntheticRun, { limit: 50 }, options);
    expect(first.watermark).toBe(syntheticWatermark);
    expect(first.event_total).toBe(syntheticWatermark);
    expect(first.timeline.length).toBe(50);
    expect(first.next_cursor).toBeTruthy();

    const second = await getReplayPage(
      syntheticRun,
      { cursor: first.next_cursor, limit: 50 },
      options,
    );
    expect(second.watermark).toBe(first.watermark);
    expect(second.event_total).toBe(first.event_total);
    const firstIds = new Set(first.timeline.map((item) => item.event_id));
    expect(second.timeline.some((item) => firstIds.has(item.event_id))).toBe(false);

    const attempts = await getReplayAttempts(syntheticRun, syntheticWatermark, options);
    expect(attempts.incomplete).toBe(false);
    expect(attempts.attempts.map((item) => item.status)).toEqual(["failed", "succeeded"]);
  });

  it("费用与上下文审计按只读投影返回", async () => {
    const cost = await getRunCost(syntheticRun, options);
    expect(cost.schema_version).toBe("p7-cost-read-v1");
    expect(cost.budget.limits).toBeTruthy();
    expect(cost.currency_totals).toEqual([]);
    expect(cost.notes).toBeInstanceOf(Array);

    const snapshot = await getRunSnapshot(reportRun, options);
    expect(snapshot.context_audit.audit_count).toBeGreaterThanOrEqual(0);
    const step = snapshot.steps[0];
    if (!step) throw new Error("报告任务缺少步骤");
    await expect(
      getStepContextAudits(reportRun, step.step_id, options),
    ).rejects.toMatchObject({ kind: "not_found" });
  });
});
