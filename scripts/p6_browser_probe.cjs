// 真实 Chrome/CDP；无模拟 DOM，不安装或改动项目依赖。
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawn} = require('node:child_process');
const {randomUUID} = require('node:crypto');

const base = process.env.P6_BROWSER_BASE_URL;
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+$/);
const token = process.env.P6_BROWSER_TOKEN;
const out = process.argv[2];
const mode = process.argv[3];
assert.ok(['approve-L2', 'deny-L2', 'approve-L3'].includes(mode));
const suffix = randomUUID();
const target = mode.endsWith('L3') ? `doc-${suffix}` : `report-${suffix}`;
const input = mode.endsWith('L3') ? {document_id:target, confirm_name:target} : {
  report_id:target, report_sha256:'a'.repeat(64), target:`exports/${target}.pdf`, format:'pdf',
};
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
async function until(check, message) {
  const end = Date.now()+20000;
  while (Date.now()<end) { if (await check()) return; await sleep(50); }
  throw new Error(message);
}
async function api(route, body) {
  const response = await fetch(base+'/api/v1'+route, {
    method:body ? 'POST':'GET', headers:{Authorization:`Bearer ${token}`, 'Content-Type':'application/json'},
    ...(body ? {body:JSON.stringify(body)} : {}),
  });
  assert.ok(response.ok, `fixture API ${response.status}`);
  return (await response.json()).data;
}

