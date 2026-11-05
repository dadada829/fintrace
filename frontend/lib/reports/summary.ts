/**
 * 报告阅读用的汇总：规则种类与按期间展开的检查项分开计数。
 *
 * 这里只做计数与分组，不推导业务结论、不补造缺失原因；
 * 所有名称和结果都来自已通过 zod 校验的已发布报告记录。
 */
import { RULE_TITLES, reasonLabel } from "./business";
import type { ReportViewPayload, RuleView } from "./payload";

export interface RuleKindSummary {
  code: string;
  name: string;
  items: number;
  evaluated: number;
  unassessed: number;
  triggered: number;
  clear: number;
  notApplicable: number;
  /** 该规则种类下出现过的未评估原因（业务语言）。 */
  reasons: string[];
}

export interface UnassessedReasonGroup {
  reason: string;
  label: string;
  items: number;
  kinds: RuleKindSummary[];
}

export interface ReportSummary {
  status: ReportViewPayload["status"];
  kinds: RuleKindSummary[];
  totalKinds: number;
  totalItems: number;
  evaluatedKinds: RuleKindSummary[];
  completedKinds: RuleKindSummary[];
  partialKinds: RuleKindSummary[];
  unassessedKinds: RuleKindSummary[];
  evaluatedItems: number;
  unassessedItems: number;
  triggeredItems: number;
  clearItems: number;
  notApplicableItems: number;
  unassessedByReason: UnassessedReasonGroup[];
  completedSections: number;
  unassessedSections: number;
  notApplicableSections: number;
  totalSections: number;
  findings: number;
  hypotheses: number;
  claims: number;
  citations: number;
}

function summarizeKind(code: string, rules: RuleView[]): RuleKindSummary {
  const evaluated = rules.filter((rule) => rule.outcome !== "unassessed");
  const reasons = [
    ...new Set(
      rules
        .filter((rule) => rule.outcome === "unassessed")
        .map((rule) => reasonLabel(rule.reason)),
    ),
  ];
  return {
    code,
    name: RULE_TITLES[code] ?? `规则 ${code}`,
    items: rules.length,
    evaluated: evaluated.length,
    unassessed: rules.length - evaluated.length,
    triggered: evaluated.filter((rule) => rule.outcome === "triggered").length,
    clear: evaluated.filter((rule) => rule.outcome === "clear").length,
    notApplicable: evaluated.filter((rule) => rule.outcome === "not_applicable").length,
    reasons,
  };
}

export function summarizeReport(report: ReportViewPayload): ReportSummary {
  const grouped = new Map<string, RuleView[]>();
  for (const rule of report.rules) {
    grouped.set(rule.code, [...(grouped.get(rule.code) ?? []), rule]);
  }
  const kinds = [...grouped.entries()]
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([code, rules]) => summarizeKind(code, rules));

  const unassessedRules = report.rules.filter((rule) => rule.outcome === "unassessed");
  const reasonGroups = new Map<string, { reasons: Set<string>; items: number }>();
  for (const rule of unassessedRules) {
    const reason = rule.reason ?? "unknown";
    const entry = reasonGroups.get(reason) ?? { reasons: new Set<string>(), items: 0 };
    entry.reasons.add(rule.code);
    entry.items += 1;
    reasonGroups.set(reason, entry);
  }
  const unassessedByReason = [...reasonGroups.entries()]
    .map(([reason, entry]) => ({
      reason,
      label: reasonLabel(reason),
      items: entry.items,
      kinds: kinds.filter((kind) => entry.reasons.has(kind.code)),
    }))
    .sort((left, right) => right.items - left.items || left.label.localeCompare(right.label));

  return {
    status: report.status,
    kinds,
    totalKinds: kinds.length,
    totalItems: report.rules.length,
    evaluatedKinds: kinds.filter((kind) => kind.evaluated > 0),
    completedKinds: kinds.filter((kind) => kind.unassessed === 0),
    partialKinds: kinds.filter((kind) => kind.evaluated > 0 && kind.unassessed > 0),
    unassessedKinds: kinds.filter((kind) => kind.unassessed > 0),
    evaluatedItems: report.rules.filter((rule) => rule.outcome !== "unassessed").length,
    unassessedItems: unassessedRules.length,
    triggeredItems: report.rules.filter((rule) => rule.outcome === "triggered").length,
    clearItems: report.rules.filter((rule) => rule.outcome === "clear").length,
    notApplicableItems: report.rules.filter((rule) => rule.outcome === "not_applicable").length,
    unassessedByReason,
    completedSections: report.sections.filter((section) => section.status === "completed").length,
    unassessedSections: report.sections.filter((section) => section.status === "unassessed").length,
    notApplicableSections: report.sections.filter((section) => section.status === "not_applicable")
      .length,
    totalSections: report.sections.length,
    findings: report.findings.length,
    hypotheses: report.hypotheses.length,
    claims: report.claims.length,
    citations: report.citations.length,
  };
}

/** 单个规则种类的结果短语；不把“未评估”写成“通过”。 */
export function kindOutcomeText(kind: RuleKindSummary): string {
  if (kind.evaluated === 0) return "尚无已评估项";
  if (kind.unassessed === 0 && kind.triggered === 0 && kind.notApplicable === 0) {
    return "均未触发";
  }
  if (kind.unassessed === 0 && kind.clear === 0 && kind.notApplicable === 0) {
    return "均触发";
  }
  if (kind.unassessed === 0 && kind.clear === 0 && kind.triggered === 0) {
    return "均不适用";
  }
  const evaluated: string[] = [];
  if (kind.triggered > 0) evaluated.push(`触发 ${kind.triggered} 项`);
  if (kind.clear > 0) evaluated.push(`未触发 ${kind.clear} 项`);
  if (kind.notApplicable > 0) evaluated.push(`不适用 ${kind.notApplicable} 项`);
  const head = evaluated.length > 0 ? evaluated.join("、") : "尚无已评估项";
  return kind.unassessed > 0 ? `${head}；另 ${kind.unassessed} 项未评估` : head;
}
