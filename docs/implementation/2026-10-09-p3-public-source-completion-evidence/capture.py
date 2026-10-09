from pathlib import Path
import json,sys,time
import httpx
r=Path('.').resolve();sys.path.insert(0,str(r))
from scripts.p1_fetch_samples import UA
b=r/'backend/var/samples/p3-public-source-completion-v1';b.mkdir(parents=True,exist_ok=True)
sources={
'nvda-2024':'https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm',
'orcl-2024':'https://www.sec.gov/Archives/edgar/data/1341439/000095017024075605/orcl-20240531.htm',
'ashare-601398-2023':'https://static.cninfo.com.cn/finalpage/2024-03-28/1219429144.PDF',
'ashare-601012-2023':'https://static.longi.com/601012_2024_04_30_2023_13dd4a776c.pdf',
}
if (b/'download.json').exists():
 old=json.loads((b/'download.json').read_bytes())
 by_id={v['id']:v for v in old}
 for k,url in sources.items():
  p=b/(k+('.htm' if k.startswith(('nvda','orcl')) else '.pdf'))
  if not p.exists() or by_id[k].get('status')!=200 or by_id[k].get('requested_url')!=url or by_id[k].get('resolved_url')!=url or p.stat().st_size!=by_id[k]['bytes']:
   raise ValueError('Existing transport/cache record is incomplete; preserve it for diagnosis')
 print(json.dumps({'downloaded':4,'required':4,'existing_transport_record_preserved':True}))
 raise SystemExit(0)
results=[]
with httpx.Client(timeout=45,follow_redirects=True,headers={'User-Agent':UA}) as client:
 for k,url in sources.items():
  suffix='.htm' if k.startswith(('nvda','orcl')) else '.pdf';p=b/(k+suffix)
  if p.exists(): results.append({'id':k,'cached':True,'bytes':p.stat().st_size});continue
  try:
   response=client.get(url)
   record={'id':k,'requested_url':url,'resolved_url':str(response.url),'status':response.status_code,'bytes':len(response.content)}
   if response.status_code==200:
    p.write_bytes(response.content)
   results.append(record)
  except Exception as exc: results.append({'id':k,'error_type':type(exc).__name__})
  print(json.dumps(results[-1]),flush=True);time.sleep(.3)
(b/'download.json').write_text(json.dumps(results,indent=2)+'\n',encoding='utf-8',newline='\n')
print(json.dumps({'downloaded':sum((b/(k+('.htm' if k.startswith(('nvda','orcl')) else '.pdf'))).exists() for k in sources),'required':4}))
