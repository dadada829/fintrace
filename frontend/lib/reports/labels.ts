/**
 * 报告展示用的标签与文本格式。
 *
 * 只改变显示：金额仍是后端十进制字符串，分组由 `groupDecimal` 做纯字符串处理，
 * 不执行 value × scale 等财务换算（scale 如实标注为“单位倍数”）。
 */
import { groupDecimal } from "@/lib/ui/format";

import type {
  AnalysisPeriodView,
  CitationSource,
  EvidenceLink,
  GapReason,
  HypothesisView,
  InputGap,
  RuleOutcome,
  ReceivableMethod,
} from "./payload";

export const OUTCOME_LABELS: Record<RuleOutcome, string> = {
  triggered: "触发",
  clear: "未触发",
  not_applicable: "不适用",
  unassessed: "未评估",
};

export const OUTCOME_TONES: Record<RuleOutcome, "danger" | "ok" | "note" | "warning"> = {
  triggered: "danger",
  clear: "ok",
  not_applicable: "note",
  unassessed: "warning",
};

export const SECTION_STATUS_LABELS = {
  completed: "已生成",
  unassessed: "未评估",
  not_applicable: "不适用",
} as const;

export const SECTION_STATUS_TONES = {
  completed: "ok",
  unassessed: "warning",
  not_applicable: "note",
} as const;

export const GAP_REASON_LABELS: Record<GapReason, string> = {
  missing_input: "输入缺失",
  ambiguous: "输入存在歧义",
  source_conflict: "来源冲突",
  scope_mismatch: "口径不符",
  period_incomparable: "期间不可比",
  source_mismatch: "来源不符",
  source_unavailable: "来源不可用",
  policy_unconfigured: "判断标准尚未确定",
  resource_limit: "资源上限",
  execution_error: "执行错误",
};

export const HYPOTHESIS_STATUS_LABELS: Record<HypothesisView["status"], string> = {
  open: "待核实",
  low_confidence: "低置信",
  confirmed: "已确认",
  rejected: "已排除",
};

export const HYPOTHESIS_STATUS_TONES: Record<
  HypothesisView["status"],
  "info" | "warning" | "ok" | "note"
> = {
  open: "info",
  low_confidence: "warning",
  confirmed: "ok",
  rejected: "note",
};

export const SEVERITY_LABELS = {
  low: "低",
  medium: "中",
  high: "高",
  critical: "重大",
} as const;

export const SEVERITY_TONES = {
  low: "note",
  medium: "info",
  high: "warning",
  critical: "danger",
} as const;

export const EVIDENCE_STRENGTH_LABELS = {
  insufficient: "证据不足",
  qualified: "合格证据",
} as const;

export const CLAIM_SOURCE_KIND_LABELS = {
  fact: "直接事实",
  table_cell: "表格单元格",
  calculation: "派生计算",
} as const;

export const EVIDENCE_SOURCE_KIND_LABELS: Record<EvidenceLink["source_kind"], string> = {
  fact: "直接事实",
  table_cell: "表格单元格",
  narrative: "原文片段",
  calculation: "派生计算",
  peer_stat: "同业统计",
};

export const DOCUMENT_SOURCE_KIND_LABELS = {
  html_filing: "HTML 申报文件",
  native_pdf: "原生 PDF",
  scanned_pdf: "扫描 PDF",
} as const;

export const SCOPE_LABELS = {
  consolidated: "合并口径",
  parent: "母公司口径",
} as const;

export const MEASURE_UNIT_LABELS = {
  currency: "金额",
  ratio: "比率",
  days: "天",
} as const;

/** 报告内 measure.name 的展示名；未知名称原样显示（不猜语义）。 */
export const MEASURE_NAME_LABELS: Record<string, string> = {
  residual: "残差",
  change_amount: "利息费用变化金额",
  change_rate: "利息费用变化率",
  tolerance: "容差",
  days_increase: "周转天数差",
  current_days: "本年周转天数",
  prior_days: "上年周转天数",
  normalized_cost: "规范成本",
};

export function measureName(name: string): string {
  return MEASURE_NAME_LABELS[name] ?? name;
}

/** 财务值单位：常见量级译成中文，`currency` 只表示“金额”，货币代码另外显示。 */
export function unitLabel(unit: string): string {
  if (unit === "currency") return "";
  if (unit === "ratio") return "比率";
  if (unit === "days") return "天";
  if (unit === "million") return "百万";
  if (unit === "billion") return "十亿";
  if (unit === "thousand") return "千";
  return unit;
}

export function periodText(period: AnalysisPeriodView): string {
  if (period.kind === "point_in_time") return `时点 ${period.end}`;
  const range = `${period.start ?? "—"} 至 ${period.end}`;
  return period.kind === "average" ? `${range}（平均）` : range;
}

/** 数值 + 单位 + 币种；不乘 scale。 */
export function valueText(value: string, unit: string, currency: string | null): string {
  const monetaryCurrency = unit === "ratio" || unit === "days" ? "" : currency ?? "";
  return [groupDecimal(value), unitLabel(unit), monetaryCurrency].filter((part) => part !== "").join(" ");
}

export function measureText(value: string, unit: keyof typeof MEASURE_UNIT_LABELS): string {
  return `${groupDecimal(value)} ${MEASURE_UNIT_LABELS[unit]}`;
}

/** 单位倍数如实标注；不把它乘进金额。 */
export function scaleText(scale: number): string {
  return scale === 1 ? "" : `单位倍数 ×${groupDecimal(String(scale))}`;
}

export function gapText(gap: InputGap): string {
  return `${GAP_REASON_LABELS[gap.reason]}：${gap.detail}`;
}

export function citationLocator(source: CitationSource): string {
  if (source.kind === "html_text") {
    const locator = source.text_locator;
    return `原文金额 · 节点 ${locator.element_id} · 字符 ${locator.start}–${locator.end}`;
  }
  if (source.kind === "table_cell") {
    if (source.page !== null) {
      return `PDF 第 ${source.page} 页 · ${source.bbox ? "区域定位" : "页级定位"}`;
    }
    const header = source.header_path.length > 0 ? ` · 表头 ${source.header_path.join(" / ")}` : "";
    return `表 ${source.table_ordinal} · 行 ${source.row} · 列 ${source.col}${header}`;
  }
  if (source.page !== null) {
    return `PDF 第 ${source.page} 页 · 定位精度见来源页`;
  }
  const anchor = source.source_anchor ? ` · 锚点 ${source.source_anchor}` : "";
  return `页码未提供${anchor}`;
}

export function receivablePrecisionText(method: ReceivableMethod): string[] {
  return method.reported_precision.map(
    ([, unit, places]) => `原单位 ${unit}：原文 ${places} 位小数`,
  );
}

export function claimAnchor(claimId: string): string {
  return `claim-${claimId}`;
}

export function citationAnchor(citationId: string): string {
  return `citation-${citationId}`;
}
