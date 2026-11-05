/**
 * 面向普通阅读者的业务名称与去技术化处理。
 *
 * 数据来源：
 * - 指标中文名来自后端 `backend/app/facts/metric_dict.py`（`MetricDef.name_cn`），
 *   由该字典生成 `metric-labels.json`，不在前端自造名称；
 * - 规则名称来自后端 `backend/app/rules/catalog.py` 的 `RuleDefinition.title`；
 * - 角色名称对应 `catalog.py` 的 RuleInput.role；
 * - 缺口标识沿用 `rule:期间:原因` 的既有结构，只把已知原因翻译成业务语言。
 *
 * 未登记名称时显示明确的缺失提示，不从 UUID、哈希或代码推导名称。
 */
import type {
  CitationViewPayload,
  ClaimPayload,
  ReportViewPayload,
} from "./payload";
import metricLabels from "./metric-labels.json";
import { measureName, unitLabel } from "./labels";

export const RULE_TITLES: Record<string, string> = {
  R01: "资产负债权益勾稽",
  R02: "资产组成勾稽",
  R03: "负债组成勾稽",
  R04: "收入成本毛利勾稽",
  R05: "现金变动及完整组成项勾稽",
  R06: "营收与经营现金流跨期背离",
  R07: "应收周转异动",
  R08: "存货周转异动",
  R09: "商誉相对净资产集中度",
  R10: "同业毛利率偏离",
  R11: "审计意见与持续经营披露",
  R12: "重大会计政策变更披露",
  R13: "利息费用年度变化（描述性分析）",
};

export function ruleName(code: string): string {
  const title = RULE_TITLES[code];
  return title ? `${code} ${title}` : `规则 ${code}`;
}

/** 规则标题（不带代码），用于已经单独展示代码的列表。 */
export function ruleTitle(code: string): string {
  return RULE_TITLES[code] ?? `规则 ${code}`;
}

/** 章节名称的业务解释；不改变后端章节状态，只帮助读者理解覆盖范围。 */
export const SECTION_LABELS: Record<string, string> = {
  分析范围与版本: "分析范围与版本",
  输入质量: "输入质量",
  勾稽: "账表勾稽（资产负债权益等）",
  异动: "跨期异动（营收、现金流与周转）",
  同业: "同业比较",
  治理披露: "治理披露（审计意见与会计政策）",
  重大及一般发现: "已核实发现",
  待核实及被排除假设: "待核实与被排除事项",
  未评估与外部失败: "未评估与外部失败",
  方法与限制: "方法与限制",
  数字与引用清单: "数字与引用清单",
};

export function sectionLabel(name: string): string {
  return SECTION_LABELS[name] ?? name;
}

const METRIC_LABELS = metricLabels as Record<string, string>;

export function metricName(code: string | null | undefined): string {
  if (!code) return "指标名称未登记";
  return METRIC_LABELS[code] ?? "指标名称未登记";
}

export const ROLE_LABELS: Record<string, string> = {
  assets: "资产",
  liabilities: "负债",
  equity: "所有者权益",
  revenue: "营业收入",
  cost: "营业成本",
  gross_profit: "毛利",
  current: "流动项目",
  noncurrent: "非流动项目",
  opening: "期初现金",
  closing: "期末现金",
  operating: "经营活动",
  investing: "投资活动",
  financing: "筹资活动",
  fx: "汇率影响",
  goodwill: "商誉",
  inventory: "存货",
  receivables: "应收款项",
  current_interest_expense: "本期利息费用",
  prior_interest_expense: "上期利息费用",
};

export function roleName(role: string): string {
  return ROLE_LABELS[role] ?? "输入项";
}

const GAP_REASON_LABELS: Record<string, string> = {
  missing_input: "输入缺失",
  missing_annual_evidence: "缺少完整年度证据",
  negative_expense: "负费用需单独核验",
  nonpositive_denominator: "上期金额不为正，变化率未评估",
  ambiguous: "输入存在歧义",
  source_conflict: "来源冲突",
  scope_mismatch: "口径不符",
  period_incomparable: "期间不可比",
  source_mismatch: "来源不符",
  source_unavailable: "来源不可用",
  policy_unconfigured: "判断标准尚未确定",
  resource_limit: "资源上限",
  execution_error: "执行错误",
  unqualified_evidence: "未完成独立核验",
  insufficient_evidence: "证据不足",
  missing_evidence: "缺少证据",
};

