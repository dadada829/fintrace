// 真实 Chrome/CDP 内容签核与既有 L2 审批；证据只保存元数据。
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawn} = require('node:child_process');
const {randomUUID} = require('node:crypto');

const base = process.env.P6_BROWSER_BASE_URL;
const token = process.env.P6_BROWSER_TOKEN;
const run = process.env.P6_REPORT_RUN_ID;
const target = process.env.P6_REPORT_TARGET;
const expectedHash = process.env.P6_REPORT_BYTES_SHA256;
const expectedBytes = Number(process.env.P6_REPORT_BYTES);
const artifactRef = process.env.P6_REPORT_ARTIFACT_REF;
const out = process.argv[2];
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+$/);
assert.match(run, /^[0-9a-f-]{36}$/);
assert.match(expectedHash, /^[0-9a-f]{64}$/);
assert.match(artifactRef, /^[0-9a-f]{64}$/);
assert.ok(Number.isSafeInteger(expectedBytes) && expectedBytes > 0);
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
async function until(check, message) {
  const end = Date.now() + 30000;
  while (Date.now() < end) {if (await check()) return; await sleep(50);}
  throw new Error(message);
}
async function api(route, body) {
  const response = await fetch(base + '/api/v1' + route, {
    method: body ? 'POST' : 'GET',
    headers: {Authorization: `Bearer ${token}`, 'Content-Type': 'application/json'},
    ...(body ? {body: JSON.stringify(body)} : {}),
  });
  assert.ok(response.ok, `fixture API ${response.status}`);
  return (await response.json()).data;
}

