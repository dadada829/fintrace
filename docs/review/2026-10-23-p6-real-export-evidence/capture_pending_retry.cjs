// 重新加载原浏览器待办并核对；不点击决定、不填写理由。
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const work=__dirname;
async function main(){
  const state=JSON.parse(fs.readFileSync(path.join(work,'approval-browser-state-attempt001.json'),'utf8'));
  const submitted=JSON.parse(fs.readFileSync(path.join(work,'submitted-request.json'),'utf8'));
  const pages=await(await fetch(`http://127.0.0.1:${state.port}/json/list`)).json();
  const page=pages.find(item=>item.id===state.pageId);assert.ok(page);
  const ws=new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
  try{
    const value=await new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>reject(new Error('CDP 超时')),10000);
      ws.onmessage=event=>{const message=JSON.parse(event.data);if(message.id===1){clearTimeout(timer);resolve(message.result);}};
      ws.send(JSON.stringify({id:1,method:'Runtime.evaluate',params:{expression:"(async()=>{document.getElementById('load').click();const end=Date.now()+5000;while(Date.now()<end&&document.querySelectorAll('.card').length!==1)await new Promise(r=>setTimeout(r,100));return {text:document.getElementById('list').textContent,cards:document.querySelectorAll('.card').length,storage:localStorage.length+sessionStorage.length,url:location.href};})()",returnByValue:true,awaitPromise:true}}));
    });
    assert.ok(!value.exceptionDetails);const view=value.result.value;
    assert.equal(view.cards,1);assert.ok(view.text.includes(submitted.approval.expires_at));
    assert.ok(view.text.includes(submitted.approval.intent_sha256));assert.ok(view.text.includes(submitted.request.input.target));
    assert.equal(view.storage,0);assert.equal(view.url,state.url);
    const proof={schema:'p6-real-report-human-action-retry-page-v1',status:'passed',
      approval_id:submitted.result.approval_id,previous_approval_id:'ccbabf53-98f6-43bc-9b62-9baa22e916f2',
      expires_at:submitted.approval.expires_at,intent_sha256:submitted.approval.intent_sha256,
      target:submitted.request.input.target,same_browser_loaded_again:true,decision_buttons_not_clicked:true,
      production_enabled:false};
    fs.writeFileSync(path.join(work,'approval-browser-proof.json'),JSON.stringify(proof,null,2)+'\n',{flag:'wx'});
    fs.writeFileSync(path.join(work,'approval-browser-state.json'),JSON.stringify(state,null,2)+'\n',{flag:'wx'});
    console.log(JSON.stringify({status:'passed',approval_id:proof.approval_id,same_browser_loaded_again:true}));
  }finally{ws.close();}
}
main().catch(error=>{console.error('新待办只读核对未通过；不自动批准。',error.name,error.message);process.exitCode=1;});
