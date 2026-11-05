import { describe, expect, it } from "vitest";
import type { InputSummary } from "@/lib/api/schemas";
import { hasModelAllowance, modelBudgetError, suggestedBudget } from "@/lib/tasks/create-options";

const input = (tokens = "50000", toolCalls = "2"): InputSummary => ({
  input_sha256: "a".repeat(64), schema_version: "p7-input-read-v1",
  entity_id: "11111111-1111-4111-8111-111111111111", currency: "USD",
  periods: [], document_count: 1, subject_name: "演示企业（隔离测试数据）",
  budget_limits: { tokens, tool_calls: toolCalls, replans: "2" }, grant_version: 1,
});

describe("创建任务的交付选择与用量边界", () => {
  it("模型报告使用有限建议额度，且不越过当前材料的额度", () => {
    expect(suggestedBudget(input(), "model")).toEqual({ tokens: "30000", tool_calls: "1", replans: "2" });
    expect(suggestedBudget(input("8000"), "model").tokens).toBe("8000");
    expect(suggestedBudget(input("999999999999999999999"), "model").tokens).toBe("30000");
  });
  it("规则模式明确关闭模型与调用额度", () => {
    expect(suggestedBudget(input(), "rules")).toEqual({ tokens: "0", tool_calls: "0", replans: "2" });
    expect(modelBudgetError("rules", suggestedBudget(input(), "rules"))).toBeNull();
  });
  it("零模型额度或零调用额度不能悄悄创建成文任务", () => {
    for (const material of [input("0"), input("30000", "0")]) {
      expect(hasModelAllowance(material)).toBe(false);
      expect(modelBudgetError("model", suggestedBudget(material, "model"))).toContain("需要模型用量和调用次数都大于 0");
    }
  });
});
