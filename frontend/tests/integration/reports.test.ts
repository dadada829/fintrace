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
import { fetchCitation, fetchClaim, fetchInputs, fetchReport, fetchReportState, fetchSourceFile, fetchSourceHtml, fetchSourcePdf } from "@/lib/api/reports";
import { parseReportPayload } from "@/lib/reports/payload";

interface Manifest {
  schema: string;
  principals: Record<string, { token: string; enabled: boolean; permissions: string[] }>;
  runs: Record<string, string[]>;
  report_grants?: Record<string, string[]>;
  report_export?: unknown;
  pdf_run_id?: string;
  input_sha256?: string;
  reader_run_id?: string;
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

function pdfRun(): string {
  if (!manifest.pdf_run_id) throw new Error("manifest 缺少 PDF 报告");
  return manifest.pdf_run_id;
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

  it("真实模型成文正文通过同一读取契约并覆盖六个业务章节", async (context) => {
    if (!manifest.reader_run_id) return context.skip("隔离环境尚未登记真实模型正文运行");
    const document = await fetchReport(manifest.reader_run_id, {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    const payload = parseReportPayload(document.payload);
    expect(payload.reader?.generation.mode).toBe("model");
    expect(payload.reader?.generation.status).toBe("validated");
    expect(payload.reader?.generation.actual_model).toBeTruthy();
    expect(payload.reader?.generation.usage.total_tokens).toBeGreaterThan(0);
    expect(payload.reader?.sections.map((section) => section.key)).toEqual([
      "scope",
      "executive_summary",
      "financial_analysis",
      "checks_and_findings",
      "unresolved",
      "methodology",
    ]);
    expect(payload.reader?.metrics.length).toBeGreaterThan(0);
    const allText = payload.reader?.sections
      .flatMap((section) => section.paragraphs.map((paragraph) => paragraph.text))
      .join(" ");
    expect(allText).toContain("Apple Inc.");
    expect(allText).toContain("百万美元");
    expect(allText).not.toMatch(/consolidated|million|claims|unassessed|degraded/);
    for (const section of payload.reader?.sections ?? []) {
      expect(section.paragraphs.length).toBeGreaterThan(0);
      for (const paragraph of section.paragraphs) {
        expect(paragraph.text.length).toBeGreaterThan(20);
        for (const claimId of paragraph.claim_ids) {
          expect(payload.report.claims.some((claim) => claim.claim_id === claimId)).toBe(true);
        }
      }
    }
  });

  it("当前主体可枚举已登记输入及服务端预算天花板", async () => {
    const inputs = await fetchInputs({ token: token("fe-owner"), baseUrl: origin });
    expect(inputs.length).toBeGreaterThan(0);
    const own = inputs.find((item) => item.input_sha256 === manifest.input_sha256);
    expect(own).toBeTruthy();
    expect(own?.budget_limits).toEqual({
      tokens: "0",
      tool_calls: "0",
      replans: "2",
    });
    expect(own?.periods.length).toBeGreaterThan(0);
    expect(own?.document_count).toBeGreaterThan(0);
  });

  it("HTML 引用经真实 API 返回目标单元格与稳定格身份", async () => {
    const document = await fetchReport(grantedRun(), {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    const payload = parseReportPayload(document.payload);
    const tableCitation = payload.report.citations.find(
      (item) => item.source.kind === "table_cell",
    );
    if (!tableCitation) throw new Error("expected table citation");
    const tableSource = tableCitation.source;
    if (tableSource.kind !== "table_cell") throw new Error("expected table source");
    const citationNo = payload.report.citations.indexOf(tableCitation) + 1;
    const source = await fetchSourceHtml(
      grantedRun(),
      tableSource.doc_id,
      citationNo,
      { token: token("fe-owner"), baseUrl: origin },
    );
    const target = source.target;
    expect(target.kind).toBe("table_cell");
    if (target.kind !== "table_cell") throw new Error("expected table target");
    expect(target.cell_id).toBe(tableSource.cell_id);
    expect(target.row).toBe(tableSource.row);
    expect(target.col).toBe(tableSource.col);
    expect(source.table?.cells.some((cell) => cell.cell_id === target.cell_id)).toBe(
      true,
    );
    expect(source.table?.cells.some((cell) => cell.row_span > 1 || cell.col_span > 1)).toBe(
      true,
    );
  });

  it("PDF 引用经真实 API 返回真实页码、bbox 与受保护原件", async () => {
    const document = await fetchReport(pdfRun(), {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    const payload = parseReportPayload(document.payload);
    const citation = payload.report.citations[0]!;
    if (citation.source.kind !== "table_cell") throw new Error("expected PDF table citation");
    const source = await fetchSourcePdf(pdfRun(), citation.source.doc_id, 1, {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    expect(source.page_count).toBe(136);
    expect(source.report_key).toBe(document.report_key);
    expect(source.report_artifact_id).toBe(document.artifact_id);
    expect(source.report_published_sha256).toBe(document.published_sha256);
    expect(source.report_bytes_sha256).toBe(document.bytes_sha256);
    expect(source.citation_no).toBe(1);
    expect(source.citation_id).toBe(citation.citation_id);
    expect(source.doc_id).toBe(citation.source.doc_id);
    expect(source.file_sha256).toBe(citation.source.file_sha256);
    expect(source.page.page_no).toBe(85);
    expect(source.page.width).toBe(594);
    expect(source.page.height).toBe(774);
    expect(source.target.precision).toBe("region");
    expect(source.target.page_no).toBe(85);
    expect(source.target.bbox).toEqual([
      expect.any(Number),
      expect.any(Number),
      expect.any(Number),
      expect.any(Number),
    ]);
    if (!source.target.bbox) throw new Error("expected bbox");
    expect(source.target.bbox[2]! - source.target.bbox[0]!).toBeGreaterThan(0);
    expect(source.target.bbox[3]! - source.target.bbox[1]!).toBeGreaterThan(0);
    const bytes = await fetchSourceFile(pdfRun(), citation.source.doc_id, {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    expect(bytes.byteLength).toBe(698480);
    expect(new TextDecoder().decode(bytes.slice(0, 5))).toBe("%PDF-");
    const denied = await failure(
      fetchSourcePdf(pdfRun(), citation.source.doc_id, 1, {
        token: token("fe-peer"),
        baseUrl: origin,
      }),
    );
    expect(denied.status).toBe(403);
  });

  it("直接数值从冻结输入解析指标名称，文档名与报告登记身份绑定", async () => {
    const document = await fetchReport(grantedRun(), {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    const payload = parseReportPayload(document.payload);
    const direct = payload.report.claims.find((claim) => claim.source_kind === "fact")!;
    const metric = document.claim_metrics.find((item) => item.claim_id === direct.claim_id);
    expect(metric?.metric_code).toBeTruthy();
    expect(metric?.metric_name).toBeTruthy();
    const detail = await fetchClaim(grantedRun(), direct.claim_id, {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    expect(detail.claim.metric_code).toBe(metric?.metric_code);
    expect(detail.claim.metric_name).toBe(metric?.metric_name);

    const documentIds = payload.report.analysis_scope.documents
      .map((item) => item.doc_id)
      .sort();
    expect(document.document_names.map((item) => item.doc_id).sort()).toEqual(documentIds);
    // 隔离环境未登记原件时文件名必须为空，不能补造。
    for (const item of document.document_names) {
      if (item.filename != null) expect(item.filename.length).toBeGreaterThan(0);
    }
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
    let unpublished: string | null = null;
    for (const runId of manifest.runs["fe-owner"] ?? []) {
      const access = await fetchReportState(runId, {
        token: token("fe-owner"),
        baseUrl: origin,
      });
      if (access.readAccess === "not_published") {
        unpublished = runId;
        break;
      }
    }
    expect(unpublished).not.toBeNull();
    const error = await failure(
      fetchReport(unpublished!, { token: token("fe-owner"), baseUrl: origin }),
    );
    expect(error.kind).toBe("not_found");
    const state = await fetchReportState(unpublished!, {
      token: token("fe-owner"),
      baseUrl: origin,
    });
    expect(state.readAccess).toBe("not_published");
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
