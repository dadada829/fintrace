"use client";

/**
 * 报告正文：只渲染服务端已校验的 `reader` 块。
 *
 * 历史报告没有 `reader` 时明确提示“正文未生成”，不再把内部 Markdown 的
 * “输入质量/方法与限制”两节当作完整正文。正文事实、数字、规则和证据
 * 均由可点击的核查入口指向本页已登记的结构化记录。
 */
import {
  citationAnchorId,
  citationNumberLabel,
  claimAnchorId,
  claimNumberLabel,
  hypothesisAnchorId,
  readerMetricAnchorId,
  readerSectionAnchorId,
  ruleName,
  type ReportIndexes,
} from "@/lib/reports/business";
import type {
  ReaderParagraphView,
  ReaderSectionView,
  ReaderView,
} from "@/lib/reports/payload";

export const READER_CHAPTERS = {
  scope: { label: "范围与材料", kicker: "SCOPE" },
  executive_summary: { label: "执行摘要", kicker: "SUMMARY" },
  financial_analysis: { label: "财务表现", kicker: "FINANCIALS" },
  checks_and_findings: { label: "检查与发现", kicker: "CHECKS" },
  unresolved: { label: "待补材料", kicker: "OPEN ITEMS" },
  methodology: { label: "方法与限制", kicker: "METHOD" },
};

function ParagraphEvidence({
  paragraph,
  indexes,
  metricNumber,
}: {
  paragraph: ReaderParagraphView;
  indexes: ReportIndexes;
  metricNumber: Map<string, number>;
}) {
  const chips: Array<{ key: string; href: string; label: string; title?: string }> = [];
  for (const claimId of paragraph.claim_ids) {
    const number = indexes.claimNumber.get(claimId);
    if (number) {
      chips.push({
        key: `claim-${claimId}`,
        href: `#${claimAnchorId(number)}`,
        label: claimNumberLabel(indexes, claimId),
        title: "查看该数值的来源与计算依据",
      });
    }
  }
  for (const metricId of paragraph.metric_ids) {
    const number = metricNumber.get(metricId);
    if (number) {
      chips.push({
        key: `metric-${metricId}`,
        href: `#${readerMetricAnchorId(number)}`,
        label: `计算 ${number}`,
        title: "查看该派生指标的公式与登记数值",
      });
    }
  }
  for (const citationId of paragraph.citation_ids) {
    const number = indexes.citationNumber.get(citationId);
    if (number) {
      chips.push({
        key: `citation-${citationId}`,
        href: `#${citationAnchorId(number)}`,
        label: citationNumberLabel(indexes, citationId),
        title: "查看该结论对应的原文片段",
      });
    }
  }
  for (const code of paragraph.rule_codes) {
    chips.push({
      key: `rule-${code}`,
      href: "#report-rules",
      label: code,
      title: `${ruleName(code)}：查看规则结果`,
    });
  }
  for (const hypothesisId of paragraph.hypothesis_ids) {
    const number = indexes.hypothesisNumber.get(hypothesisId);
    if (number) {
      chips.push({
        key: `hypothesis-${hypothesisId}`,
        href: `#${hypothesisAnchorId(number)}`,
        label: `事项 ${number}`,
        title: "查看待核实或被排除事项",
      });
    }
  }
  if (chips.length === 0) return null;
  return (
    <details className="report-body__evidence">
      <summary>查看本段依据（{chips.length}）</summary>
      <ul className="chips" aria-label="本段依据">
        {chips.map((chip) => (
          <li key={chip.key}>
            <a className="chip" href={chip.href} title={chip.title}>
              {chip.label}
            </a>
          </li>
        ))}
      </ul>
    </details>
  );
}

function ReaderSection({
  section,
  number,
  indexes,
  metricNumber,
}: {
  section: ReaderSectionView;
  number: number;
  indexes: ReportIndexes;
  metricNumber: Map<string, number>;
}) {
  return (
    <section className="report-body__section" id={readerSectionAnchorId(section.key)}>
      <p className="page-kicker">{String(number).padStart(2, "0")} / {READER_CHAPTERS[section.key].kicker}</p>
      <h3>{section.title}</h3>
      {section.paragraphs.map((paragraph, index) => (
        <div className="report-body__paragraph" key={`${section.key}-${index}`}>
          <p>{paragraph.text}</p>
          <ParagraphEvidence
            paragraph={paragraph}
            indexes={indexes}
            metricNumber={metricNumber}
          />
        </div>
      ))}
    </section>
  );
}

