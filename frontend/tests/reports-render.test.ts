/**
 * F1a 面向读者的渲染测试（服务端静态渲染，无需 DOM 依赖）。
 *
 * 重点：首屏先给分析对象/期间/状态/结论；普通阅读界面不出现哈希、UUID、
 * 制品 ID、契约版本、解析器版本或内部公式标识。
 */
import { readFileSync } from "node:fs";
import path from "node:path";

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { reportDocumentSchema } from "@/lib/api/schemas";
import { buildIndexes } from "@/lib/reports/business";
import { parseReportPayload, readerSchema } from "@/lib/reports/payload";

import { Claims } from "@/features/reports/Claims";
import { ClaimView } from "@/features/reports/ClaimView";
import { Citations } from "@/features/reports/Citations";
import { FindingsList } from "@/features/reports/FindingsList";
import { ReportBody } from "@/features/reports/ReportBody";
import { ReportHeader } from "@/features/reports/ReportHeader";
import { ReportSections } from "@/features/reports/ReportSections";
import { ReportView } from "@/features/reports/ReportView";
import { RuleResults } from "@/features/reports/RuleResults";

const fixture = JSON.parse(
  readFileSync(path.join(import.meta.dirname, "fixtures", "p5-report-v3-dev.json"), "utf-8"),
) as Record<string, unknown>;
const payload = parseReportPayload(fixture);
const indexes = buildIndexes(payload.report);
const directClaim = payload.report.claims.find((claim) => claim.source_kind === "fact")!;
const claimMetrics = new Map([
  [
    directClaim.claim_id,
    { claim_id: directClaim.claim_id, metric_code: "net_sales", metric_name: "销售收入" },
  ],
]);
const nameByDoc = new Map<string, string | null>([
  [payload.report.analysis_scope.documents[0]!.doc_id, "aapl-10k.htm"],
]);
const documentNames = [
  { doc_id: payload.report.analysis_scope.documents[0]!.doc_id, filename: "aapl-10k.htm" },
];
const RUN_ID = "11111111-1111-4111-8111-111111111111";
const document = reportDocumentSchema.parse({
  schema_version: "p7-report-read-v1",
  source_run_id: RUN_ID,
  report_key: `${RUN_ID}/44444444-4444-4444-8444-444444444444`,
  artifact_id: "44444444-4444-4444-8444-444444444444",
  published_sha256: "a".repeat(64),
  bytes_sha256: "b".repeat(64),
  byte_size: 133677,
  version: 1,
  decision_id: null,
  payload: fixture,
  claim_metrics: [],
  document_names: [],
});

const UUID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i;
const SHA256 = /[0-9a-f]{64}/i;

function html(element: Parameters<typeof renderToStaticMarkup>[0]): string {
  return renderToStaticMarkup(element);
}