async function main() {
  const source = await api(`/governance/reports/${run}`);
  assert.equal(source.version, 0);
  assert.equal(source.bytes_sha256, expectedHash);
  assert.equal(source.byte_size, expectedBytes);
  const profile = out + '-profile';
  fs.mkdirSync(profile, {recursive: true});
  const browser = spawn(process.env.P6_BROWSER_EXECUTABLE, [
    '--headless=new', '--no-sandbox', '--disable-gpu', '--no-first-run',
    '--no-default-browser-check', '--disable-background-networking',
    '--disable-component-update', '--disable-sync', '--remote-debugging-address=127.0.0.1',
    '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank',
  ], {stdio: 'ignore', windowsHide: true});
  let ws, closeBrowser;
  try {
    const marker = path.join(profile, 'DevToolsActivePort');
    await until(() => fs.existsSync(marker), 'Chrome 启动失败');
    const port = fs.readFileSync(marker, 'utf8').split('\n')[0];
    const browserInfo = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json();
    const page = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, {method: 'PUT'})).json();
    ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {ws.onopen = resolve; ws.onerror = reject;});
    let nextId = 0, dialogs = 0, streams = 0;
    const pending = new Map(), errors = [], answers = [], decisions = [], approvals = [];
    function send(method, params = {}) {
      const id = ++nextId;
      return new Promise((resolve, reject) => {
        const timer = setTimeout(() => {pending.delete(id); reject(new Error(`CDP 超时 ${method}`));}, 10000);
        pending.set(id, {resolve: value => {clearTimeout(timer); resolve(value);}, reject});
        ws.send(JSON.stringify({id, method, params}));
      });
    }
    closeBrowser = () => send('Browser.close');
    ws.onmessage = event => {
      const message = JSON.parse(event.data);
      if (message.id) {
        const callback = pending.get(message.id);
        if (!callback) return;
        pending.delete(message.id);
        if (message.error) callback.reject(new Error(message.error.message));
        else callback.resolve(message.result);
      } else if (message.method === 'Page.javascriptDialogOpening') {
        dialogs++;
        const answer = answers.shift();
        if (answer === undefined) {
          errors.push('unexpected dialog');
          send('Page.handleJavaScriptDialog', {accept: false}).catch(() => {});
        } else send('Page.handleJavaScriptDialog', {accept: true, promptText: answer}).catch(() => {errors.push('dialog failed');});
      } else if (message.method === 'Runtime.exceptionThrown') {
        errors.push(message.params.exceptionDetails.text);
      } else if (message.method === 'Network.requestWillBeSent') {
        const request = message.params.request;
        if (request.url === base + '/api/v1/governance/events') streams++;
        if (request.url.endsWith('/signoffs')) {
          const value = JSON.parse(request.postData);
          decisions.push({decision: value.decision, expected_version: value.expected_version,
            published_sha256: value.published_sha256, bytes_sha256: value.bytes_sha256});
        }
        if (request.url.endsWith('/decisions')) {
          const value = JSON.parse(request.postData);
          approvals.push({decision: value.decision, expected_version: value.expected_version,
            intent_sha256: value.intent_sha256});
        }
      }
    };
    async function evaluate(expression) {
      const result = await send('Runtime.evaluate', {expression, returnByValue: true, awaitPromise: true});
      assert.ok(!result.exceptionDetails, result.exceptionDetails?.text);
      return result.result.value;
    }
    async function click(expression) {
      const rect = await evaluate(`(()=>{const n=${expression};if(!n||n.disabled)return null;n.scrollIntoView({block:'center'});const r=n.getBoundingClientRect();const x=r.x+r.width/2,y=r.y+r.height/2;return{x,y,visible:x>=0&&y>=0&&x<innerWidth&&y<innerHeight};})()`);
      assert.ok(rect, '页面控件不存在或不可操作');
      assert.ok(rect.visible, '控件未滚动到浏览器视口');
      await send('Input.dispatchMouseEvent', {type: 'mousePressed', button: 'left', clickCount: 1, x:rect.x, y:rect.y});
      await send('Input.dispatchMouseEvent', {type: 'mouseReleased', button: 'left', clickCount: 1, x:rect.x, y:rect.y});
    }
    await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');
    await send('Page.navigate', {url: base + '/api/v1/governance/reports/ui'});
    await until(() => evaluate(`!!document.getElementById('approve')`), '内容签核页面未加载');
    async function loadReport(version) {
      await evaluate(`document.getElementById('token').value=${JSON.stringify(token)};document.getElementById('run').value=${JSON.stringify(run)}`);
      await click(`document.getElementById('load')`);
      await until(() => evaluate(`document.getElementById('identity').textContent.startsWith('版本 ${version}；')&&!document.getElementById('approve').disabled`), '完整报告未加载');
      const text = await evaluate(`document.getElementById('body').textContent`);
      assert.equal(text, JSON.stringify(source.payload, null, 2), '浏览器未展示完整冻结报告');
      assert.deepEqual(JSON.parse(text), source.payload);
      assert.equal(await evaluate(`document.getElementById('body').children.length`), 0);
    }
    async function decideContent(decision, version) {
      await evaluate(`document.getElementById('reason').value='受控 AAPL 报告浏览器工程验证，不代表人工财务认可'`);
      await click(`document.getElementById(${JSON.stringify(decision)})`);
      await until(async () => (await api(`/governance/reports/${run}`)).version === version, '内容决定未持久化');
      await until(() => evaluate(`document.getElementById('identity').textContent.startsWith('版本 ${version}；')&&!document.getElementById('approve').disabled`), '决定后页面未回读新版本');
    }
    await loadReport(0);
    await decideContent('approve', 1);
    await send('Page.reload');
    await until(() => evaluate(`!!document.getElementById('token')&&document.getElementById('token').value===''&&document.getElementById('body').textContent===''&&document.getElementById('approve').disabled`), '刷新后凭据或正文未清除');
    assert.deepEqual(await evaluate(`({local:localStorage.length,session:sessionStorage.length,cookie:document.cookie})`), {local: 0, session: 0, cookie: ''});
    await loadReport(1);
    await decideContent('withdraw', 2);
    await decideContent('approve', 3);
    assert.deepEqual(decisions.map(value => value.decision), ['approve', 'withdraw', 'approve']);
    assert.deepEqual(decisions.map(value => value.expected_version), [0, 1, 2]);
    assert.ok(decisions.every(value => value.published_sha256 === source.published_sha256 && value.bytes_sha256 === expectedHash));
    const signed = await api(`/governance/reports/${run}`);
    const created = await api('/governance/requests', {
      create_request_id: randomUUID(), tool: 'export_report',
      input: {source_run_id: run, artifact_id: source.artifact_id,
        report_sha256: source.published_sha256, bytes_sha256: expectedHash,
        serialization_version: 'report-json-canonical-v2', signoff_id: signed.decision_id,
        signoff_version: signed.version, target, format: 'json', recipients: []},
    });
    await send('Page.navigate', {url: base + '/api/v1/governance/ui'});
    await until(() => evaluate(`!!document.getElementById('list')`), '动作审批页面未加载');
    await evaluate(`document.getElementById('token').value=${JSON.stringify(token)}`);
    await click(`document.getElementById('load')`);
    const card = `Array.from(document.querySelectorAll('.card')).find(n=>n.textContent.includes(${JSON.stringify(target)}))`;
    await until(() => evaluate(`!!(${card})`), '真实导出审批卡片不可见');
    await until(() => streams === 1, '动作审批 SSE 未连接');
    const preview = await evaluate(`(${card}).textContent`);
    assert.ok(!preview.includes('body_base64'));
    assert.ok(!preview.includes(JSON.stringify(source.payload)));
    answers.push('受控本地报告导出浏览器工程验收');
    await click(`Array.from((${card}).querySelectorAll('button')).find(n=>n.textContent==='批准')`);
    let call;
    await until(async () => {
      const calls = (await api(`/runs/${created.run_id}/tool-calls`)).items;
      call = calls.find(value => value.call_id === created.call_id);
      return call?.status === 'succeeded';
    }, 'inline worker 未完成真实本地导出');
    await until(() => evaluate(`!(${card})`), '已决定审批卡片未移除');
    const downloadUrl = base + `/api/v1/governance/reports/${run}/exports/${artifactRef}`;
    const download = await evaluate(`(async()=>{const r=await fetch(${JSON.stringify(downloadUrl)},{credentials:'omit',cache:'no-store',headers:{Authorization:'Bearer '+${JSON.stringify(token)}}});const b=await r.arrayBuffer();const h=await crypto.subtle.digest('SHA-256',b);return{status:r.status,bytes:b.byteLength,sha256:Array.from(new Uint8Array(h),x=>x.toString(16).padStart(2,'0')).join(''),cache:r.headers.get('Cache-Control'),nosniff:r.headers.get('X-Content-Type-Options'),disposition:r.headers.get('Content-Disposition')};})()`);
    assert.equal(download.status, 200); assert.equal(download.bytes, expectedBytes);
    assert.equal(download.sha256, expectedHash); assert.equal(download.cache, 'no-store');
    assert.equal(download.nosniff, 'nosniff'); assert.ok(download.disposition.startsWith('attachment;'));
    assert.equal(await evaluate(`fetch(${JSON.stringify(downloadUrl)},{credentials:'omit'}).then(r=>r.status)`), 401);
    assert.deepEqual(errors, []); assert.equal(dialogs, 1); assert.equal(answers.length, 0);
    assert.equal(approvals.length, 1); assert.equal(approvals[0].decision, 'approve');
    fs.writeFileSync(out, JSON.stringify({schema: 'p6-report-browser-proof-v1',
      candidate_sha256: process.env.P6_CANDIDATE_SHA256 || null,
      candidate_nonce: process.env.P6_CANDIDATE_NONCE || null,
      browser: browserInfo.Browser, protocol: browserInfo['Protocol-Version'],
      source_run_id: run, source_artifact_id: source.artifact_id, source_bytes: expectedBytes,
      source_bytes_sha256: expectedHash, published_sha256: source.published_sha256,
      full_report_rendered: true, refresh_token_cleared: true, browser_storage_empty: true,
      signoff_bindings: decisions, signoff_version: signed.version, signoff_id: signed.decision_id,
      created, approval_bindings: approvals, approval_preview_excludes_body: true,
      final_call_status: call.status, artifact_ref: artifactRef, download,
      unauthenticated_download_status: 401, streams, dialogs, errors,
    }, null, 2) + '\n');
  } finally {
    if (closeBrowser) await closeBrowser().catch(() => {});
    if (ws) ws.close();
    if (browser.exitCode === null) browser.kill();
  }
}
main().catch(error => {console.error(error.message); process.exitCode = 1;});