/**
 * 缺口标识形如 `R05:2023-09-30:unqualified_evidence`；只按这一已知结构拆解，
 * 不对任意文本做模式替换。
 */
export function gapTokenLabel(token: string): string {
  const parts = token.split(":");
  if (parts.length === 3) {
    const [rule, period, reason] = parts as [string, string, string];
    return `${ruleName(rule)} · ${period} · ${GAP_REASON_LABELS[reason] ?? "原因未登记"}`;
  }
  return GAP_REASON_LABELS[token] ?? "未登记缺口";
}

export function reasonLabel(reason: string | null | undefined): string {
  if (!reason) return "原因未登记";
  return GAP_REASON_LABELS[reason] ?? "原因未登记";
}

/** `p5-rule:R04:tolerance` → `R04 收入成本毛利勾稽 · 容差`。 */
export function formulaLabel(formulaId: string | null | undefined): string {
  if (!formulaId) return "计算公式未登记";
  const match = /^p5-rule:(R\d{2}):(.+)$/.exec(formulaId);
  if (!match) return "计算公式未登记";
  return `${ruleName(match[1]!)} · ${measureName(match[2]!)}`;
}

/** 直接事实的单位若已是常见量级，直接显示“百万/十亿”，不再重复倍数。 */
export function businessUnit(unit: string): string {
  if (unit === "million") return "百万";
  if (unit === "billion") return "十亿";
  if (unit === "thousand") return "千";
  return unitLabel(unit);
}

export function claimNumberLabel(indexes: ReportIndexes, claimId: string): string {
  const number = indexes.claimNumber.get(claimId);
  return number ? `数值 ${number}` : "数值";
}

export function citationNumberLabel(indexes: ReportIndexes, citationId: string): string {
  const number = indexes.citationNumber.get(citationId);
  return number ? `引用 ${number}` : "引用";
}

export function documentLabel(
  docId: string,
  documents: ReportViewPayload["analysis_scope"]["documents"],
  names: Map<string, string | null> = new Map(),
): string {
  const index = documents.findIndex((document) => document.doc_id === docId);
  const number = index >= 0 ? `申报文件 ${index + 1}` : "申报文件";
  const filename = names.get(docId);
  return filename ? `${number}（${filename}）` : `${number}（文件名未登记）`;
}

/** 来源页只带 1 起的文档序号和引用序号，不在普通 URL 中暴露 UUID。 */
export function sourceHref(
  runId: string,
  docId: string,
  documents: ReportViewPayload["analysis_scope"]["documents"],
  citationNo: number,
  returnTo?: { kind: "citation" | "claim"; number: number },
): string | null {
  const index = documents.findIndex((document) => document.doc_id === docId);
  if (index < 0 || citationNo < 1) return null;
  const base = `/reports/${runId}/source/${index + 1}?citation=${citationNo}`;
  return returnTo && returnTo.number > 0
    ? `${base}&from=${returnTo.kind}-${returnTo.number}`
    : base;
}

/** 实现说明转成业务语言；只替换已知短语，不改写业务事实。 */
const BUSINESS_PHRASES: Array<[string, string]> = [
  ["在冻结政策和合格输入范围内未触发此规则", "在已确定的分析标准和可用输入范围内，未触发该规则"],
  ["冻结的 P2 容差内", "已确定的容差内"],
  ["P2 计算拒绝输入", "计算规则拒绝输入"],
  ["相应输入、政策或命题证据尚未齐备", "相应输入、判断标准或核验证据尚未齐备"],
  ["没有针对该期间和命题的合格文本核验", "没有针对该期间和事项的合格文本核验"],
  ["未冻结此规则阈值", "该规则的判断标准尚未确定"],
  ["同业样本量及离群政策尚未冻结", "同业样本范围和离群判断标准尚未确定"],
  ["无法评估不等于低风险。", ""],
  ["命题", "事项"],
  ["独立来源核验未覆盖全部输入；相关数值仍按原件抽取呈现，核验状态列在数字声明下。", "部分输入未完成独立来源核验；页面保留原始数值与来源，核验状态见“数值与依据”。"],
  ["数值由冻结输入和 Decimal 计算产生，模型不能改值。", "数值由已登记输入按精确十进制计算，模型不参与改值。"],
  ["风险等级取自绑定的政策配置，其依据保存在结构化产物中。", "风险等级取自已确定的分析标准，依据保存在报告记录中。"],
  ["冻结政策", "已确定的分析标准"],
  ["冻结输入", "已登记输入"],
  ["结构化产物", "报告记录"],
  ["Decimal", "精确十进制"],
];