/** 只保留可见文本，避免把 href/id 属性中的锚点误判为“页面展示”。 */
function visibleText(markup: string): string {
  return markup
    .replace(/<[^>]*>/g, " ")
    .replace(/&quot;/g, '"')
    .replace(/&#x27;/g, "'")
    .replace(/&amp;/g, "&")
    .replace(/\s+/g, " ")
    .trim();
}

describe("报告首屏", () => {
  const markup = html(createElement(ReportHeader, { payload: payload.report, documentNames }));
  const text = visibleText(markup);

  it("先展示分析对象、期间与报告状态", () => {
    expect(text).toContain("财务尽调报告");
    expect(text).toContain("分析对象");
    expect(text).toContain("本报告未记录企业名称");
    expect(text).toContain("申报文件 1（aapl-10k.htm）");
    expect(text).toContain("报告期间");
    expect(text).toContain("部分分析未完成");
    expect(text).toContain("已发布");
  });

  it("首屏给出一句结论，覆盖统计可展开", () => {
    expect(text).toContain("已完成 4 类业务检查、9 个期间检查项");
    expect(text).toContain("均未触发");
    expect(text).toContain("未形成已核实发现");
    expect(text).toContain("另有 8 类业务检查、23 个期间检查项");
    expect(text).toContain("覆盖统计与说明");
    expect(text).toContain("9 / 32 个期间检查项已评估");
    expect(text).toContain("部分检查因缺少判断标准");
  });

  it("有名称快照时显示名称及其来源", () => {
    const named = parseReportPayload({
      ...fixture,
      report: {
        ...(fixture.report as object),
        analysis_scope: {
          ...((fixture.report as { analysis_scope: object }).analysis_scope),
          subject_name: {
            schema_version: "p5-subject-name-v1",
            name: "Apple Inc.",
            source: "sec-registrant-name",
            document_sha256: payload.report.analysis_scope.documents[0]!.file_sha256,
          },
        },
      },
    });
    const namedText = visibleText(
      html(createElement(ReportHeader, { payload: named.report, documentNames })),
    );
    expect(namedText).toContain("Apple Inc.");
    expect(namedText).toContain("名称取自本报告使用的申报文件");
    expect(namedText).not.toContain("本报告未记录企业名称");
  });

  it("名称缺失时明确提示，不冒充完整名称", () => {
    expect(text).toContain("本报告未记录企业名称");
    expect(text).not.toContain("Apple Inc.");
  });

  it("文件名缺失时明确提示", () => {
    const missing = visibleText(
      html(createElement(ReportHeader, { payload: payload.report, documentNames: [] })),
    );
    expect(missing).toContain("文件名未登记");
  });

  it("不展示哈希、UUID 或契约/政策/解析器标识", () => {
    expect(text).not.toMatch(UUID);
    expect(text).not.toMatch(SHA256);
    expect(text).not.toContain("p7-report-read");
    expect(text).not.toContain("p5-diligence-report");
    expect(text).not.toContain("p5-analysis-scope");
    expect(text).not.toContain("parser_version");
    expect(text).not.toContain("制品");
  });
});

describe("整页读者视图", () => {
  const text = visibleText(html(createElement(ReportView, { report: document })));

  it("页面不出现任何 UUID、SHA-256 或内部契约标识", () => {
    expect(text).not.toMatch(UUID);
    expect(text).not.toMatch(SHA256);
    for (const marker of [
      "p5-diligence-report",
      "p7-report-read",
      "p5-analysis-scope",
      "artifact",
      "SnapshotFact",
      "table_cell",
      "published_sha256",
      "policy_sha256",
      "input_sha256",
      "p5-rule:",
      "R04:tolerance",
    ]) {
      expect(text).not.toContain(marker);
    }
  });

  it("首屏顺序为对象/期间/状态在前，技术内容不在首屏", () => {
    const subject = text.indexOf("分析对象");
    const period = text.indexOf("报告期间");
    const summary = text.indexOf("覆盖统计与说明");
    const body = text.indexOf("报告正文");
    expect(subject).toBeGreaterThanOrEqual(0);
    expect(subject).toBeLessThan(period);
    expect(period).toBeLessThan(summary);
    expect(summary).toBeLessThan(body);
  });

  it("实际业务内容仍在：规则、数值、引用、未评估与正文", () => {
    expect(text).toContain("资产负债权益勾稽");
    expect(text).toContain("391,035 USD");
    expect(text).toContain("申报文件");
    expect(text).toContain("未完成独立核验");
    expect(text).toContain("规则核查底稿");
  });
});

describe("数值与依据", () => {
  const text = visibleText(
    html(
      createElement(Claims, {
        payload: payload.report,
        indexes,
        runId: RUN_ID,
        claimMetrics,
        nameByDoc,
      }),
    ),
  );

  it("数值带编号、指标名称、业务单位和期间", () => {
    expect(text).toContain("391,035 USD");
    expect(text).toContain("383,285 百万 USD");
    expect(text).toContain("数值 1");
    expect(text).toContain("销售收入");
    expect(text).toContain("直接值");
    expect(text).toContain("原文单位：百万");
    expect(text).toContain("金额口径：USD（绝对额）");
    expect(text).toContain("展开计算依据");
    expect(text).not.toContain("million");
    expect(text).not.toContain("p5-rule");
    expect(text).not.toContain("formula_id");
    expect(text).not.toContain("source_kind");
  });

  it("不执行 value × scale 的换算", () => {
    expect(text).not.toContain("383285000000");
    expect(text).not.toContain("383,285,000,000");
  });

  it("字典外指标显示明确缺失提示，不留空白", () => {
    const text = visibleText(
      html(
        createElement(ClaimView, {
          claim: directClaim,
          claimNumber: 1,
          runId: RUN_ID,
          citationIds: [],
          citationNumbers: new Map(),
          documents: payload.report.analysis_scope.documents,
          metricName: null,
          nameByDoc,
        }),
      ),
    );
    expect(text).toContain("指标名称未登记");
    expect(text).not.toContain("net_sales");
  });
});

describe("规则结果", () => {
  const text = visibleText(
    html(createElement(RuleResults, { payload: payload.report, indexes })),
  );

  it("按规则种类分组，并区分期间检查项", () => {
    expect(text).toContain("R01 资产负债权益勾稽");
    expect(text).toContain("R01 资产负债权益勾稽 2 个期间检查项 · 均未触发");
    expect(text).toContain("规则 12 类 · 期间检查项 32 个");
    expect(text).toContain("未触发");
    expect(text).toContain("未评估");
    expect(text).toContain("判断标准尚未确定");
    expect(text).toContain("未完成独立核验");
    expect(text).toContain("资产");
    expect(text).toContain("所有者权益");
    expect(text).toContain("“残差”是勾稽的实际差异");
  });

  it("不展示规则版本或输入事实 ID", () => {
    expect(text).not.toContain("R01 v2");
    expect(text).not.toMatch(UUID);
  });
});

describe("主要结论", () => {
  const text = visibleText(
    html(createElement(FindingsList, { payload: payload.report, indexes })),
  );

  it("未形成发现时明确说明，并防止被读成没有风险", () => {
    expect(text).toContain("未形成已核实发现");
    expect(text).toContain("4 类业务检查已完成全部期间评估");
    expect(text).toContain("2 个期间检查项 · 均未触发");
    expect(text).toContain("9 个期间检查项已评估");
    expect(text).toContain("无法判断");
    expect(text).toContain("未评估不等于没有风险");
    expect(text).toContain("章节已生成不等于业务检查已完成");
    expect(text).not.toMatch(UUID);
  });
});

describe("证据与引用", () => {
  const markup = html(
    createElement(Citations, {
      payload: payload.report,
      indexes,
      claimMetrics,
      nameByDoc,
      runId: RUN_ID,
    }),
  );
  const text = visibleText(markup);

  it("使用文档名、表格位置与原文片段", () => {
    expect(text).toContain("申报文件 1");
    expect(text).toContain("aapl-10k.htm");
    expect(text).toContain("表 22");
    expect(text).toContain("引用 1");
    expect(text).toContain("销售收入");
    expect(text).not.toMatch(UUID);
    expect(text).not.toMatch(SHA256);
  });

  it("提供到来源页的“查看原文”入口", () => {
    expect(text).toContain("查看原文");
    expect(markup).toContain(
      `/reports/${RUN_ID}/source/1?citation=1&amp;from=citation-1`,
    );
    expect(markup).not.toContain(payload.report.analysis_scope.documents[0]!.doc_id);
  });
});

describe("未评估事项与限制", () => {
  const text = visibleText(
    html(createElement(ReportSections, { payload: payload.report, indexes })),
  );

  it("未评估与缺口使用业务语言", () => {
    expect(text).toContain("未评估事项与限制");
    expect(text).toContain("输入、判断标准或核验证据不足");
    expect(text).toContain("未完成独立核验");
    expect(text).toContain("R05 现金变动及完整组成项勾稽");
    expect(text).not.toContain("unqualified_evidence");
    expect(text).not.toContain("R05:2023-09-30");
    expect(text).not.toMatch(UUID);
  });
});

describe("报告正文", () => {
  const reader = {
    schema_version: "p7-report-reader-v1" as const,
    report_sha256: "c".repeat(64),
    generation: {
      schema_version: "p7-report-reader-v1" as const,
      mode: "model" as const,
      status: "validated" as const,
      call_status: "succeeded" as const,
      configured_model: "deepseek-flash",
      actual_model: "deepseek-flash",
      provider: "tokenflux.dev",
      profile_sha256: "d".repeat(64),
      request_hash: "e".repeat(64),
      prompt_sha256: "f".repeat(64),
      report_sha256: "c".repeat(64),
      prompt_version: "p7-report-writer-prompt-v1" as const,
      usage: { prompt_tokens: 1200, completion_tokens: 800, total_tokens: 2000 },
    },
    metrics: [
      {
        metric_id: "m01",
        label: "销售收入较上年同期变化率",
        value: "6.43",
        unit: "percent",
        display: "6.43%",
        period: payload.report.analysis_scope.periods[0]!,
        formula: "（本期 - 上期）/ 上期 × 100",
        basis: "按本报告已登记的同口径数值计算。",
        claim_ids: [directClaim.claim_id],
      },
      {
        metric_id: "m02",
        label: "毛利率变化",
        value: "0.70",
        unit: "percentage_point",
        display: "0.70 个百分点",
        period: payload.report.analysis_scope.periods[0]!,
        formula: "46.91% - 46.21%",
        basis: "按本报告已登记的同口径数值计算。",
        claim_ids: [directClaim.claim_id],
      },
    ],
    sections: [
      ["scope", "分析范围、期间与材料", "本报告分析对象、期间、口径、币种和材料范围均取自冻结输入。"],
      ["executive_summary", "执行摘要与主要结论", "已完成的检查在现有标准和证据范围内未触发，未形成已核实发现。"],
      ["financial_analysis", "财务表现与变化分析", "销售收入较上年同期变化 6.43%，具体数值可由本段依据核查。"],
      ["checks_and_findings", "已完成检查、发现与依据", "R04 收入成本毛利勾稽已完成，结果见规则记录。"],
      ["unresolved", "尚不能判断的事项与待补材料", "其余检查因缺少判断标准或核验证据，尚不能判断，需补充材料。"],
      ["methodology", "方法与限制", "正文只组织已登记事实、确定性计算和证据，模型不参与改值。"],
    ].map(([key, title, text]) => ({
      key: key as
        | "scope"
        | "executive_summary"
        | "financial_analysis"
        | "checks_and_findings"
        | "unresolved"
        | "methodology",
      title: title!,
      paragraphs: [
        {
          text: text!,
          claim_ids: key === "financial_analysis" ? [directClaim.claim_id] : [],
          metric_ids: key === "financial_analysis" ? ["m01"] : [],
          citation_ids: [],
          rule_codes: key === "checks_and_findings" ? ["R04"] : [],
          hypothesis_ids: [],
        },
      ],
    })),
  };

  const text = visibleText(html(createElement(ReportBody, { reader, indexes })));

  it("完整呈现已校验正文，而不是只保留两节模板说明", () => {
    expect(text).not.toMatch(UUID);
    expect(text).not.toMatch(SHA256);
    expect(text).toContain("正文已生成");
    expect(text).toContain("分析范围、期间与材料");
    expect(text).toContain("执行摘要与主要结论");
    expect(text).toContain("财务表现与变化分析");
    expect(text).toContain("已完成检查、发现与依据");
    expect(text).toContain("尚不能判断的事项与待补材料");
    expect(text).toContain("方法与限制");
    expect(text).toContain("销售收入较上年同期变化 6.43%");
  });

  it("正文依据可点击回到数值、计算、规则和证据", () => {
    const markup = html(createElement(ReportBody, { reader, indexes }));
    expect(markup).toContain(`#claim-${indexes.claimNumber.get(directClaim.claim_id)}`);
    expect(markup).toContain("#reader-metric-1");
    expect(markup).toContain("#report-rules");
    expect(markup).not.toContain("dangerouslySetInnerHTML");
  });

  it("百分点差额按服务端单位原样显示，不在前端换算成百分比", () => {
    const markup = html(createElement(ReportBody, { reader, indexes }));
    expect(markup).toContain("0.70 个百分点");
    expect(markup).not.toContain("0.70%");
  });

  it("旧版报告保留原文并提示复核，新版不显示历史提示", () => {
    expect(text).toContain("这份历史报告的期间变化方向和毛利率变化表述尚需复核");
    const v2 = {
      ...reader,
      generation: { ...reader.generation, prompt_version: "p7-report-writer-prompt-v2" as const },
    };
    const v2Text = visibleText(html(createElement(ReportBody, { reader: v2, indexes })));
    expect(v2Text).toContain("这份历史报告的期间变化方向表述尚需复核");
    expect(v2Text).not.toContain("毛利率变化表述尚需复核");
    const current = readerSchema.parse({
      ...reader,
      generation: { ...reader.generation, prompt_version: "p7-report-writer-prompt-v4" },
    });
    const currentText = visibleText(html(createElement(ReportBody, { reader: current, indexes })));
    expect(currentText).toContain("正文已生成");
    expect(currentText).not.toContain("这份历史报告");
  });

  it("历史报告没有正文时明确提示，不以两段说明冒充完整报告", () => {
    const legacy = visibleText(html(createElement(ReportBody, { indexes })));
    expect(legacy).toContain("正文未生成");
    expect(legacy).toContain("没有可阅读的模型正文");
    expect(legacy).not.toContain("正文已生成");
  });
});

describe("报告组件不使用无效 Tailwind 工具类", () => {
  it("features/reports 与 app/reports 没有 Tailwind 颜色/间距工具类", () => {
    const root = path.resolve(import.meta.dirname, "..");
    const files = [
      path.join(root, "app", "reports", "[runId]", "page.tsx"),
      path.join(root, "app", "reports", "[runId]", "source", "[doc]", "page.tsx"),
      ...[
        "Claims",
        "ClaimView",
        "ClaimDetails",
        "Citations",
        "EvaluationBadge",
        "FindingCard",
        "FindingsList",
        "ReportBody",
        "ReportHeader",
        "ReportPayload",
        "ReportSections",
        "ReportView",
        "RuleResults",
      ].map((name) => path.join(root, "features", "reports", `${name}.tsx`)),
    ];
    const tailwind =
      /className="[^"]*\b(?:bg|text|p|px|py|m|mt|mb|ml|mr|flex|grid|gap|rounded|border|shadow|space)-(?:gray|white|blue|red|yellow|green|slate|zinc)-\d{2,3}\b/;
    for (const file of files) {
      const source = readFileSync(file, "utf-8");
      expect(tailwind.test(source), file).toBe(false);
    }
  });

  it("来源页不注入原始 HTML，只渲染结构化文本", () => {
    const source = readFileSync(
      path.join(
        path.resolve(import.meta.dirname, ".."),
        "app",
        "reports",
        "[runId]",
        "source",
        "[doc]",
        "page.tsx",
      ),
      "utf-8",
    );
    expect(source).not.toContain("dangerouslySetInnerHTML");
    expect(source).not.toContain("innerHTML");
    expect(source).toContain("source-cell--target");
    expect(source).toContain("目标单元格");
  });
});