export function ReportBody({
  reader,
  indexes,
}: {
  reader?: ReaderView;
  indexes: ReportIndexes;
}) {
  if (!reader) {
    return (
      <section className="report-section" id="report-body" aria-labelledby="report-body-title">
        <div className="report-section__head">
          <h2 className="report-section__title" id="report-body-title">
            报告正文
          </h2>
          <span className="badge badge--warning">正文未生成</span>
        </div>
        <p className="report-note report-note--warning">
          这份已发布底稿提供规则检查结果、财务数值和原文证据。没有可阅读的模型正文。
        </p>
      </section>
    );
  }

  const metricNumber = new Map(
    reader.metrics.map((metric, index) => [metric.metric_id, index + 1]),
  );

  return (
    <section className="report-section" id="report-body" aria-labelledby="report-body-title">
      <div className="report-reader-notice">
        <div className="report-section__head">
          <h2 className="report-section__title" id="report-body-title">报告正文</h2>
          <span className="badge badge--ok">正文已生成</span>
        </div>
        <p className="report-reader-note">正文已通过服务端校验。可展开各段依据，核对已登记的数字、计算和原文。</p>
      </div>

      {reader.generation.prompt_version === "p7-report-writer-prompt-v1" ? (
        <p className="status status--warning" role="note">
          这份历史报告的期间变化方向和毛利率变化表述尚需复核。原文保持存档；建议创建新报告后阅读。
        </p>
      ) : reader.generation.prompt_version === "p7-report-writer-prompt-v2" ? (
        <p className="status status--warning" role="note">
          这份历史报告的期间变化方向表述尚需复核。原文保持存档；建议创建新报告后阅读。
        </p>
      ) : null}

      <div className="report-body">
        {reader.sections.map((section, index) => (
          <ReaderSection
            key={section.key}
            section={section}
            number={index + 1}
            indexes={indexes}
            metricNumber={metricNumber}
          />
        ))}
      </div>

      <details className="report-generated report-metrics" id="report-metrics">
        <summary>本报告用到的计算（{reader.metrics.length}）</summary>
        <ol className="report-metrics__list">
          {reader.metrics.map((metric, index) => (
            <li id={readerMetricAnchorId(index + 1)} key={metric.metric_id}>
              <div className="report-metrics__head">
                <strong>{metric.label}</strong>
                <span className="num">{metric.display}</span>
              </div>
              <p className="report-note">
                期间：{metric.period.start ?? "—"} 至 {metric.period.end}；公式：{metric.formula}
              </p>
              <p className="report-note">{metric.basis}</p>
              <div className="citation__meta">
                <span>登记数值：</span>
                {metric.claim_ids.map((claimId) => {
                  const number = indexes.claimNumber.get(claimId);
                  return number ? (
                    <a key={claimId} href={`#${claimAnchorId(number)}`}>
                      {claimNumberLabel(indexes, claimId)}
                    </a>
                  ) : null;
                })}
              </div>
            </li>
          ))}
        </ol>
      </details>

      <details className="report-generated report-generation">
        <summary>报告生成说明与模型用量</summary>
        <dl className="report-facts report-facts--compact">
          <div>
            <dt>配置模型</dt>
            <dd>{reader.generation.configured_model}</dd>
          </div>
          <div>
            <dt>实际返回模型</dt>
            <dd>{reader.generation.actual_model}</dd>
          </div>
          <div>
            <dt>调用状态</dt>
            <dd>成功并已校验</dd>
          </div>
          <div>
            <dt>用量</dt>
            <dd>
              输入 {reader.generation.usage.prompt_tokens} · 输出{" "}
              {reader.generation.usage.completion_tokens} · 合计{" "}
              {reader.generation.usage.total_tokens} tokens
            </dd>
          </div>
        </dl>
        <p className="report-note">
          正文由模型依据本报告登记的材料组织，并经过结构、数字和引用校验；这些校验不能代替人工财务审阅。
        </p>
      </details>

      <p className="report-note">
        正文中的“数值·计算·引用·规则”标签可返回对应核查记录；计算值由后端按登记数值确定性计算，
        模型不参与改值。正文未覆盖的部分仍以“未评估事项”中的缺口记录为准。
      </p>
    </section>
  );
}
