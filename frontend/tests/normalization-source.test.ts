import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { NormalizationDetails } from "@/features/reports/NormalizationDetails";
import { claimViewSchema } from "@/lib/api/schemas";
import { citationSourceSchema, normalizationSummarySchema } from "@/lib/reports/payload";

const source = {
  kind: "table_cell", doc_id: "11111111-1111-4111-8111-111111111111",
  file_sha256: "a".repeat(64), table_id: "22222222-2222-4222-8222-222222222222",
  table_ordinal: 66, cell_id: "33333333-3333-4333-8333-333333333333",
  row: 11, col: 3, chunk_id: "44444444-4444-4444-8444-444444444444",
  page: null, bbox: null, raw_text: "(3,514)", raw_sha256: "b".repeat(64),
  header_path: ["2024"], cell_value: "-3514",
};
const proof = {
  version: "p5-b3-note-value-v1", payload_sha256: "c".repeat(64),
  transformation: "expense_deduction", source_value: "-3514", qualified_value: "3514",
};

describe("费用归一来源说明", () => {
  it("现金支付标准零值保留破折号原文并展示零支付说明", () => {
    const parsed = citationSourceSchema.parse({ ...source, raw_text: "-", cell_value: "0",
      normalization_proof: { ...proof, version: "p5-b4-note-zero-v1", transformation: "fixed_zero",
        source_value: "0", qualified_value: "0" },
    });
    const markup = renderToStaticMarkup(createElement(NormalizationDetails, { source: parsed }));
    expect(markup).toContain("<dt>原格文本</dt><dd>-</dd>");
    expect(markup).toContain("<dt>现金支付金额</dt><dd>0</dd>");
    expect(markup).toContain("原始标准绑定已确认为零支付");
    expect(markup).not.toContain("合格费用");
  });

  it("零值和费用摘要不能混用证明版本", () => {
    expect(normalizationSummarySchema.safeParse({ ...proof, version: "p5-b4-note-zero-v1" }).success).toBe(false);
    expect(normalizationSummarySchema.safeParse({ ...proof, transformation: "fixed_zero" }).success).toBe(false);
  });

  it("新版无损证明包沿用服务端摘要和原始金额字符串", () => {
    const parsed = citationSourceSchema.parse({ ...source, normalization_proof: {
      ...proof, version: "p5-b3-note-value-v2",
    } });
    const markup = renderToStaticMarkup(createElement(NormalizationDetails, { source: parsed }));
    expect(markup).toContain("<dt>原格数值</dt><dd>-3514</dd>");
    expect(markup).toContain("<dt>合格费用</dt><dd>3514</dd>");
  });
  it("详情契约保留服务端摘要并显示两项原始字符串", () => {
    const claim = claimViewSchema.parse({
      claim_id: source.cell_id, value: "3514", unit: "million", scale: 1000000,
      currency: "USD", period: { kind: "duration", start: "2023-06-01", end: "2024-05-31" },
      source_kind: "fact", source: { ...source, normalization_proof: proof },
    });
    const markup = renderToStaticMarkup(createElement(NormalizationDetails, { source: claim.source! }));
    expect(markup).toContain("<dt>原格数值</dt><dd>-3514</dd>");
    expect(markup).toContain("<dt>合格费用</dt><dd>3514</dd>");
    expect(markup).toContain("原格和原文保持不变");
    expect(markup).not.toContain(proof.payload_sha256);
  });

  it("没有证明的旧来源不显示新说明", () => {
    expect(renderToStaticMarkup(createElement(NormalizationDetails, {
      source: citationSourceSchema.parse(source),
    }))).toBe("");
  });

  it("完整冻结证明不被保留为浏览器计算输入", () => {
    const parsed = citationSourceSchema.parse({ ...source, normalization_proof: {
      version: proof.version, payload_sha256: proof.payload_sha256,
      payload_json: "explicit isolated decoder fixture, not a qualification receipt",
    } });
    expect(parsed.kind === "table_cell" && parsed.normalization_proof).toBeUndefined();
  });

  it.each([
    { ...proof, version: "unknown" },
    { ...proof, transformation: "absolute_value" },
    { ...proof, source_value: -3514 },
    { ...proof, qualified_value: undefined },
  ])("未知或不完整摘要明确拒绝：%j", (value) => {
    expect(normalizationSummarySchema.safeParse(value).success).toBe(false);
  });

  it("大金额保留全部十进制位", () => {
    const value = "9007199254740993.000000000000000001";
    const parsed = citationSourceSchema.parse({ ...source, normalization_proof: {
      ...proof, source_value: `-${value}`, qualified_value: value,
    } });
    const markup = renderToStaticMarkup(createElement(NormalizationDetails, { source: parsed }));
    expect(markup).toContain(`<dt>原格数值</dt><dd>-${value}</dd>`);
    expect(markup).toContain(`<dt>合格费用</dt><dd>${value}</dd>`);
  });

  it("坏摘要不能借完整证明字段退回为无摘要来源", () => {
    expect(citationSourceSchema.safeParse({ ...source, normalization_proof: {
      ...proof, qualified_value: undefined, payload_json: "isolated fixture",
    } }).success).toBe(false);
  });
});
