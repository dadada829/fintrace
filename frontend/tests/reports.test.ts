/**
 * F1a 报告契约与客户端回归测试。
 *
 * - 真实发布 payload（由已曝光的 P5 开发夹具生成）必须能通过前端 zod 校验；
 * - `fetchClaim/fetchCitation/fetchReport` 的 URL 必须把 runId 放在 claimId 之前
 *   （两者都是 UUID，传反只会静默请求另一个 run 的资源）；
 * - 金额/比例保持字符串，scale 只作为倍数标注，不执行乘法。
 */
import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { fetchCitation, fetchClaim, fetchReport } from "@/lib/api/reports";
import { claimDocumentSchema, reportDocumentSchema } from "@/lib/api/schemas";
import {
  isSupportedReportPayloadVersion,
  parseReportPayload,
  reportPayloadVersion,
} from "@/lib/reports/payload";
import { parseInline, parseReportMarkdown } from "@/lib/reports/markdown";
import {
  measureName,
  measureText,
  periodText,
  scaleText,
  unitLabel,
  valueText,
} from "@/lib/reports/labels";

const FIXTURE = JSON.parse(
  readFileSync(path.join(import.meta.dirname, "fixtures", "p5-report-v3-dev.json"), "utf-8"),
) as Record<string, unknown>;

const RUN_ID = "11111111-1111-4111-8111-111111111111";
const CLAIM_ID = "22222222-2222-4222-8222-222222222222";
const CITATION_ID = "33333333-3333-4333-8333-333333333333";
const ARTIFACT_ID = "44444444-4444-4444-8444-444444444444";
const SHA = "a".repeat(64);

const claimView = {
  claim_id: CLAIM_ID,
  value: "391035",
  unit: "currency",
  scale: 1,
  currency: "USD",
  period: { kind: "duration", start: "2024-09-29", end: "2025-09-27" },
  source_kind: "calculation",
  source_id: null,
  formula_id: "p5-rule:R04:tolerance",
  formula_version: "2",
  inputs: [],
  source: null,
  source_kind_detail: null,
  citation_ids: [],
  incomplete: false,
  missing_fact_ids: [],
};

function envelope(data: unknown): Response {
  return new Response(JSON.stringify({ code: "OK", message: "ok", data }), {
    status: 200,
    headers: { "content-type": "application/json" },
  });
}

function recordingFetch(body: unknown): { fetchImpl: typeof fetch; calls: string[] } {
  const calls: string[] = [];
  const fetchImpl: typeof fetch = async (input) => {
    calls.push(String(input));
    return envelope(body);
  };
  return { fetchImpl, calls };
}

describe("真实发布 payload", () => {
  const parsed = parseReportPayload(FIXTURE);

  it("通过前端运行时契约并保留版本/状态", () => {
    expect(parsed.report.schema_version).toBe("p5-diligence-report-v3");
    expect(parsed.report.status).toBe("degraded");
    expect(reportPayloadVersion(FIXTURE)).toBe("p5-diligence-report-v3");
    expect(isSupportedReportPayloadVersion(parsed.report.schema_version)).toBe(true);
  });

  it("保留真实数量与“没有已核实发现”的事实", () => {
    expect(parsed.report.claims.length).toBe(41);
    expect(parsed.report.citations.length).toBe(23);
    expect(parsed.report.findings).toEqual([]);
    expect(parsed.report.hypotheses).toEqual([]);
    expect(parsed.markdown).toContain("# 尽调报告");
  });

  it("金额与指标保持十进制字符串", () => {
    for (const claim of parsed.report.claims) {
      expect(typeof claim.value).toBe("string");
      expect(claim.value).toMatch(/^-?\d+(\.\d+)?$/);
      expect(claim.scale).toBeGreaterThan(0);
    }
    for (const rule of parsed.report.rules) {
      for (const measure of rule.measures) {
        expect(typeof measure.value).toBe("string");
        expect(measure.value).toMatch(/^-?\d+(\.\d+)?$/);
      }
    }
    const direct = parsed.report.claims.find((claim) => claim.scale === 1000000);
    expect(direct?.unit).toBe("million");
    expect(direct?.value).toBe("383285");
  });

  it("拒绝未知载荷版本，不猜字段", () => {
    const bumped = {
      ...FIXTURE,
      report: { ...(FIXTURE.report as object), schema_version: "p5-diligence-report-v4" },
    };
    expect(isSupportedReportPayloadVersion("p5-diligence-report-v4")).toBe(false);
    expect(() => parseReportPayload(bumped)).toThrow();
  });

  it("结构偏差显式失败", () => {
    const broken = {
      ...FIXTURE,
      report: { ...(FIXTURE.report as object), claims: undefined },
    };
    expect(() => parseReportPayload(broken)).toThrow(/claims/);
  });
});

