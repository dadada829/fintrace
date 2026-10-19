// 在最小 DOM 中运行真实审批页脚本，核验一次刷新不会反复重建 SSE。
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const page = fs.readFileSync(0, 'utf8');
const script = page.match(/<script nonce="[^"]*">([\s\S]*?)<\/script>/)[1];
const elements = new Map();
const element = () => ({
  value: '', textContent: '', appendChild() {}, replaceChildren() {},
  addEventListener(name, callback) { this[name] = callback; },
});
const document = {
  createElement: element,
  getElementById(id) {
    if (!elements.has(id)) elements.set(id, element());
    return elements.get(id);
  },
};
let approvalReads = 0;
let streams = 0;
const context = vm.createContext({
  document, TextDecoder, AbortController,
  crypto: { randomUUID: () => 'fixture-request-id' },
  fetch: async (url, options) => {
    if (url.includes('/approvals?')) {
      approvalReads += 1;
      return { ok: true, json: async () => ({ code: 'OK', data: [] }) };
    }
    streams += 1;
    if (streams > 4) throw new Error('unexpected SSE restart loop');
    let delivered = false;
    return { ok: true, body: { getReader: () => ({ read: async () => {
      if (!delivered) {
        delivered = true;
        return { value: Buffer.from('event: approvals\ndata: {}\n\n'), done: false };
      }
      if (options.signal.aborted) return { done: true };
      return new Promise(resolve => options.signal.addEventListener(
        'abort', () => resolve({ done: true }), { once: true },
      ));
    } }) } };
  },
});
vm.runInContext(script, context);
document.getElementById('token').value = 'fixture-token';
document.getElementById('load').click();
setTimeout(() => {
  assert.equal(streams, 1, '审批列表刷新不能重建事件流');
  assert.equal(approvalReads, 2, '初次加载和审批事件各刷新一次');
  console.log(JSON.stringify({ streams, approvalReads }));
  vm.runInContext('controller.abort()', context);
}, 50);
