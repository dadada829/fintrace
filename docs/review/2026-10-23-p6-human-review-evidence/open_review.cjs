// 打开真实可见 Chrome，仅输入凭据并读取；不点击任何签核按钮。
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawn} = require('node:child_process');
const work = __dirname;
const privateData = JSON.parse(fs.readFileSync(path.join(work, 'private.json'), 'utf8'));
const state = JSON.parse(fs.readFileSync(path.join(work, 'server-state.json'), 'utf8'));
const expected = JSON.parse(fs.readFileSync(path.join(work, 'published.json'), 'utf8'));
const profile = path.join(work, 'chrome-profile');
assert.ok(!fs.existsSync(profile), '只允许新的独立 Chrome profile');
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
async function until(check, label) {
  const deadline = Date.now() + 30000;
  while (Date.now() < deadline) {if (await check()) return; await sleep(100);}
  throw new Error(label);
}
async function main() {
  const browser = spawn('C:/Program Files/Google/Chrome/Application/chrome.exe', [
    '--no-first-run', '--no-default-browser-check', '--disable-background-networking',
    '--disable-component-update', '--disable-sync', '--remote-debugging-address=127.0.0.1',
    '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--new-window', 'about:blank',
  ], {stdio: 'ignore', detached: true});
  browser.unref();
  const marker = path.join(profile, 'DevToolsActivePort');
  await until(() => fs.existsSync(marker), 'Chrome 未启动');
  const port = Number(fs.readFileSync(marker, 'utf8').split('\n')[0]);
  const pages = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const page = pages.find(item => item.type === 'page' && item.url === 'about:blank');
  assert.ok(page);
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve,reject) => {ws.onopen=resolve;ws.onerror=reject;});
  let sequence = 0, signoffPosts = 0;
  const pending = new Map();
  function send(method, params = {}) {
    const id = ++sequence;
    return new Promise((resolve,reject) => {
      const timer = setTimeout(() => {pending.delete(id);reject(new Error('CDP 操作超时'));},10000);
      pending.set(id, {resolve:value=>{clearTimeout(timer);resolve(value);},reject});
      ws.send(JSON.stringify({id,method,params}));
    });
  }
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id) {
      const callback = pending.get(message.id);
      if (!callback) return;
      pending.delete(message.id);
      if (message.error) callback.reject(new Error('CDP 操作失败'));
      else callback.resolve(message.result);
    } else if (message.method === 'Network.requestWillBeSent') {
      if (message.params.request.method === 'POST' && message.params.request.url.endsWith('/signoffs')) signoffPosts++;
    }
  };
  async function evaluate(expression) {
    const value = await send('Runtime.evaluate', {expression,returnByValue:true,awaitPromise:true});
    assert.ok(!value.exceptionDetails, '浏览器读取失败');
    return value.result.value;
  }
  try {
    await send('Page.enable');await send('Network.enable');
    await send('Page.navigate',{url:state.url});
    await until(()=>evaluate("!!document.getElementById('load')"),'审阅页面未加载');
    await evaluate(`document.getElementById('token').value=${JSON.stringify(privateData.token)};document.getElementById('run').value=${JSON.stringify(privateData.metadata.source_run_id)};document.getElementById('load').click();void 0`);
    await until(()=>evaluate("document.getElementById('body').textContent.length>0"),'报告未加载');
    const view = await evaluate(`({payload:JSON.parse(document.getElementById('body').textContent),identity:document.getElementById('identity').textContent,status:document.getElementById('status').textContent,reason:document.getElementById('reason').value,storageKeys:localStorage.length+sessionStorage.length,url:location.href,enabled:!document.getElementById('approve').disabled})`);
    assert.deepEqual(view.payload,expected);
    assert.ok(view.identity.startsWith('版本 0；'));
    assert.ok(view.identity.includes(String(privateData.metadata.byte_size)));
    assert.ok(view.identity.includes(privateData.metadata.bytes_sha256));
    assert.equal(view.payload.report.status,'degraded');
    assert.equal(view.reason,'');assert.equal(view.storageKeys,0);assert.equal(view.url,state.url);
    assert.equal(signoffPosts,0);assert.equal(view.enabled,true);
    const proof = {schema:'p6-human-review-browser-preparation-v1',status:'passed',
      real_visible_browser:true,full_payload_equal:true,byte_size:privateData.metadata.byte_size,
      bytes_sha256:privateData.metadata.bytes_sha256,source_run_id:privateData.metadata.source_run_id,
      report_status:view.payload.report.status,rule_outcomes:privateData.metadata.rule_outcomes,
      signoff_version:0,signoff_posts:signoffPosts,human_decision:null,
      reason_empty:true,storage_keys:0,credential_in_url:false,production_enabled:false,
      browser_left_open_for_human:true};
    fs.writeFileSync(path.join(work,'browser-proof.json'),JSON.stringify(proof,null,2)+'\n',{flag:'wx'});
    fs.writeFileSync(path.join(work,'browser-state.json'),JSON.stringify({pid:browser.pid,port,pageId:page.id,url:state.url},null,2)+'\n',{flag:'wx'});
    console.log(JSON.stringify({status:'passed',browser_left_open_for_human:true,signoff_posts:0,byte_size:proof.byte_size}));
  } finally {ws.close();}
}
main().catch(()=>{console.error('审阅浏览器准备失败；保留私有现场，不自动签核。');process.exitCode=1;});
