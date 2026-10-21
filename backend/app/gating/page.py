"""P6 最小本地审批页（ADR-0057 D9）。

它不是 P7 的完整工作台，但必须是真实人类闭环：

- 令牌只保存在内存变量里，不写 URL、localStorage、sessionStorage 或 Cookie；
- 工具/参数/理由全部用 `textContent` 渲染，不使用 `innerHTML`；
- 危险确认目标来自服务端审批绑定，不由模型内容生成；
- 静态脚本受 CSP nonce 限制，无第三方脚本、无外部图片/链接自动打开；
- 数据请求带 Authorization header，审批决定走认证 API。
"""

from __future__ import annotations

import html
import secrets


def render_approval_page(*, nonce: str) -> str:
    safe_nonce = html.escape(nonce, quote=True)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FinTrace P6 审批</title>
<style nonce="{safe_nonce}">
:root {{ color-scheme: light dark; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }}
body {{ margin: 0; padding: 24px; max-width: 980px; margin-inline: auto; }}
h1 {{ font-size: 20px; margin: 0 0 16px; }}
.row {{ display: flex; gap: 8px; align-items: center; margin-bottom: 16px; }}
input[type=password] {{ flex: 1; padding: 8px; }}
button {{ padding: 8px 12px; cursor: pointer; }}
.card {{ border: 1px solid #8884; border-radius: 8px; padding: 12px; margin: 10px 0; }}
.card h2 {{ font-size: 16px; margin: 0 0 8px; }}
.meta {{
  font-size: 13px; opacity: .85; margin: 2px 0;
  white-space: pre-wrap; word-break: break-word;
}}
.risk {{ font-weight: 600; }}
.risk-L3 {{ color: #b00020; }}
#status {{ min-height: 20px; font-size: 13px; opacity: .8; }}
.empty {{ opacity: .7; }}
</style>
</head>
<body>
<h1>FinTrace P6 审批</h1>
<p class="meta">令牌只保存在当前页面内存；刷新后需重新输入。模型无法读取此令牌。</p>
<div class="row">
  <input id="token" type="password" autocomplete="off" spellcheck="false"
         placeholder="操作者令牌（仅内存）">
  <button id="load" type="button">加载待办</button>
</div>
<div id="status" role="status"></div>
<div id="list"></div>
<script nonce="{safe_nonce}">
"use strict";
const API = "/api/v1";
let token = "";
let controller = null;
let listRequest = 0;

function setStatus(text) {{
  document.getElementById("status").textContent = text;
}}

function el(tag, text, cls) {{
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = String(text);
  if (cls) node.className = cls;
  return node;
}}

async function api(path, options) {{
  const opts = Object.assign({{}}, options || {{}});
  opts.headers = Object.assign({{}}, opts.headers || {{}}, {{
    "Authorization": "Bearer " + token,
    "X-Requested-With": "fintrace-governance"
  }});
  const response = await fetch(API + path, opts);
  if (response.status === 401) throw new Error("令牌无效或已失效");
  const body = await response.json();
  if (!response.ok || body.code !== "OK") {{
    throw new Error((body && body.message) || ("HTTP " + response.status));
  }}
  return body.data;
}}

function approvalCard(item) {{
  const card = el("div", null, "card");
  const title = el("h2", item.tool + " · " + item.risk, "risk risk-" + item.risk);
  card.appendChild(title);
  card.appendChild(el("div", "影响：" + (item.impact_summary || ""), "meta"));
  card.appendChild(el("div", "目标：" + JSON.stringify(item.target_scope || {{}}), "meta"));
  card.appendChild(el("div", "资源：" + JSON.stringify(item.resource_scope || {{}}), "meta"));
  card.appendChild(el("div", "预算：" + JSON.stringify(item.budget_scope || {{}}), "meta"));
  card.appendChild(el("div", "到期：" + item.expires_at + " · 代次 " + item.generation, "meta"));
  card.appendChild(el("div", "意图摘要：" + item.intent_sha256, "meta"));

  const actions = el("div", "row");
  const approve = el("button", "批准", null);
  approve.type = "button";
  approve.addEventListener("click", async function () {{
    let confirmTarget = null;
    if (item.risk === "L3") {{
      const expected = (item.target_scope && item.target_scope.name) || "";
      confirmTarget = window.prompt("L3 破坏性动作：请逐字输入目标名称以确认\\n" + expected, "");
      if (confirmTarget === null) return;
    }}
    const reason = window.prompt("批准理由（必填）", "");
    if (reason === null || !reason.trim()) return;
    await decide(item, "approve", reason, confirmTarget);
  }});

  const deny = el("button", "拒绝", null);
  deny.type = "button";
  deny.addEventListener("click", async function () {{
    const reason = window.prompt("拒绝理由（必填）", "");
    if (reason === null || !reason.trim()) return;
    await decide(item, "deny", reason, null);
  }});
  actions.appendChild(approve);
  actions.appendChild(deny);
  card.appendChild(actions);
  return card;
}}

async function decide(item, decision, reason, confirmTarget) {{
  setStatus("提交审批决定…");
  try {{
    await api("/approvals/" + encodeURIComponent(item.approval_id) + "/decisions", {{
      method: "POST",
      headers: {{ "Content-Type": "application/json" }},
      body: JSON.stringify({{
        decision_request_id: crypto.randomUUID(),
        expected_version: item.expected_version,
        intent_sha256: item.intent_sha256,
        decision: decision,
        reason: reason,
        confirm_target: confirmTarget
      }})
    }});
    setStatus("决定已提交");
    await loadApprovals();
  }} catch (error) {{
    setStatus("提交失败：" + error.message);
  }}
}}

async function loadApprovals() {{
  const request = ++listRequest;
  if (!token) {{ setStatus("请先输入令牌"); return; }}
  setStatus("加载中…");
  const list = document.getElementById("list");
  list.replaceChildren();
  try {{
    const items = await api("/approvals?statuses=pending&limit=100");
    if (request !== listRequest) return;
    if (!items.length) {{
      list.appendChild(el("p", "当前没有待审批项。", "empty"));
    }} else {{
      for (const item of items) list.appendChild(approvalCard(item));
    }}
    setStatus("共 " + items.length + " 项待办");
  }} catch (error) {{
    if (request !== listRequest) return;
    setStatus("加载失败：" + error.message);
  }}
}}

async function startStream() {{
  if (controller) controller.abort();
  const activeController = new AbortController();
  controller = activeController;
  try {{
    const response = await fetch(API + "/governance/events", {{
      headers: {{ "Authorization": "Bearer " + token }},
      signal: activeController.signal
    }});
    if (!response.ok || !response.body) return;
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    for (;;) {{
      const chunk = await reader.read();
      if (chunk.done) break;
      buffer += decoder.decode(chunk.value, {{ stream: true }});
      let boundary;
      while ((boundary = buffer.indexOf("\\n\\n")) >= 0) {{
        const event = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        if (activeController.signal.aborted) return;
        if (event.split("\\n").includes("event: approvals")) await loadApprovals();
      }}
    }}
  }} catch (error) {{
    if (error.name !== "AbortError") setStatus("事件流断开：" + error.message);
  }}
}}

document.getElementById("load").addEventListener("click", function () {{
  token = document.getElementById("token").value.trim();
  if (!token) {{ setStatus("令牌不能为空"); return; }}
  loadApprovals();
  startStream();
}});
</script>
</body>
</html>
"""


def new_nonce() -> str:
    return secrets.token_urlsafe(24)


__all__ = ["new_nonce", "render_approval_page"]