export function businessText(text: string): string {
  let result = text;
  for (const [source, target] of BUSINESS_PHRASES) {
    result = result.split(source).join(target);
  }
  return result;
}

export interface ReportIndexes {
  claimNumber: Map<string, number>;
  citationNumber: Map<string, number>;
  findingNumber: Map<string, number>;
  hypothesisNumber: Map<string, number>;
}

export function buildIndexes(payload: ReportViewPayload): ReportIndexes {
  return {
    claimNumber: new Map(payload.claims.map((claim, index) => [claim.claim_id, index + 1])),
    citationNumber: new Map(
      payload.citations.map((citation, index) => [citation.citation_id, index + 1]),
    ),
    findingNumber: new Map(
      payload.findings.map((finding, index) => [finding.finding_id, index + 1]),
    ),
    hypothesisNumber: new Map(
      payload.hypotheses.map((hypothesis, index) => [hypothesis.hypothesis_id, index + 1]),
    ),
  };
}

export const claimAnchorId = (number: number) => `claim-${number}`;
export const citationAnchorId = (number: number) => `citation-${number}`;
export const findingAnchorId = (number: number) => `finding-${number}`;
export const hypothesisAnchorId = (number: number) => `hypothesis-${number}`;
export const readerMetricAnchorId = (number: number) => `reader-metric-${number}`;
export const readerSectionAnchorId = (key: string) => `report-body-${key}`;

export interface ReportDisplayContext {
  entityId: string;
  inputSha256: string;
  policySha256: string;
  evidenceSha256: string;
  docIds: string[];
  docSha256: string[];
  claimIds: string[];
  hypothesisIds: string[];
  claimNumbers: Map<string, number>;
}

export function displayContext(payload: ReportViewPayload, indexes: ReportIndexes): ReportDisplayContext {
  return {
    entityId: payload.analysis_scope.entity_id,
    inputSha256: payload.input_sha256,
    policySha256: payload.policy_sha256,
    evidenceSha256: payload.evidence_sha256,
    docIds: payload.analysis_scope.documents.map((document) => document.doc_id),
    docSha256: payload.analysis_scope.documents.map((document) => document.file_sha256),
    claimIds: payload.claims.map((claim) => claim.claim_id),
    hypothesisIds: payload.hypotheses.map((hypothesis) => hypothesis.hypothesis_id),
    claimNumbers: indexes.claimNumber,
  };
}

const FINDING_SEVERITY_LABELS: Record<string, string> = {
  low: "低",
  medium: "中",
  high: "高",
  critical: "重大",
};

const HYPOTHESIS_STATUS_LABELS: Record<string, string> = {
  open: "待核实",
  low_confidence: "低置信",
  confirmed: "已确认",
  rejected: "已排除",
};

const RULE_OUTCOME_LABELS: Record<string, string> = {
  triggered: "触发",
  clear: "未触发",
  not_applicable: "不适用",
  unassessed: "未评估",
};

/**
 * 清理报告正文中的内部标识。
 *
 * 只按“已知字段值 + 已知行结构”处理：
 * - 精确替换本报告登记的主体/摘要/文档 ID；
 * - 按 `- 文档 …`、`- 来源文档 …`、`- 缺口：…` 等固定结构改写；
 * - 精确移除本报告 claim/hypothesis 的“声明/命题”后缀。
 * 不使用“删除所有长十六进制串”之类的宽泛正则，避免误删业务内容。
 */
