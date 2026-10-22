"""最小内容签核页面：原文只进入 textContent，凭据只在内存和认证 header。"""

from html import escape

from fastapi import Request
from starlette.responses import HTMLResponse

from app.gating.page import new_nonce

_HTML = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><title>报告内容签核</title>
<style nonce="__NONCE__">
body{font-family:system-ui;max-width:960px;margin:2rem auto;padding:0 1rem}
label{display:block;margin:1rem 0}input,textarea{width:100%;box-sizing:border-box}
pre{white-space:pre-wrap;overflow-wrap:anywhere;border:1px solid #aaa;padding:1rem}
button{margin-right:1rem;padding:.5rem}#status{white-space:pre-wrap}
</style>
<h1>报告内容签核</h1><p>完整核对报告结论、引用及未评估限制后再作决定。内容签核不授权导出。</p>
<label>操作者令牌<input id="token" type="password" autocomplete="off"></label>
<label>来源业务 run ID<input id="run" autocomplete="off"></label>
<button id="load">读取冻结报告</button><p id="identity"></p><pre id="body"></pre>
<label>决定理由<textarea id="reason" maxlength="2000"></textarea></label>
<button id="approve" disabled>确认内容</button><button id="reject" disabled>拒绝签核</button>
<button id="withdraw" disabled>撤回自己的签核</button><p id="status" role="status"></p>
<script nonce="__NONCE__">
'use strict';
const el = id => document.getElementById(id);
let loaded = null, epoch = 0;
function clear() {
  epoch++; loaded = null; el('body').textContent = ''; el('identity').textContent = '';
  for (const id of ['approve','reject','withdraw']) el(id).disabled = true;
}
for (const id of ['token','run']) el(id).addEventListener('input', clear);
async function api(path, body, token) {
  const response = await fetch(path, {
    method: body ? 'POST' : 'GET', cache: 'no-store', credentials: 'omit',
    headers: {'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'},
    ...(body ? {body: JSON.stringify(body)} : {})
  });
  const value = await response.json();
  if (!response.ok) throw new Error('请求被拒绝，请核对权限、版本并重新读取。');
  return value.data;
}
async function load() {
  clear(); const stamp = epoch, token = el('token').value, run = el('run').value.trim();
  if (!/^[0-9a-f-]{36}$/i.test(run)) {el('status').textContent = '请输入有效 run ID'; return;}
  try {
    const value = await api('/api/v1/governance/reports/' + encodeURIComponent(run), null, token);
    if (stamp !== epoch) return;
    loaded = {value, run, token};
    el('body').textContent = JSON.stringify(value.payload, null, 2);
    el('identity').textContent = '版本 ' + value.version + '；字节 ' + value.byte_size +
      '；发布哈希 ' + value.published_sha256 + '；字节哈希 ' + value.bytes_sha256;
    for (const id of ['approve','reject','withdraw']) el(id).disabled = false;
    el('status').textContent = '已读取完整冻结版本，请审阅后决定。';
  } catch (error) {if (stamp === epoch) el('status').textContent = error.message;}
}
el('load').addEventListener('click', load);
for (const decision of ['approve','reject','withdraw']) el(decision).addEventListener('click',
async () => {
  if (!loaded || !el('reason').value.trim()) {
    el('status').textContent = '请先读取报告并填写理由'; return;
  }
  const snapshot = loaded, stamp = ++epoch; loaded = null;
  for (const id of ['approve','reject','withdraw']) el(id).disabled = true;
  try {
    await api('/api/v1/governance/reports/' + encodeURIComponent(snapshot.run) + '/signoffs', {
      request_id: crypto.randomUUID(), expected_version: snapshot.value.version,
      published_sha256: snapshot.value.published_sha256, bytes_sha256: snapshot.value.bytes_sha256,
      decision, reason: el('reason').value.trim()
    }, snapshot.token);
    if (stamp === epoch) {
      await load(); el('status').textContent = '决定已保存，请核对更新后的版本。';
    }
  } catch (error) {if (stamp === epoch) el('status').textContent = error.message;}
});
</script></html>"""


async def report_page(request: Request) -> HTMLResponse:
    from app.gating.report_api import enabled

    enabled(request)
    nonce = new_nonce()
    return HTMLResponse(
        _HTML.replace("__NONCE__", escape(nonce, quote=True)),
        headers={
            "Content-Security-Policy": "default-src 'none'; "
            f"script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; "
            "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Cache-Control": "no-store",
        },
    )
