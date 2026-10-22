import json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path.cwd();WORK=ROOT/'backend/var/p6-unified-finish-20261021';CANDIDATE=ROOT/'backend/var/p6-external-20261021/candidate'
sys.path.insert(0,str(ROOT))
from scripts.p6_unified_acceptance import load_candidate,child_environment,run_group,status,read_junit,write_json,digest
candidate,fp=load_candidate(CANDIDATE)
env=child_environment();env['TEMP']=env['TMP']=str(WORK/'process-temp');Path(env['TEMP']).mkdir(exist_ok=True)
os.environ.update({'TEMP':env['TEMP'],'TMP':env['TMP']})
# 独立进程先串行测量，测量期间不运行其他验收组。
attempt=WORK/'latency';attempt.mkdir(exist_ok=False)
env['P6_DECISION_EVIDENCE_DIR']=str(attempt/'evidence')
node='tests/test_p6_decision_races_integration.py::test_fifty_uncontended_create_approve_read_baseline'
start=time.time()
with (attempt/'pytest.log').open('wb') as log:
 p=subprocess.run([sys.executable,'-m','pytest','-o','addopts=','-q',node,f'--junitxml={attempt / "junit.xml"}'],cwd=ROOT/'backend',env=env,stdout=log,stderr=subprocess.STDOUT)
load_candidate(CANDIDATE)
expected=[r for plan in candidate['groups'].values() for r in plan['expected'] if r['nodeid']==node]
r=read_junit(attempt/'junit.xml',expected);r.update({'returncode':p.returncode,'candidate_sha256':fp,'candidate_nonce':candidate['external_nonce'],'start_unix':start,'end_unix':time.time(),'junit_sha256':digest(attempt/'junit.xml'),'log_sha256':digest(attempt/'pytest.log')});r['passed']=r['passed'] and p.returncode==0
write_json(attempt/'receipt.json',r);print(json.dumps({'latency_test':r}),flush=True)
if not r['passed']:sys.exit(1)
summary=subprocess.run([sys.executable,'-m','scripts.p6_governance_latency_summary','--input',str(attempt/'evidence/baseline.json'),'--output',str(attempt)],cwd=ROOT,env=env,capture_output=True)
(attempt/'summary.log').write_bytes(summary.stdout+summary.stderr)
if summary.returncode:sys.exit(summary.returncode)
for name in ('governance','matrix','crash','late_owner','records','audit_database','audit_permissions','compatibility'):
 print(json.dumps({'running':name}),flush=True)
 r=run_group(CANDIDATE,name);write_json(WORK/f'{name}.json',r);print(json.dumps(r),flush=True)
 if not r['passed']:sys.exit(2)
result=status(CANDIDATE);write_json(WORK/'candidate-status.json',result);print(json.dumps(result),flush=True)
