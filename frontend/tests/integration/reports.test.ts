/**
 * F1a 真实 API 集成检查：经 Next.js 同源入口读取隔离环境中的真实已发布报告。
 *
 * 前置：scripts/p7_frontend_dev_stack.py setup / serve / seed-runs / grant-reports，
 * 以及 `npm run build && npm run start`。
 * 环境变量：
 *   FINTRACE_DEV_MANIFEST  隔离环境 manifest 路径（含测试主体令牌，令牌不输出）
 *   FINTRACE_WEB_ORIGIN    同源入口，默认 http://127.0.0.1:3000
 */
import { readFileSync } from "node:fs";

import { beforeAll, describe, expect, it } from "vitest";

import { ApiError } from "@/lib/api/errors";
import { fetchCitation, fetchClaim, fetchReport, fetchReportState } from "@/lib/api/reports";
import { parseReportPayload } from "@/lib/reports/payload";

interface Manifest {
  schema: string;
  principals: Record<string, { token: string; enabled: boolean; permissions: string[] }>;
  runs: Record<string, string[]>;
  report_grants?: Record<string, string[]>;
  report_export?: unknown;
}

const manifestPath = process.env.FINTRACE_DEV_MANIFEST;
const origin = process.env.FINTRACE_WEB_ORIGIN ?? "http://127.0.0.1:3000";
let manifest: Manifest;

function token(name: string): string {
  const value = manifest.principals[name]?.token;
  if (!value) throw new Error(`manifest 缺少主体 ${name}`);
  return value;
}

function grantedRun(): string {
  const granted = manifest.report_grants?.["fe-owner"];
  if (!granted || granted.length === 0) throw new Error("manifest 缺少已授权报告登记");
  return granted[0]!;
}

async function failure(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (error) {
    expect(error).toBeInstanceOf(ApiError);
    return error as ApiError;
  }
  throw new Error("预期失败");
}

beforeAll(() => {
  if (!manifestPath) throw new Error("需要 FINTRACE_DEV_MANIFEST");
  manifest = JSON.parse(readFileSync(manifestPath, "utf-8")) as Manifest;
  expect(manifest.schema).toMatch(/^p7_fe_dev_[0-9a-f]{32}$/);
  expect(manifest.report_grants?.["fe-owner"]?.length).toBeGreaterThan(0);
  // 读取报告不依赖报告导出执行：隔离环境没有配置 report_export。
  expect(manifest.report_export).toBeUndefined();
});

