/**
 * 已发布报告正文（`p5-markdown-v1`）的受控渲染。
 *
 * 后端 `render_diligence` 只生成标题、列表、段内 `code`/`**粗体**` 和
 * `[数值](#claim-<uuid>)` 锚点；这里按该子集解析为结构块，全部用 React 文本节点输出，
 * 不使用 `dangerouslySetInnerHTML`，因此原件/报告中的 HTML 不会被执行。
 */

export type ReportBlock =
  | { kind: "heading"; level: 2 | 3; text: string }
  | { kind: "list"; items: { depth: number; text: string }[] }
  | { kind: "paragraph"; text: string };

export type InlineToken =
  | { kind: "text"; text: string }
  | { kind: "code"; text: string }
  | { kind: "strong"; text: string }
  | { kind: "anchor"; href: string; text: string };

const RAW_ANCHOR = /^\s*<a id="[^"]*"><\/a>\s*$/;
const INLINE = /(`[^`]+`|\*\*[^*]+\*\*|\[[^\]]*\]\([^)]*\))/g;
const LINK = /^\[([^\]]*)\]\(([^)]*)\)$/;

export function parseInline(text: string): InlineToken[] {
  const tokens: InlineToken[] = [];
  let last = 0;
  for (const match of text.matchAll(INLINE)) {
    const index = match.index ?? 0;
    if (index > last) tokens.push({ kind: "text", text: text.slice(last, index) });
    const token = match[0];
    if (token.startsWith("`")) {
      tokens.push({ kind: "code", text: token.slice(1, -1) });
    } else if (token.startsWith("**")) {
      tokens.push({ kind: "strong", text: token.slice(2, -2) });
    } else {
      const link = LINK.exec(token);
      const label = link?.[1] ?? token;
      const href = link?.[2] ?? "";
      // 只有同页锚点（`#claim-…` / `#citation-…`）可点击；其他链接按文本显示，不导航。
      if (href.startsWith("#") && label) {
        tokens.push({ kind: "anchor", href, text: label });
      } else {
        tokens.push({ kind: "text", text: label });
      }
    }
    last = index + token.length;
  }
  if (last < text.length) tokens.push({ kind: "text", text: text.slice(last) });
  return tokens;
}

export function parseReportMarkdown(markdown: string): ReportBlock[] {
  const blocks: ReportBlock[] = [];
  let paragraph: string[] = [];
  let list: { depth: number; text: string }[] = [];

  const flushParagraph = () => {
    if (paragraph.length > 0) {
      blocks.push({ kind: "paragraph", text: paragraph.join(" ") });
      paragraph = [];
    }
  };
  const flushList = () => {
    if (list.length > 0) {
      blocks.push({ kind: "list", items: list });
      list = [];
    }
  };
  const flush = () => {
    flushParagraph();
    flushList();
  };

  for (const raw of markdown.split(/\r?\n/)) {
    if (RAW_ANCHOR.test(raw)) continue;
    const line = raw.trimEnd();
    if (line.trim() === "") {
      flush();
      continue;
    }
    if (line.startsWith("# ")) {
      flush();
      blocks.push({ kind: "heading", level: 2, text: line.slice(2).trim() });
      continue;
    }
    if (line.startsWith("## ")) {
      flush();
      blocks.push({ kind: "heading", level: 3, text: line.slice(3).trim() });
      continue;
    }
    const item = /^(\s*)-\s+(.*)$/.exec(line);
    if (item) {
      flushParagraph();
      list.push({ depth: (item[1] ?? "").length >= 2 ? 1 : 0, text: item[2] ?? "" });
      continue;
    }
    flushList();
    paragraph.push(line.trim());
  }
  flush();
  return blocks;
}
