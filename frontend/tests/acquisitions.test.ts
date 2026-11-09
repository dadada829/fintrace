import { describe, expect, it, vi } from "vitest";

import {
  acquisitionStatus,
  canConfirm,
  isWaiting,
  progressStep,
} from "@/features/acquisitions/model";
import {
  acquisitionSchema,
  candidatesSchema,
  createAcquisition,
  getAcquisitionEvents,
  listAcquisitions,
  type Acquisition,
  type Candidates,
} from "@/lib/api/acquisitions";

const ID = "a91c0b3d-3065-4e6e-90b5-8c852a1a57c3";
const NOW = "2026-11-09T00:00:00Z";
function job(overrides: Partial<Acquisition> = {}): Acquisition {
  return {
    acquisition_id: ID,
    request_id: ID,
    run_id: ID,
    issuer_name: "示例公司（合成测试）",
    intent: {
      issuer: { namespace: "cn-sse", value: "600000" },
      fiscal_year: 2024,
      as_of: NOW,
    },
    stage: "awaiting_confirmation",
    reason: null,
    version: 3,
    run_status: "running",
    cancel_requested: false,
    created_at: NOW,
    processing_policy: "parse_only",
    access_granted: false,
    consumption_allowed: false,
    consumption_reason: null,
    confirmation: null,
    doc_id: null,
    ingest_job_id: null,
    binding_status: null,
    verification: null,
    ...overrides,
  };
}
function candidates(): Candidates {
  const eligible = ["original", "revised"].map((kind, i) => ({
    candidate_id: String(i),
    source_record_sha256: String(i).repeat(64),
    title: `合成年度报告 ${i}`,
    fiscal_year: 2024,
    disclosed_at: NOW,
    revision_kind: kind as "original" | "revised",
    attachment_id: String(i),
  }));
  return {
    acquisition_id: ID,
    version: 3,
    discovery: { coverage_complete: true, candidates: eligible },
    eligible,
    selection: {
      status: "awaiting_confirmation",
      reason: "multiple eligible full texts",
    },
  };
}
function response(data: unknown) {
  return new Response(
    JSON.stringify({
      code: "OK",
      message: "success",
      data,
      trace_id: "synthetic",
    }),
    { status: 200 },
  );
}

describe("年报获取状态与确认", () => {
  it("完整、同版本的多个合格候选可供选择", () => {
    expect(canConfirm(job(), candidates())).toBe(true);
    expect(candidatesSchema.parse(candidates()).eligible).toHaveLength(2);
  });
  it.each(["succeeded", "failed", "canceled"] as const)(
    "终态 %s 不提供确认且停止轮询",
    (run_status) => {
      const current = job({ run_status });
      expect(canConfirm(current, candidates())).toBe(false);
      expect(isWaiting(current)).toBe(true);
    },
  );
  it("取消中、已有绑定或决定的任务不再提供确认", () => {
    for (const patch of [
      { cancel_requested: true },
      { binding_status: "bytes_verified" },
      {
        confirmation: { actor: "test", reason: "合成决定", confirmed_at: NOW },
      },
    ]) {
      expect(canConfirm(job(patch), candidates())).toBe(false);
    }
  });
  it("缺页、版本变化、非多候选都不提供确认", () => {
    const current = candidates();
    expect(canConfirm(job({ version: 4 }), current)).toBe(false);
    expect(
      canConfirm(job(), {
        ...current,
        discovery: { ...current.discovery!, coverage_complete: false },
      }),
    ).toBe(false);
    expect(
      canConfirm(job(), { ...current, eligible: current.eligible.slice(0, 1) }),
    ).toBe(false);
  });
  it("同公告证据摘要冲突保留待核对", () => {
    const current = candidates();
    current.discovery!.candidates.push({
      ...current.eligible[0]!,
      source_record_sha256: "f".repeat(64),
    });
    expect(canConfirm(job(), current)).toBe(false);
  });
  it.each(["paused", "awaiting_confirmation"])("%s 仅手动刷新", (stage) => {
    expect(isWaiting(job({ stage }))).toBe(true);
  });
  it("来源停用保留原件历史，状态不声称可消费", () => {
    expect(
      acquisitionStatus(
        job({
          stage: "completed",
          run_status: "succeeded",
          access_granted: true,
          consumption_allowed: false,
        }),
      ),
    ).toBe("来源暂不可用");
  });
  it("失败与正在取消优先显示", () => {
    expect(acquisitionStatus(job({ run_status: "failed" }))).toBe("获取失败");
    expect(acquisitionStatus(job({ cancel_requested: true }))).toBe("正在取消");
  });
  it.each([
    ["accepted", 0],
    ["download", 1],
    ["ingest_wait", 2],
    ["content_verification", 3],
    ["completed", 4],
  ] as const)("阶段 %s 对应进度 %s", (stage, expected) => {
    expect(
      progressStep(job({ stage, ingest_job_id: expected >= 2 ? ID : null })),
    ).toBe(expected);
  });
});

describe("年报获取响应与请求", () => {
  it("列表和详情必须携带可见公司名与消费资格", () => {
    expect(acquisitionSchema.parse(job()).issuer_name).toContain("示例公司");
    const missing: Partial<Acquisition> = job();
    delete missing.issuer_name;
    expect(acquisitionSchema.safeParse(missing).success).toBe(false);
  });
  it("列表固定读取本人最近 50 条", async () => {
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValue(
      response({ acquisitions: [job()], limit: 50 }),
    );
    const result = await listAcquisitions({
      token: "synthetic-only",
      fetchImpl,
    });
    expect(fetchImpl.mock.calls[0]?.[0]).toBe(
      "/api/v1/report-acquisitions?limit=50",
    );
    expect(result.acquisitions).toHaveLength(1);
  });
  it("创建请求保留调用者冻结的请求标识与范围，不自动重发", async () => {
    const fetchImpl = vi
      .fn<typeof fetch>()
      .mockRejectedValue(new TypeError("synthetic disconnect"));
    const input = {
      request_id: ID,
      issuer: job().intent.issuer,
      fiscal_year: 2024,
    };
    await expect(
      createAcquisition(input, { token: "synthetic-only", fetchImpl }),
    ).rejects.toMatchObject({ kind: "network" });
    expect(fetchImpl).toHaveBeenCalledTimes(1);
    expect(JSON.parse(String(fetchImpl.mock.calls[0]?.[1]?.body))).toEqual(
      input,
    );
  });
  it("处理记录沿持久游标分页", async () => {
    const fetchImpl = vi
      .fn<typeof fetch>()
      .mockResolvedValue(response({ events: [], next_cursor: 123 }));
    expect(
      (
        await getAcquisitionEvents(ID, 123, {
          token: "synthetic-only",
          fetchImpl,
        })
      ).next_cursor,
    ).toBe(123);
    expect(fetchImpl.mock.calls[0]?.[0]).toBe(
      `/api/v1/report-acquisitions/${ID}/events?after=123&limit=100`,
    );
  });
});
