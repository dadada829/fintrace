const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const page = fs.readFileSync(0,'utf8');
const script = page.match(/<script nonce="[^"]*">([\s\S]*?)<\/script>/)[1];
const elements=new Map(), pending=[];
const element=()=>({value:'',textContent:'',children:[],
  appendChild(n){this.children.push(n);},replaceChildren(){this.children=[];},
  addEventListener(k,v){this[k]=v;}});
const document={createElement:element,getElementById(id){if(!elements.has(id))elements.set(id,element());return elements.get(id);}};
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const item={approval_id:'fixture',tool:'export_report',risk:'L2',intent_sha256:'a'.repeat(64)};
const context=vm.createContext({document,AbortController,TextDecoder,crypto:{randomUUID:()=> 'fixture'},
  fetch:async(url,opts)=>{
    if(url.includes('/approvals?'))return new Promise((resolve,reject)=>pending.push({resolve,reject}));
    let first=true;
    return {ok:true,body:{getReader:()=>({read:async()=>{
      if(first){first=false;return {done:false,value:Buffer.from('event: approvals\ndata: {}\n\n')};}
      return new Promise(resolve=>opts.signal.addEventListener('abort',()=>resolve({done:true}),{once:true}));
    }})}};
  }});
async function main(){
  vm.runInContext(script,context);
  document.getElementById('token').value='fixture';document.getElementById('load').click();
  for(let n=0;n<20&&pending.length!==2;n++)await tick();
  assert.equal(pending.length,2);
  pending[1].resolve({ok:true,json:async()=>({code:'OK',data:[item]})});
  await tick();await tick();
  if(process.argv[2]==='error')pending[0].reject(new Error('stale fixture error'));
  else pending[0].resolve({ok:true,json:async()=>({code:'OK',data:[item]})});
  await tick();await tick();
  assert.equal(document.getElementById('list').children.length,1,'旧响应不能重复追加卡片');
  assert.equal(document.getElementById('status').textContent,'共 1 项待办','旧错误不能覆盖新请求状态');
  vm.runInContext('controller.abort()',context);
  console.log(JSON.stringify({cards:1,latest_response_only:true}));
}
main().catch(e=>{console.error(e.message);process.exitCode=1;});
