// 真实可见浏览器仅加载待办；批准、拒绝及理由均由本人操作。
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const work=__dirname;
const privateData=JSON.parse(fs.readFileSync(path.join(work,'private.json'),'utf8'));
const submitted=JSON.parse(fs.readFileSync(path.join(work,'submitted-request.json'),'utf8'));
const profile=path.join(work,'approval-chrome-profile');
assert.ok(!fs.existsSync(profile));
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function until(check,label){const deadline=Date.now()+30000;while(Date.now()<deadline){if(await check())return;await sleep(100);}throw new Error(label);}
async function main(){
  const browser=spawn('C:/Program Files/Google/Chrome/Application/chrome.exe',[
    '--no-first-run','--no-default-browser-check','--disable-background-networking',
    '--disable-component-update','--disable-sync','--remote-debugging-address=127.0.0.1',
    '--remote-debugging-port=0',`--user-data-dir=${profile}`,'--new-window','about:blank',
  ],{stdio:'ignore',detached:true});browser.unref();
  const marker=path.join(profile,'DevToolsActivePort');await until(()=>fs.existsSync(marker),'Chrome 未启动');
  const port=Number(fs.readFileSync(marker,'utf8').split('\n')[0]);
  const pages=await(await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const page=pages.find(item=>item.type==='page'&&item.url==='about:blank');assert.ok(page);
  const ws=new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
  let sequence=0,decisionPosts=0;const pending=new Map();
  function send(method,params={}){const id=++sequence;return new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>{pending.delete(id);reject(new Error('CDP 操作超时'));},10000);
    pending.set(id,{resolve:value=>{clearTimeout(timer);resolve(value);},reject});ws.send(JSON.stringify({id,method,params}));
  });}
  ws.onmessage=event=>{const message=JSON.parse(event.data);if(message.id){const callback=pending.get(message.id);if(!callback)return;pending.delete(message.id);if(message.error)callback.reject(new Error('CDP 失败'));else callback.resolve(message.result);}
    else if(message.method==='Network.requestWillBeSent'&&message.params.request.method==='POST'&&message.params.request.url.endsWith('/decisions'))decisionPosts++;
  };
  async function evaluate(expression){const value=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});assert.ok(!value.exceptionDetails);return value.result.value;}
  try{
    await send('Page.enable');await send('Network.enable');
    const url=submitted.base_url+'/api/v1/governance/ui';
    await send('Page.navigate',{url});await until(()=>evaluate("!!document.getElementById('load')"),'待办页未加载');
    await evaluate(`document.getElementById('token').value=${JSON.stringify(privateData.action_token)};document.getElementById('load').click();void 0`);
    await until(()=>evaluate("document.querySelectorAll('.card').length===1"),'未读取唯一待办');
    const view=await evaluate("({text:document.getElementById('list').textContent,cards:document.querySelectorAll('.card').length,storage:localStorage.length+sessionStorage.length,url:location.href})");
    assert.ok(view.text.includes(submitted.request.input.target));
    assert.ok(view.text.includes(submitted.approval.intent_sha256));
    assert.ok(view.text.includes('L2'));assert.equal(view.storage,0);assert.equal(view.url,url);
    for(const forbidden of ['body_base64','"markdown"','"grounding"'])assert.ok(!view.text.includes(forbidden));
    assert.equal(decisionPosts,0);
    const proof={schema:'p6-real-report-human-action-page-v1',status:'passed',real_visible_browser:true,
      approval_id:submitted.result.approval_id,target:submitted.request.input.target,
      intent_sha256:submitted.approval.intent_sha256,expires_at:submitted.approval.expires_at,
      decision_posts_before_human:0,preview_excludes_body:true,storage_keys:0,credential_in_url:false,
      browser_left_open_for_human:true,production_enabled:false};
    fs.writeFileSync(path.join(work,'approval-browser-proof.json'),JSON.stringify(proof,null,2)+'\n',{flag:'wx'});
    fs.writeFileSync(path.join(work,'approval-browser-state.json'),JSON.stringify({pid:browser.pid,port,pageId:page.id,url},null,2)+'\n',{flag:'wx'});
    console.log(JSON.stringify({status:'passed',approval_id:proof.approval_id,decision_posts:0,url}));
  }finally{ws.close();}
}
main().catch(()=>{console.error('动作待办页面准备失败，未自动批准；保留私有现场。');process.exitCode=1;});
