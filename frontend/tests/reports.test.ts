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

import { fetchCitation, fetchClaim, fetchReport, fetchSourceHtml } from "@/lib/api/reports";
import { claimDocumentSchema, reportDocumentSchema } from "@/lib/api/schemas";
import {
  isSupportedReportPayloadVersion,
  parseReportPayload,
  reportPayloadVersion,
  type CitationSource,
} from "@/lib/reports/payload";
import { parseInline, parseReportMarkdown } from "@/lib/reports/markdown";
import {
  citationLocator,
  measureName,
  measureText,
  periodText,
  scaleText,
  unitLabel,
  valueText,
} from "@/lib/reports/labels";
import {
  buildIndexes,
  businessText,
  displayContext,
  documentLabel,
  formulaLabel,
  gapTokenLabel,
  metricName,
  roleName,
  ruleName,
  sanitizeReportMarkdown,
  sourceHref,
} from "@/lib/reports/business";
import { kindOutcomeText, summarizeReport } from "@/lib/reports/summary";

it("比率和天数不附加货币单位，保留原始小数字符串", () => {
  expect(valueText("0.00256776034236804564907275321", "ratio", "USD"))
    .toBe("0.00256776034236804564907275321 比率");
  expect(valueText("12.5", "days", "USD")).toBe("12.5 天");
});

const FIXTURE = JSON.parse(
  readFileSync(path.join(import.meta.dirname, "fixtures", "p5-report-v3-dev.json"), "utf-8"),
) as Record<string, unknown>;

const RUN_ID = "11111111-1111-4111-8111-111111111111";
const CLAIM_ID = "22222222-2222-4222-8222-222222222222";
const CITATION_ID = "33333333-3333-4333-8333-333333333333";
const ARTIFACT_ID = "44444444-4444-4444-8444-444444444444";
const DOC_ID = "55555555-5555-4555-8555-555555555555";
const TABLE_ID = "66666666-6666-4666-8666-666666666666";
const CELL_ID = "77777777-7777-4777-8777-777777777777";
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

describe("企业名称快照与检查项计数", () => {
  const parsed = parseReportPayload(FIXTURE);

  it("历史报告没有名称快照时保持缺失", () => {
    expect(parsed.report.analysis_scope.subject_name).toBeUndefined();
  });

  it("新报告读取与冻结文件绑定的名称", () => {
    const named = parseReportPayload({
      ...FIXTURE,
      report: {
        ...(FIXTURE.report as object),
        analysis_scope: {
          ...(parsed.report.analysis_scope),
          subject_name: {
            schema_version: "p5-subject-name-v1",
            name: "Apple Inc.",
            source: "sec-registrant-name",
            document_sha256: parsed.report.analysis_scope.documents[0]!.file_sha256,
          },
        },
      },
    });
    expect(named.report.analysis_scope.subject_name?.name).toBe("Apple Inc.");
    expect(named.report.analysis_scope.subject_name?.document_sha256).toBe(
      parsed.report.analysis_scope.documents[0]!.file_sha256,
    );
  });

  it("规则种类与按期间展开的检查项分开计数", () => {
    const summary = summarizeReport(parsed.report);
    expect(summary.totalKinds).toBe(12);
    expect(summary.totalItems).toBe(32);
    expect(summary.completedKinds.map((kind) => kind.code)).toEqual(["R01", "R02", "R03", "R04"]);
    expect(summary.evaluatedItems).toBe(9);
    expect(summary.unassessedItems).toBe(23);
    expect(summary.unassessedKinds).toHaveLength(8);
    expect(summary.triggeredItems).toBe(0);
    expect(kindOutcomeText(summary.completedKinds[0]!)).toBe("均未触发");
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
      claim_metrics: [],
      document_names: [],
    });
    const document = await fetchReport(RUN_ID, { token: "t", fetchImpl });
    expect(document.source_run_id).toBe(RUN_ID);
    expect(calls).toEqual([`/api/v1/p7/runs/${RUN_ID}/report`]);
  });

  it("fetchSourceHtml 使用引用序号，不提交 cell/block 坐标", async () => {
    const { fetchImpl, calls } = recordingFetch({
      schema_version: "p7-source-html-v1",
      renderer_version: "p7-safe-json-v1",
      run_id: RUN_ID,
      report_key: `${RUN_ID}/${ARTIFACT_ID}`,
      report_artifact_id: ARTIFACT_ID,
      report_published_sha256: SHA,
      report_bytes_sha256: SHA,
      doc_id: DOC_ID,
      file_sha256: SHA,
      filename: "aapl-10k.htm",
      source_kind: "html_filing",
      citation_no: 3,
      citation_id: CITATION_ID,
      supports: "核对直接值及全部派生输入",
      target: {
        kind: "table_cell",
        table_id: TABLE_ID,
        table_ordinal: 22,
        row: 6,
        col: 9,
        cell_id: CELL_ID,
        raw_text: "391,035",
        header_path: ["Years ended", "September 27, 2025"],
      },
      table: {
        table_id: TABLE_ID,
        ordinal: 22,
        title: "CONSOLIDATED STATEMENTS OF OPERATIONS",
        n_rows: 8,
        n_cols: 12,
        header_rows: 4,
        unit: "million",
        scale: 1000000,
        currency: "USD",
        period_hint: null,
        statement_kind: "income_statement",
        cells: [
          {
            cell_id: CELL_ID,
            row: 6,
            col: 9,
            row_span: 1,
            col_span: 2,
            text: "391,035",
            header_path: ["Years ended", "September 27, 2025"],
            is_header: false,
            value_type: "number",
          },
        ],
      },
      paragraphs: [],
    });
    const source = await fetchSourceHtml(RUN_ID, DOC_ID, 3, { token: "t", fetchImpl });
    expect(source.target).toMatchObject({ kind: "table_cell", row: 6, col: 9 });
    expect(source.table?.cells[0]?.col_span).toBe(2);
    expect(calls).toEqual([
      `/api/v1/p7/runs/${RUN_ID}/sources/${DOC_ID}/html?citation=3`,
    ]);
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
        claim_metrics: [],
        document_names: [],
      }),
    ).not.toThrow();
  });
});

