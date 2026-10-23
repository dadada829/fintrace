"""同一候选串行执行正式延迟和所有功能组，保留每个子进程原始日志。"""
import json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
WORK=Path(__file__).resolve().parent
CANDIDATE=WORK/'candidate'
sys.path.insert(0,str(ROOT))
from scripts.p6_unified_acceptance import write_json
ENV={**os.environ,'PYTHONUTF8':'1'}
ENV.pop('PYTEST_ADDOPTS',None)

def phase(name,**detail):
    write_json(WORK/'qualification-progress.json',{'phase':name,'updated_ns':time.time_ns(),**detail})
    print(name,flush=True)

def run(name,*args):
    phase(name)
    with (WORK/('qualification-'+name+'.log')).open('xb') as log:
        result=subprocess.run([sys.executable,'-m','scripts.p6_unified_acceptance',*args,'--candidate',str(CANDIDATE)],cwd=ROOT,env=ENV,stdout=log,stderr=subprocess.STDOUT)
    if result.returncode:
        phase('failed',failed_phase=name,returncode=result.returncode)
        raise SystemExit(result.returncode)

run('freeze','freeze')
candidate=json.loads((CANDIDATE/'candidate.json').read_text(encoding='utf-8'))
fingerprint=(CANDIDATE/'candidate.sha256').read_text().strip()
run('latency','latency')
write_json(WORK/'windows-candidate-ready.json',{'candidate':str(CANDIDATE),'candidate_sha256':fingerprint,'candidate_nonce':candidate['external_nonce']})
for name in ['report_export',*[n for n in candidate['groups'] if n!='report_export']]:
    run(name,'run','--group',name)
phase('functional_groups_complete')
with (WORK/'qualification-final-status.log').open('xb') as log:
    result=subprocess.run([sys.executable,'-m','scripts.p6_unified_acceptance','status','--candidate',str(CANDIDATE)],cwd=ROOT,env=ENV,stdout=log,stderr=subprocess.STDOUT)
print('STATUS_RETURN='+str(result.returncode),flush=True)
