/**
 * F1a 报告组件渲染测试（服务端静态渲染，无需 DOM 依赖）。
 *
 * 用真实发布 payload 校验关键字段的呈现；组件分支（空发现、未评估、徽章）
 * 用同一 payload 或明确的构造对象覆盖，不冒充真实报告结论。
 */
import { readFileSync } from "node:fs";
import path from "node:path";

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { reportDocumentSchema } from "@/lib/api/schemas";
import { parseReportPayload } from "@/lib/reports/payload";

import { Claims } from "@/features/reports/Claims";
import { EvaluationBadge } from "@/features/reports/EvaluationBadge";
import { FindingsList } from "@/features/reports/FindingsList";
import { ReportBody } from "@/features/reports/ReportBody";
import { ReportHeader } from "@/features/reports/ReportHeader";
import { ReportSections } from "@/features/reports/ReportSections";
import { RuleResults } from "@/features/reports/RuleResults";

const fixture = JSON.parse(
  readFileSync(path.join(import.meta.dirname, "fixtures", "p5-report-v3-dev.json"), "utf-8"),
) as Record<string, unknown>;
const payload = parseReportPayload(fixture);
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
});

function html(element: Parameters<typeof renderToStaticMarkup>[0]): string {
  return renderToStaticMarkup(element);
}

describe("报告头与分析范围", () => {
  const markup = html(createElement(ReportHeader, { report: document, payload: payload.report }));

  it("显示固定发布身份、版本与载荷契约", () => {
    expect(markup).toContain("报告身份");
    expect(markup).toContain("v1");
    expect(markup).toContain("p7-report-read-v1");
    expect(markup).toContain("p5-diligence-report-v3");
    expect(markup).toContain("a".repeat(64));
  });

  it("降级状态有文字标签，不靠颜色", () => {
    expect(markup).toContain("报告降级");
    expect(markup).toContain("未登记内容决定");
  });

  it("列出真实依据文档与期间", () => {
    expect(markup).toContain("分析范围");
    expect(markup).toContain(payload.report.analysis_scope.currency);
    expect(markup).toContain(payload.report.analysis_scope.documents[0]!.doc_id);
  });
});

describe("结论与发现", () => {
  const markup = html(createElement(FindingsList, { payload: payload.report }));

  it("没有已核实发现时如实说明，不显示为无风险", () => {
    expect(markup).toContain("未形成已核实发现");
    expect(markup).toContain("未评估规则不属于已排除风险");
  });

  it("列出命题区域与数量", () => {
    expect(markup).toContain("待核实及被排除假设（0）");
  });
});

describe("数值与依赖", () => {
  const markup = html(createElement(Claims, { payload: payload.report, runId: RUN_ID }));

  it("按后端字符串展示金额、单位与期间", () => {
    expect(markup).toContain("391,035 USD");
    expect(markup).toContain("383,285 million USD");
    expect(markup).toContain("单位倍数 ×1,000,000");
    expect(markup).toContain("2024-09-29 至 2025-09-27");
  });

  it("不执行 value × scale 的浮点/整数换算", () => {
    expect(markup).not.toContain("383285000000");
    expect(markup).not.toContain("383,285,000,000");
  });

  it("每个数值都有可展开的依赖按钮", () => {
    expect(markup).toContain("展开计算依赖");
    expect(markup).toContain('aria-expanded="false"');
  });
});

describe("规则结果", () => {
  const markup = html(createElement(RuleResults, { payload: payload.report }));

  it("展示 outcome 文字与未评估原因，不把未评估当通过", () => {
    expect(markup).toContain("未评估");
    expect(markup).toContain("未触发");
    expect(markup).toContain("政策未配置");
    expect(markup).toContain("R01");
  });

  it("展示度量值与单位", () => {
    expect(markup).toContain("残差");
    expect(markup).toContain("容差");
  });
});

describe("未评估与限制", () => {
  const markup = html(createElement(ReportSections, { payload: payload.report }));

  it("逐节显示状态与原因", () => {
    expect(markup).toContain("未评估与适用限制");
    expect(markup).toContain("输入缺失");
    expect(markup).toContain("相应输入、政策或命题证据尚未齐备");
  });

  it("保留服务端缺口标识", () => {
    expect(markup).toContain(payload.report.gaps[0]!);
  });
});

describe("报告正文", () => {
  const markup = html(createElement(ReportBody, { markdown: payload.markdown }));

  it("渲染受控 Markdown 子集，不输出原始 HTML 锚点", () => {
    expect(markup).toContain("<h2>尽调报告</h2>");
    expect(markup).toContain("方法与限制");
    expect(markup).not.toContain("<a id=");
  });
});

describe("规则徽章", () => {
  it("未评估徽章带原因提示", () => {
    const markup = html(
      createElement(EvaluationBadge, { outcome: "unassessed", reason: "policy_unconfigured" }),
    );
    expect(markup).toContain("未评估");
    expect(markup).toContain("政策未配置");
  });

  it("触发状态使用文字标签", () => {
    expect(html(createElement(EvaluationBadge, { outcome: "triggered" }))).toContain("触发");
  });
});

describe("报告组件不使用无效 Tailwind 工具类", () => {
  it("features/reports 与 app/reports 没有 Tailwind 颜色/间距工具类", () => {
    const root = path.resolve(import.meta.dirname, "..");
    const files = [
      path.join(root, "app", "reports", "[runId]", "page.tsx"),
      ...["Claims", "ClaimView", "ClaimDetails", "Citations", "EvaluationBadge", "FindingCard", "FindingsList", "ReportBody", "ReportHeader", "ReportPayload", "ReportSections", "ReportView", "RuleResults"].map((name) =>
        path.join(root, "features", "reports", `${name}.tsx`),
      ),
    ];
    const tailwind =
      /className="[^"]*\b(?:bg|text|p|px|py|m|mt|mb|ml|mr|flex|grid|gap|rounded|border|shadow|space)-(?:gray|white|blue|red|yellow|green|slate|zinc)-\d{2,3}\b/;
    for (const file of files) {
      const source = readFileSync(file, "utf-8");
      expect(tailwind.test(source), file).toBe(false);
    }
  });
});
