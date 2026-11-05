import type { CitationSource } from "@/lib/reports/payload";

/** 仅展示服务端核验后的摘要，保留两项十进制字符串，不在浏览器归一金额。 */
export function NormalizationDetails({ source }: { source: CitationSource }) {
  const proof = source.kind === "table_cell" ? source.normalization_proof : undefined;
  if (!proof) return null;

  return (
    <div className="normalization-note" role="note" aria-label="费用归一来源说明">
      <dl className="normalization-values">
        <div>
          <dt>原格数值</dt>
          <dd>{proof.source_value}</dd>
        </div>
        <div>
          <dt>合格费用</dt>
          <dd>{proof.qualified_value}</dd>
        </div>
      </dl>
      <p className="report-note">
        原表以括号表示费用扣减，费用金额依据原始绑定记录为正；原格和原文保持不变。
      </p>
    </div>
  );
}