describe("读取真实已发布报告", () => {
  it("fe-owner 经同源入口读取本人已发布报告，响应通过运行时契约", async () => {
    const document = await fetchReport(grantedRun(), {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    expect(document.source_run_id).toBe(grantedRun());
    expect(document.published_sha256).toMatch(/^[0-9a-f]{64}$/);
    expect(document.bytes_sha256).toMatch(/^[0-9a-f]{64}$/);
    expect(document.byte_size).toBeGreaterThan(0);
    expect(document.version).toBeGreaterThanOrEqual(0);

    const payload = parseReportPayload(document.payload);
    expect(payload.report.schema_version).toMatch(/^p5-diligence-report-v[23]$/);
    expect(["completed", "degraded"]).toContain(payload.report.status);
    expect(payload.report.claims.length).toBeGreaterThan(0);
    expect(payload.report.citations.length).toBeGreaterThan(0);
    expect(payload.report.sections.length).toBeGreaterThan(0);
    expect(payload.markdown).toContain("# 尽调报告");
  });

  it("计算依赖按 (runId, claimId) 读取，输入值保持字符串", async () => {
    const document = await fetchReport(grantedRun(), {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    const payload = parseReportPayload(document.payload);
    const claim = payload.report.claims.find((item) => item.source_kind === "fact")!;
    const detail = await fetchClaim(grantedRun(), claim.claim_id, {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    expect(detail.claim.claim_id).toBe(claim.claim_id);
    expect(detail.run_id).toBe(grantedRun());
    expect(detail.claim.value).toBe(claim.value);
    expect(detail.claim.source).not.toBeNull();
    expect(typeof detail.claim.source?.raw_text).toBe("string");
  });

  it("派生值展开后保留角色与全部输入事实", async () => {
    const document = await fetchReport(grantedRun(), {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    const payload = parseReportPayload(document.payload);
    const derived = payload.report.claims.find(
      (item) => item.source_kind === "calculation" && item.inputs.length > 0,
    )!;
    const detail = await fetchClaim(grantedRun(), derived.claim_id, {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    expect(detail.claim.inputs.length).toBe(derived.inputs.length);
    expect(detail.claim.formula_id).toBe(derived.formula_id);
    for (const input of detail.claim.inputs) {
      expect(input.role.length).toBeGreaterThan(0);
      expect(typeof input.value).toBe("string");
      expect(input.fact_id).toMatch(/^[0-9a-f-]{36}$/);
    }
  });

  it("引用读取返回引用对象与关联数值", async () => {
    const document = await fetchReport(grantedRun(), {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    const payload = parseReportPayload(document.payload);
    const citation = payload.report.citations[0]!;
    const detail = await fetchCitation(grantedRun(), citation.citation_id, {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    expect(detail.citation_id).toBe(citation.citation_id);
    expect(detail.report_sha256).toBe(document.published_sha256);
    expect(detail.citation).toMatchObject({ citation_id: citation.citation_id });
    expect(detail.claims.length).toBeGreaterThan(0);
  });

  it("尚未发布的 run：报告 404，但快照状态可区分 not_published", async () => {
    const canceled = manifest.runs["fe-owner"]!.find(
      (runId) => !(manifest.report_grants?.["fe-owner"] ?? []).includes(runId),
    )!;
    const error = await failure(
      fetchReport(canceled, { token: token("fe-owner"), baseUrl: origin }),
    );
    expect(error.kind).toBe("not_found");
    const state = await fetchReportState(canceled, {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    expect(["not_published", "unregistered"]).toContain(state);
  });
});

describe("报告授权与资源隔离", () => {
  it("有报告全局能力但无该报告 read 授权 → 404（不泄露存在性）", async () => {
    const error = await failure(
      fetchReport(grantedRun(), { token: token("fe-reader"), baseUrl: origin }),
    );
    expect(error.kind).toBe("not_found");
    expect(error.status).toBe(404);
  });

  it("跨主体读取他人报告 → 与随机 UUID 同为拒绝，不可区分", async () => {
    const crossed = await failure(
      fetchReport(grantedRun(), { token: token("fe-peer"), baseUrl: origin }),
    );
    const random = await failure(
      fetchReport(crypto.randomUUID(), { token: token("fe-peer"), baseUrl: origin }),
    );
    // fe-peer 缺少 view_report_content：两个请求都在能力检查阶段被拒（403），
    // 无法据此枚举他人报告是否存在。
    expect(crossed.status).not.toBe(200);
    expect(crossed.kind).toBe(random.kind);
    expect(crossed.status).toBe(random.status);
  });

  it("缺少 view_report_content → 403（不是 404）", async () => {
    const error = await failure(
      fetchReport(grantedRun(), { token: token("fe-no-run"), baseUrl: origin }),
    );
    expect(error.kind).toBe("forbidden");
    expect(error.status).toBe(403);
  });

  it("跨 run 的 claim/citation 不能读取", async () => {
    const document = await fetchReport(grantedRun(), {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    const payload = parseReportPayload(document.payload);
    const claimId = payload.report.claims[0]!.claim_id;
    const peerRun = manifest.runs["fe-peer"]![0]!;
    const claimError = await failure(
      fetchClaim(peerRun, claimId, { token: token("fe-owner"), baseUrl: origin }),
    );
    expect(claimError.kind).toBe("not_found");
    const citationError = await failure(
      fetchCitation(grantedRun(), crypto.randomUUID(), {
        token: token("fe-owner"),
        baseUrl: origin,
      }),
    );
    expect(citationError.kind).toBe("not_found");
  });

  it("匿名读取 → 401", async () => {
    const response = await fetch(`${origin}/api/v1/p7/runs/${grantedRun()}/report`, {
      redirect: "manual",
    });
    expect(response.status).toBe(401);
  });
});
