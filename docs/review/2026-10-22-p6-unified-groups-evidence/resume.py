import concurrent.futures,json,os,sys,time
from pathlib import Path
ROOT=Path.cwd();sys.path.insert(0,str(ROOT))
from scripts.p6_unified_acceptance import load_candidate,run_group,status,write_json
WORK=ROOT/'backend/var/p6-unified-finish-20261021';CANDIDATE=ROOT/'backend/var/p6-external-20261021/candidate'
load_candidate(CANDIDATE)
os.environ['TEMP']=os.environ['TMP']=str(WORK/'process-temp')
# 延迟测量已单独完成；此处仅并行随机 schema/独立进程隔离的功能组。
groups=('records','crash','matrix','governance','late_owner','audit_database','audit_permissions','compatibility')
write_json(WORK/'resume-plan.json',{'functional_workers':3,'latency_during_functional_groups':False,'groups':list(groups),'previous_governance_attempt':'interrupted_without_receipt','started_unix':time.time()})
def run(name):
 s=status(CANDIDATE)
 if s['groups'][name]['passed']:
  print(json.dumps({'reused_completed':name}),flush=True);return name,s['groups'][name]
 print(json.dumps({'running':name}),flush=True)
 r=run_group(CANDIDATE,name);write_json(WORK/f'{name}.json',r);print(json.dumps(r),flush=True);return name,r
failures=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
 futures=[executor.submit(run,name) for name in groups]
 for future in concurrent.futures.as_completed(futures):
  try:
   name,r=future.result()
   if not r['passed']:failures.append(name)
  except Exception as exc:
   failures.append(str(exc));print(json.dumps({'exception':str(exc)}),flush=True)
s=status(CANDIDATE);write_json(WORK/'candidate-status.json',s)
write_json(WORK/'resume-result.json',{'failures':failures,'ended_unix':time.time()});print(json.dumps(s),flush=True)
sys.exit(bool(failures))