describe("展示格式不改变权威数值", () => {
  it("金额按单位与币种展示，scale 只标注倍数", () => {
    expect(valueText("383285", "million", "USD")).toBe("383,285 百万 USD");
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

describe("业务名称与正文去技术化", () => {
  const parsed = parseReportPayload(FIXTURE);
  const indexes = buildIndexes(parsed.report);
  const context = displayContext(parsed.report, indexes);

  it("规则、指标、角色使用后端登记的业务名称", () => {
    expect(ruleName("R01")).toBe("R01 资产负债权益勾稽");
    expect(ruleName("R99")).toBe("规则 R99");
    expect(metricName("net_sales")).toBe("销售收入");
    expect(metricName("cost_of_revenue")).toBe("营业成本");
    expect(metricName("unknown_metric")).toBe("指标名称未登记");
    expect(roleName("revenue")).toBe("营业收入");
    expect(roleName("unknown_role")).toBe("输入项");
    expect(formulaLabel("p5-rule:R04:tolerance")).toBe("R04 收入成本毛利勾稽 · 容差");
    expect(formulaLabel(null)).toBe("计算公式未登记");
  });

  it("缺口标识翻译成规则、期间与业务原因", () => {
    const label = gapTokenLabel("R05:2023-09-30:unqualified_evidence");
    expect(label).toContain("R05 现金变动及完整组成项勾稽");
    expect(label).toContain("2023-09-30");
    expect(label).toContain("未完成独立核验");
    expect(label).not.toContain("unqualified_evidence");
    expect(gapTokenLabel("policy_unconfigured")).toBe("判断标准尚未确定");
  });

  it("来源链接使用文档序号与引用序号，不暴露 UUID", () => {
    const href = sourceHref(
      RUN_ID,
      parsed.report.analysis_scope.documents[0]!.doc_id,
      parsed.report.analysis_scope.documents,
      2,
    );
    expect(href).toBe(`/reports/${RUN_ID}/source/1?citation=2`);
    expect(href).not.toContain(parsed.report.analysis_scope.documents[0]!.doc_id);
    const fromClaim = sourceHref(
      RUN_ID,
      parsed.report.analysis_scope.documents[0]!.doc_id,
      parsed.report.analysis_scope.documents,
      2,
      { kind: "claim", number: 9 },
    );
    expect(fromClaim).toBe(`/reports/${RUN_ID}/source/1?citation=2&from=claim-9`);
  });

  it("正文不包含主体/摘要/文档/声明/命题等内部标识", () => {
    const cleaned = sanitizeReportMarkdown(parsed.markdown ?? "", context);
    expect(cleaned).not.toContain(parsed.report.analysis_scope.entity_id);
    expect(cleaned).not.toContain(parsed.report.input_sha256);
    expect(cleaned).not.toContain(parsed.report.policy_sha256);
    expect(cleaned).not.toContain(parsed.report.evidence_sha256);
    for (const document of parsed.report.analysis_scope.documents) {
      expect(cleaned).not.toContain(document.doc_id);
      expect(cleaned).not.toContain(document.file_sha256);
    }
    for (const claim of parsed.report.claims) {
      expect(cleaned).not.toContain(claim.claim_id);
    }
    for (const hypothesis of parsed.report.hypotheses) {
      expect(cleaned).not.toContain(hypothesis.hypothesis_id);
    }
    expect(cleaned).not.toMatch(/^主体：/m);
    expect(cleaned).not.toMatch(/^冻结输入：/m);
    expect(cleaned).not.toMatch(/^政策：/m);
    expect(cleaned).not.toContain("；声明 `");
    expect(cleaned).not.toContain("unqualified_evidence");
    expect(cleaned).not.toContain("`clear`");
    // 只删技术标识，不删除业务内容。
    expect(cleaned).toContain("尽调报告");
    expect(cleaned).toContain("方法与限制");
    expect(cleaned).toContain("申报文件");
    expect(cleaned).toContain("未完成独立核验");
    expect(cleaned).not.toContain(" million");
    expect(cleaned).toContain("百万");
  });

  it("正文中的数值锚点改为页内编号，不再携带 UUID", () => {
    const cleaned = sanitizeReportMarkdown(parsed.markdown ?? "", context);
    const anchors = [...cleaned.matchAll(/\[[^\]]+\]\(#claim-([^)]+)\)/g)];
    expect(anchors.length).toBeGreaterThan(0);
    for (const anchor of anchors) {
      expect(anchor[1]).toMatch(/^\d+$/);
    }
  });
});

describe("读者正文与业务名称", () => {
  const parsed = parseReportPayload(FIXTURE);

  it("实现说明转换为业务语言", () => {
    expect(businessText("在冻结政策和合格输入范围内未触发此规则")).toBe(
      "在已确定的分析标准和可用输入范围内，未触发该规则",
    );
    expect(businessText("数值由冻结输入和 Decimal 计算产生，模型不能改值。")).toContain(
      "已登记输入",
    );
    expect(businessText("数值由冻结输入和 Decimal 计算产生，模型不能改值。")).toContain(
      "精确十进制",
    );
    expect(businessText("没有针对该期间和命题的合格文本核验")).toBe(
      "没有针对该期间和事项的合格文本核验",
    );
    expect(businessText("待核实及被排除命题")).toBe("待核实及被排除事项");
  });

  it("正文不再由前端白名单裁剪为两节说明", () => {
    expect(parsed.markdown).toContain("## 勾稽");
    expect(parsed.markdown).toContain("## 输入质量");
    expect(parsed.markdown).toContain("## 方法与限制");
    expect(parsed.reader).toBeUndefined();
  });

  it("文档名缺失时明确提示，有登记名时显示", () => {
    const documents = parsed.report.analysis_scope.documents;
    const docId = documents[0]!.doc_id;
    expect(documentLabel(docId, documents)).toContain("文件名未登记");
    expect(
      documentLabel(docId, documents, new Map([[docId, "annual-report.htm"]])),
    ).toContain("annual-report.htm");
  });

  it("PDF 引用显示页码与定位精度，HTML 引用保留真实行列", () => {
    const pdfSource = {
      kind: "table_cell",
      page: 85,
      bbox: ["441", "179", "480", "189"],
      table_ordinal: 0,
      row: 0,
      col: 0,
      header_path: [],
    } as unknown as CitationSource;
    expect(citationLocator(pdfSource)).toBe("PDF 第 85 页 · 区域定位");
    expect(
      citationLocator({ ...pdfSource, bbox: null } as unknown as CitationSource),
    ).toBe("PDF 第 85 页 · 页级定位");
    expect(
      citationLocator({
        ...pdfSource,
        kind: "table_cell",
        page: null,
        bbox: null,
        table_ordinal: 7,
        row: 0,
        col: 3,
      } as unknown as CitationSource),
    ).toContain("表 7 · 行 0 · 列 3");
  });
});
