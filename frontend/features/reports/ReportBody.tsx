"use client";

/**
 * 报告正文：后端 `p5-markdown-v1` 渲染结果的受控展示。
 *
 * 解析为标题/列表/段落与段内 code、粗体、claim 锚点；不使用
 * `dangerouslySetInnerHTML`，原始 HTML 不会被执行。
 */
import { parseInline, parseReportMarkdown, type InlineToken } from "@/lib/reports/markdown";

function Inline({ text }: { text: string }) {
  return (
    <>
      {parseInline(text).map((token: InlineToken, index) => {
        if (token.kind === "code") {
          return <code key={index}>{token.text}</code>;
        }
        if (token.kind === "strong") {
          return <strong key={index}>{token.text}</strong>;
        }
        if (token.kind === "anchor") {
          return (
            <a key={index} href={token.href}>
              {token.text}
            </a>
          );
        }
        return <span key={index}>{token.text}</span>;
      })}
    </>
  );
}

export function ReportBody({ markdown }: { markdown?: string }) {
  const blocks = markdown ? parseReportMarkdown(markdown) : [];

  return (
    <section className="report-section" id="report-body" aria-labelledby="report-body-title">
      <div className="report-section__head">
        <h2 className="report-section__title" id="report-body-title">
          报告正文
        </h2>
        <span className="report-section__count">服务端渲染文本</span>
      </div>

      {blocks.length === 0 ? (
        <p className="report-note">
          该报告版本未提供渲染正文；请以上方结构化章节、规则与数值为准。
        </p>
      ) : (
        <div className="report-body">
          {blocks.map((block, index) => {
            if (block.kind === "heading") {
              return block.level === 2 ? (
                <h2 key={index}>{block.text}</h2>
              ) : (
                <h3 key={index}>{block.text}</h3>
              );
            }
            if (block.kind === "list") {
              return (
                <ul key={index}>
                  {block.items.map((item, itemIndex) => (
                    <li key={itemIndex} data-depth={item.depth}>
                      <Inline text={item.text} />
                    </li>
                  ))}
                </ul>
              );
            }
            return (
              <p key={index}>
                <Inline text={block.text} />
              </p>
            );
          })}
        </div>
      )}
      <p className="report-note">
        正文由服务端按 p5-markdown-v1 生成；其中数值链接指向本页的数值声明，不是原始表格定位。
      </p>
    </section>
  );
}