async function main() {
  const created = await api('/governance/requests', {
    create_request_id:randomUUID(), tool:mode.endsWith('L3')?'delete_document':'export_report', input,
  });
  const profile = out+'-profile';
  fs.mkdirSync(profile, {recursive:true});
  const browser = spawn(process.env.P6_BROWSER_EXECUTABLE, [
    '--headless=new','--no-sandbox','--disable-gpu','--no-first-run','--no-default-browser-check',
    '--disable-background-networking','--disable-component-update','--disable-sync',
    '--remote-debugging-address=127.0.0.1','--remote-debugging-port=0',`--user-data-dir=${profile}`,'about:blank',
  ], {stdio:'ignore', windowsHide:true});
  let ws, closeBrowser;
  try {
    const marker = path.join(profile,'DevToolsActivePort');
    await until(()=>fs.existsSync(marker), 'Chrome 启动失败');
    const port = fs.readFileSync(marker,'utf8').split('\n')[0];
    const version = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json();
    const page = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`,{method:'PUT'})).json();
    ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
    let id=0, streams=0, dialogs=0;
    const pending = new Map(), errors=[], requests=[];
    function send(method,params={}) {
      const number=++id;
      return new Promise((resolve,reject)=> {
        const timer=setTimeout(()=>{pending.delete(number);reject(new Error(`CDP 超时 ${method}`));},10000);
        pending.set(number,{resolve:r=>{clearTimeout(timer);resolve(r);},reject});
        ws.send(JSON.stringify({id:number,method,params}));
      });
    }
    closeBrowser=()=>send('Browser.close');
    const answers=[];
    ws.onmessage = event => {
      const m=JSON.parse(event.data);
      if (m.id) {
        const callback=pending.get(m.id); if (!callback) return; pending.delete(m.id);
        if (m.error) callback.reject(new Error(m.error.message)); else callback.resolve(m.result);
      } else if (m.method==='Page.javascriptDialogOpening') {
        dialogs++;
        const answer=answers.shift();
        if (answer===undefined) {errors.push('unexpected dialog');send('Page.handleJavaScriptDialog',{accept:false}).catch(()=>{});}
        else send('Page.handleJavaScriptDialog',{accept:true,promptText:answer}).catch(e=>errors.push(e.message));
      } else if (m.method==='Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.text);
      else if (m.method==='Network.requestWillBeSent') {
        const r=m.params.request;
        if (r.url===base+'/api/v1/governance/events') streams++;
        if (r.url.endsWith('/decisions')) requests.push(JSON.parse(r.postData));
      }
    };
    const evaluate = async expression => {
      const r=await send('Runtime.evaluate',{expression,returnByValue:true});
      assert.ok(!r.exceptionDetails, r.exceptionDetails?.text); return r.result.value;
    };
    async function click(expression) {
      const rect=await evaluate(`(()=>{const n=${expression};if(!n)return null;const r=n.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()`);
      assert.ok(rect,'审批控件不存在');
      await send('Input.dispatchMouseEvent',{type:'mousePressed',button:'left',clickCount:1,...rect});
      await send('Input.dispatchMouseEvent',{type:'mouseReleased',button:'left',clickCount:1,...rect});
    }
    const card=`Array.from(document.querySelectorAll('.card')).find(n=>n.textContent.includes(${JSON.stringify(target)}))`;
    await send('Page.enable');await send('Runtime.enable');await send('Network.enable');
    await send('Page.navigate',{url:base+'/api/v1/governance/ui'});
    await until(()=>evaluate(`!!document.getElementById('load')`),'审批页面未加载');
    async function load() {
      await evaluate(`document.getElementById('token').value=${JSON.stringify(token)}`);
      await click(`document.getElementById('load')`);
      await until(()=>evaluate(`!!(${card})`),'待审批卡片不可见');
    }
    await load();
    await until(()=>streams===1,'SSE 未连接');
    await send('Page.reload');
    await until(()=>evaluate(`!!document.getElementById('token') && document.getElementById('token').value==='' && !document.querySelector('.card')`),'刷新后令牌未清除');
    await load();
    await until(()=>streams===2,'刷新后 SSE 未重建');
    await sleep(300);
    assert.equal(await evaluate(`document.querySelectorAll('.card').length`),1,'审批卡片重复');
    const screenshot=await send('Page.captureScreenshot',{format:'png'});
    fs.writeFileSync(out+'.png',Buffer.from(screenshot.data,'base64'));
    const button=`Array.from((${card}).querySelectorAll('button')).find(n=>n.textContent===${JSON.stringify(mode.startsWith('deny')?'拒绝':'批准')})`;
    if (mode.endsWith('L3')) {
      answers.push('wrong-target','fixture wrong confirmation');
      await click(button);
      await until(()=>evaluate(`document.getElementById('status').textContent.startsWith('提交失败')`),'错误 L3 确认未被拒绝');
      const pendingApproval=(await api('/approvals?statuses=pending,approved,denied&limit=100')).find(a=>a.approval_id===created.approval_id);
      assert.equal(pendingApproval.status,'pending');
    }
    if (mode.endsWith('L3')) answers.push(target);
    answers.push('fixture browser decision');
    await click(button);
    const wanted=mode.startsWith('deny')?'denied':'approved';
    await until(async()=> ((await api('/approvals?statuses=pending,approved,denied&limit=100')).find(a=>a.approval_id===created.approval_id)).status===wanted,'审批决定未持久化');
    await until(()=>evaluate(`!(${card})`),'已决定卡片未移除');
    await sleep(400);
    assert.equal(streams,2,'同页刷新不得重复重建 SSE');
    assert.deepEqual(errors,[]);
    assert.equal(answers.length,0);
    fs.writeFileSync(out,JSON.stringify({
      schema:'p6-browser-proof-v1',mode,browser:version.Browser,protocol:version['Protocol-Version'],
      candidate_sha256:process.env.P6_CANDIDATE_SHA256||null,nonce:process.env.P6_CANDIDATE_NONCE||null,
      created,approval_status:wanted,refresh_token_cleared:true,streams,dialogs,
      wrong_l3_rejected:mode.endsWith('L3'),decision_bindings:requests,errors,
    },null,2)+'\n');
  } finally {if(closeBrowser)await closeBrowser().catch(()=>{});if(ws)ws.close();if(browser.exitCode===null)browser.kill();}
}
main().catch(error=>{console.error(error.message);process.exitCode=1;});
