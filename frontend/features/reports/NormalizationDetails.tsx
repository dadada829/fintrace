import type { CitationSource } from "@/lib/reports/payload";

/** 仅展示服务端核验后的摘要，保留两项十进制字符串，不在浏览器归一金额。 */
export function NormalizationDetails({ source }: { source: CitationSource }) {
  const proof = source.kind === "table_cell" ? source.normalization_proof : undefined;
  if (!proof) return null;
  const zero = proof.transformation === "fixed_zero";

  return (
    <div className="normalization-note" role="note" aria-label={zero ? "现金支付零值来源说明" : "费用归一来源说明"}>
      <dl className="normalization-values">
        <div>
          <dt>{zero ? "原格文本" : "原格数值"}</dt>
          <dd>{zero && source.kind === "table_cell" ? source.raw_text : proof.source_value}</dd>
        </div>
        <div>
          <dt>{zero ? "现金支付金额" : "合格费用"}</dt>
          <dd>{proof.qualified_value}</dd>
        </div>
      </dl>
      <p className="report-note">
        {zero
          ? "原表以破折号表示零，原始标准绑定已确认为零支付；原格和原文保持不变。"
          : "原表以括号表示费用扣减，费用金额依据原始绑定记录为正；原格和原文保持不变。"}
      </p>
    </div>
  );
}
