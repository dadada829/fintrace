/**
 * F3 费用/尝试面板静态渲染：币种分列、未知费用不补零、跨 run 只关联不累加、
 * 历史尝试不完整如实标注。
 */
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { AttemptsPanel, CostPanel } from "@/features/replay/ReplayPage";
import type { CostView } from "@/lib/api/schemas";

const COST: CostView = {
  schema_version: "p7-cost-read-v1",
  run_id: "11111111-1111-4111-8111-111111111111",
  calls: [
    {
      step_id: "22222222-2222-4222-8222-222222222222",
      logical_step_id: "attribute",
      step_seq: 0,
      state_id: null,
      attempt: 1,
      attempt_index: 0,
      ref: "ref-unknown",
      status: "settled",
      usage: { total_tokens: 15, billable_tokens: "15" },
      computed_cost: null,
      currency: null,
      cost_status: "unknown_price",
      price_basis_sha256: null,
      profile_sha256: null,
      model: null,
      provider: null,
      reason: "缺适用价格",
      budget_settled: {},
      budget_outstanding: {},
    },
  ],
  currency_totals: [
    { currency: "USD", computed_cost: "0.001200", call_count: 1, unknown_calls: 0 },
    { currency: "EUR", computed_cost: "0.000900", call_count: 1, unknown_calls: 0 },
  ],
  states: [],
  unallocated: { state_id: null, call_count: 1, unknown_calls: 1, currency_totals: [] },
  budget: {
    limits: { tokens: "100" },
    spent: { tokens: "0" },
    reserved: { tokens: "0" },
    available: { tokens: "100" },
    reserve_total: { tokens: "0" },
    settle_total: { tokens: "0" },
    release_total: { tokens: "0" },
    unknown_ref_count: 0,
    exposure: { tokens: "0" },
  },
  unknown_calls: 1,
  zero_model_confirmed: false,
  notes: ["缺价格不估算"],
  authority_run_id: null,
  related_runs: [
    {
      run_id: "33333333-3333-4333-8333-333333333333",
      relationship: "executor",
      kind: "governed_tools",
      status: "succeeded",
    },
  ],
  cross_run_note: "关联执行任务的费用只在其自身 run 计列；本页不重复累加。",
};

describe("F3 费用面板", () => {
  it("不同币种分列，未知费用不补零，跨 run 只关联", () => {
    const html = renderToStaticMarkup(
      createElement(CostPanel, { load: { phase: "ready", value: COST } }),
    );
    expect(html).toContain("USD");
    expect(html).toContain("0.001200");
    expect(html).toContain("EUR");
    expect(html).toContain("0.000900");
    expect(html).toContain("未知");
    expect(html).toContain("跨 run 关联");
    expect(html).toContain("不重复累加");
    expect(html).not.toContain("0.002100");
  });
});

describe("F3 尝试面板", () => {
  it("失败后成功的尝试分别保留，缺失字段标注不完整", () => {
    const html = renderToStaticMarkup(
      createElement(AttemptsPanel, {
        watermark: 9,
        load: {
          phase: "ready",
          value: {
            incomplete: true,
            incomplete_reasons: ["事件 3 带 step_id 但缺少合法 attempt"],
            event_total: 9,
            attempts: [
              {
                step_id: "44444444-4444-4444-8444-444444444444",
                logical_step_id: "attribute",
                step_seq: 0,
                attempt: 1,
                status: "failed",
                event_ids: [3, 4],
                refs: ["ref-1"],
                errors: ["temporary"],
                complete: false,
              },
              {
                step_id: "44444444-4444-4444-8444-444444444444",
                logical_step_id: "attribute",
                step_seq: 0,
                attempt: 2,
                status: "succeeded",
                event_ids: [5, 6],
                refs: [],
                errors: [],
                complete: true,
              },
            ],
          },
        },
      }),
    );
    expect(html).toContain("第 1 次");
    expect(html).toContain("failed");
    expect(html).toContain("第 2 次");
    expect(html).toContain("succeeded");
    expect(html).toContain("不完整");
    expect(html).toContain("缺少合法 attempt");
  });
});