export function sanitizeReportMarkdown(
  markdown: string,
  context: ReportDisplayContext,
): string {
  const docIndex = new Map(context.docIds.map((docId, index) => [docId, index + 1]));
  const exactReplacements: Array<[string, string]> = [
    [context.entityId, "企业（名称未登记）"],
    [context.inputSha256, ""],
    [context.policySha256, ""],
    [context.evidenceSha256, ""],
  ];
  for (const hash of context.docSha256) exactReplacements.push([hash, ""]);
  const replacements = exactReplacements.filter(([value]) => value.length > 0);

  const lines = markdown.split(/\r?\n/).map((original) => {
    const line = original;
    if (/^<a id="[^"]+"><\/a>$/.test(line)) return "";
    if (/^主体：/.test(line)) return "";
    if (/^冻结输入：/.test(line)) return "";
    if (/^政策：/.test(line)) return "";

    const coverage = /^覆盖状态：(completed|degraded)$/.exec(line);
    if (coverage) return `覆盖状态：${coverage[1] === "completed" ? "完整" : "降级"}`;

    const sectionStatus = /^章节状态：(completed|unassessed|not_applicable)$/.exec(line);
    if (sectionStatus) {
      const labels: Record<string, string> = {
        completed: "已完成",
        unassessed: "未评估",
        not_applicable: "不适用",
      };
      return `章节状态：${labels[sectionStatus[1]!] ?? "未登记"}`;
    }

    const unitLine = /^(\s*- \[[^\]]+\]\(#claim-[^)]+\) )([a-z_]+)$/.exec(line);
    if (unitLine) return `${unitLine[1]}${unitLabel(unitLine[2]!)}`.trimEnd();

    const documentLine = /^- 文档 `([0-9a-f-]{36})`；原件摘要 `[0-9a-f]{64}`$/.exec(line);
    if (documentLine) {
      const number = docIndex.get(documentLine[1]!);
      return number
        ? `- 申报文件 ${number}（名称未在报告中登记）`
        : "- 申报文件（名称未在报告中登记）";
    }

    const sourceLine = /^(\s*)- 来源文档 `([0-9a-f-]{36})`；原件摘要 `[0-9a-f]{64}`$/.exec(line);
    if (sourceLine) {
      const number = docIndex.get(sourceLine[2]!);
      return number
        ? `${sourceLine[1]}- 来源：申报文件 ${number}`
        : `${sourceLine[1]}- 来源：申报文件（名称未登记）`;
    }

    const gapLine = /^- 缺口：`(.+)`$/.exec(line);
    if (gapLine) return `- 缺口：${gapTokenLabel(gapLine[1]!)}`;

    const ruleLine = /^(\s*- )R(\d{2})( \/ `[^`]+`：)([a-z_]+)(；.*)$/.exec(line);
    if (ruleLine) {
      const outcome = RULE_OUTCOME_LABELS[ruleLine[4]!];
      if (outcome) {
        return `${ruleLine[1]}${ruleName(`R${ruleLine[2]}`)}${ruleLine[3]}${outcome}${ruleLine[5]}`;
      }
    }

    for (const [status, label] of Object.entries(HYPOTHESIS_STATUS_LABELS)) {
      if (line.startsWith(`- ${status}：`)) return `- ${label}：${line.slice(status.length + 3)}`;
    }
    for (const [severity, label] of Object.entries(FINDING_SEVERITY_LABELS)) {
      if (line.startsWith(`- ${severity}：`)) return `- ${label}：${line.slice(severity.length + 3)}`;
    }

    let result = line;
    for (const [value, replacement] of replacements) {
      result = result.split(value).join(replacement);
    }
    for (const claimId of context.claimIds) {
      result = result.split(`；声明 \`${claimId}\``).join("");
      const number = context.claimNumbers.get(claimId);
      if (number) {
        result = result.split(`(#claim-${claimId})`).join(`(#claim-${number})`);
      }
    }
    for (const hypothesisId of context.hypothesisIds) {
      result = result.split(`；命题 \`${hypothesisId}\``).join("");
    }
    const unitAfter = /^(\s*- \[[^\]]+\]\(#claim-[^)]+\) )([a-z_]+)$/.exec(result);
    if (unitAfter) result = `${unitAfter[1]}${unitLabel(unitAfter[2]!)}`.trimEnd();
    return result;
  });

  return lines
    .join("\n")
    .replace(/\n{3,}/g, "\n\n")
    .replace(/[ \t]+$/gm, "")
    .trim();
}

export function claimTitle(claim: ClaimPayload): string {
  if (claim.source_kind === "calculation") return "派生计算值";
  return "直接事实值";
}

export function relatedClaimsCount(
  claimId: string,
  citations: CitationViewPayload[],
): number {
  return citations.filter((citation) => citation.claim_ids.includes(claimId)).length;
}
