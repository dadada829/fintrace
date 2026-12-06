import type { InputSummary } from "@/lib/api/schemas";

export type ReportMode = "model" | "rules";
export type TaskBudget = Record<"tokens" | "tool_calls" | "replans", string>;

/** An allowance permits requesting a model; it does not prove provider availability. */
export function hasModelAllowance(input: InputSummary): boolean {
  return positive(input.budget_limits.tokens) && positive(input.budget_limits.tool_calls);
}

function positive(value: string): boolean {
  const normalized = value.trim();
  return /^\d+$/.test(normalized) && BigInt(normalized) > 0n;
}

function capped(value: string, suggestion: bigint): string {
  if (!/^\d+$/.test(value)) return "0";
  const ceiling = BigInt(value);
  return String(ceiling < suggestion ? ceiling : suggestion);
}

/** Visible, finite defaults, always bounded by the selected input's server allowance. */
export function suggestedBudget(input: Pick<InputSummary, "budget_limits">, mode: ReportMode): TaskBudget {
  return {
    tokens: mode === "model" ? capped(input.budget_limits.tokens, 30000n) : "0",
    tool_calls: mode === "model" ? capped(input.budget_limits.tool_calls, 1n) : "0",
    replans: capped(input.budget_limits.replans, 2n),
  };
}

export function modelBudgetError(mode: ReportMode, budget: TaskBudget): string | null {
  return mode === "model" && (!positive(budget.tokens) || !positive(budget.tool_calls))
    ? "生成报告正文需要模型用量和调用次数都大于 0。请选择有可用额度的材料。"
    : null;
}
