import type { MutableRefObject } from "react";
import type { SourceHtml } from "@/lib/api/schemas";

/** 展示服务端已复查的真实节点；字符区间按 Unicode 字符解释。 */
export function TextAmountSource({ source, cellRefs }: {
  source: SourceHtml;
  cellRefs: MutableRefObject<Map<string, HTMLElement>>;
}) {
  if (source.target.kind !== "html_text") return null;
  const { text_locator: locator, cell_id: cellId } = source.target;
  const characters = Array.from(locator.row_text);
  return (
    <article className="source-paragraph source-paragraph--target" tabIndex={-1}
      aria-label="目标原文金额" aria-current="true"
      ref={(node) => {
        if (node) cellRefs.current.set(cellId, node);
        else cellRefs.current.delete(cellId);
      }}>
      <p className="report-note">{source.target.header_path.join(" / ")}</p>
      <p style={{ whiteSpace: "pre-wrap" }}>
        {characters.slice(0, locator.start).join("")}
        <mark className="source-highlight">{characters.slice(locator.start, locator.end).join("")}</mark>
        {characters.slice(locator.end).join("")}
      </p>
      <details><summary>查看原文位置</summary>
        <p className="report-note">披露块 {locator.disclosure_id} · 节点 {locator.element_id} · 字符 {locator.start}–{locator.end}</p>
      </details>
    </article>
  );
}