describe("报告读取客户端的参数顺序", () => {
  it("fetchClaim 使用 /runs/{runId}/claims/{claimId}", async () => {
    const { fetchImpl, calls } = recordingFetch({
      schema_version: "p7-claim-read-v1",
      run_id: RUN_ID,
      report_sha256: SHA,
      claim: claimView,
    });
    const document = await fetchClaim(RUN_ID, CLAIM_ID, { token: "t", fetchImpl });
    expect(document.claim.claim_id).toBe(CLAIM_ID);
    expect(calls).toEqual([`/api/v1/p7/runs/${RUN_ID}/claims/${CLAIM_ID}`]);
  });

  it("fetchCitation 使用 /runs/{runId}/citations/{citationId}", async () => {
    const { fetchImpl, calls } = recordingFetch({
      schema_version: "p7-claim-read-v1",
      run_id: RUN_ID,
      report_sha256: SHA,
      citation_id: CITATION_ID,
      citation: { citation_id: CITATION_ID },
      claims: [claimView],
      finding_ids: [],
      incomplete: false,
    });
    const view = await fetchCitation(RUN_ID, CITATION_ID, { token: "t", fetchImpl });
    expect(view.citation_id).toBe(CITATION_ID);
    expect(calls).toEqual([`/api/v1/p7/runs/${RUN_ID}/citations/${CITATION_ID}`]);
  });

  it("fetchReport 使用 /runs/{runId}/report", async () => {
    const { fetchImpl, calls } = recordingFetch({
      schema_version: "p7-report-read-v1",
      source_run_id: RUN_ID,
      report_key: `${RUN_ID}/${ARTIFACT_ID}`,
      artifact_id: ARTIFACT_ID,
      published_sha256: SHA,
      bytes_sha256: "b".repeat(64),
      byte_size: 1024,
      version: 1,
      decision_id: null,
      payload: FIXTURE,
    });
    const document = await fetchReport(RUN_ID, { token: "t", fetchImpl });
    expect(document.source_run_id).toBe(RUN_ID);
    expect(calls).toEqual([`/api/v1/p7/runs/${RUN_ID}/report`]);
  });

  it("claim 契约拒绝缺少 period 的响应", () => {
    expect(() =>
      claimDocumentSchema.parse({
        schema_version: "p7-claim-read-v1",
        run_id: RUN_ID,
        report_sha256: SHA,
        claim: { ...claimView, period: undefined },
      }),
    ).toThrow();
    expect(() =>
      reportDocumentSchema.parse({
        schema_version: "p7-report-read-v1",
        source_run_id: RUN_ID,
        report_key: "k",
        artifact_id: ARTIFACT_ID,
        published_sha256: SHA,
        bytes_sha256: SHA,
        byte_size: 1,
        version: 1,
        payload: {},
      }),
    ).not.toThrow();
  });
});

describe("展示格式不改变权威数值", () => {
  it("金额按单位与币种展示，scale 只标注倍数", () => {
    expect(valueText("383285", "million", "USD")).toBe("383,285 million USD");
    expect(valueText("391035", "currency", "USD")).toBe("391,035 USD");
    expect(scaleText(1000000)).toBe("单位倍数 ×1,000,000");
    expect(scaleText(1)).toBe("");
    expect(unitLabel("currency")).toBe("");
    expect(measureText("0", "currency")).toBe("0 金额");
    expect(measureName("residual")).toBe("残差");
    expect(measureName("custom_measure")).toBe("custom_measure");
    expect(periodText({ kind: "duration", start: "2024-09-29", end: "2025-09-27" })).toBe(
      "2024-09-29 至 2025-09-27",
    );
    expect(periodText({ kind: "point_in_time", start: null, end: "2025-09-27" })).toBe(
      "时点 2025-09-27",
    );
  });
});

describe("报告正文解析（p5-markdown-v1 子集）", () => {
  const markdown = [
    "# 尽调报告",
    "",
    '<a id="claim-038e6ae2-b03d-546c-9213-31f445d0686f"></a>',
    "## 勾稽",
    "",
    "- R01 / `2024-09-28`：clear；说明",
    "  - [391035](#claim-038e6ae2-b03d-546c-9213-31f445d0686f) USD",
    "",
    "方法与限制段落。",
  ].join("\n");

  it("解析标题、列表层级与段落，剥离原始锚点行", () => {
    const blocks = parseReportMarkdown(markdown);
    expect(blocks[0]).toEqual({ kind: "heading", level: 2, text: "尽调报告" });
    expect(blocks.some((block) => block.kind === "heading" && block.level === 3)).toBe(true);
    const list = blocks.find((block) => block.kind === "list");
    expect(list && list.kind === "list" ? list.items : []).toEqual([
      { depth: 0, text: "R01 / `2024-09-28`：clear；说明" },
      { depth: 1, text: "[391035](#claim-038e6ae2-b03d-546c-9213-31f445d0686f) USD" },
    ]);
    expect(
      blocks.some((block) => block.kind === "paragraph" && block.text === "方法与限制段落。"),
    ).toBe(true);
    expect(markdown).toContain('<a id="claim-');
  });

  it("段内 code/粗体/同页锚点可识别，外部链接不导航", () => {
    const tokens = parseInline("`code` 与 [391035](#claim-x) 和 [外链](https://x.test) 以及 **重点**");
    expect(tokens.filter((token) => token.kind === "code")).toHaveLength(1);
    expect(tokens.find((token) => token.kind === "anchor")).toMatchObject({
      href: "#claim-x",
      text: "391035",
    });
    expect(tokens.some((token) => token.kind === "anchor" && token.href.startsWith("https"))).toBe(
      false,
    );
    expect(tokens.find((token) => token.kind === "strong")?.text).toBe("重点");
  });
});
