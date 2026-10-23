"""本机锚定用户负责自有目录准备、签名、登记和清理，不处理账户密码。"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
WORK=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from scripts.p6_unified_acceptance import load_candidate,write_json
TARGET=Path((WORK/'windows-root.txt').read_text(encoding='utf-8').strip())
if not re.fullmatch(r'D:\\fintrace-p6-isolation-[0-9a-f]{32}',str(TARGET)):
    raise ValueError('UnexpectedIsolationRoot')
ENV={**os.environ,'PYTHONUTF8':'0'}
STATUS=WORK/'windows-controller.json'

def phase(name,**extra):
    write_json(STATUS,{'status':'incomplete','phase':name,**extra})

def run(name,args):
    logfile=WORK/(name+'.log')
    number=2
    while logfile.exists():
        logfile=WORK/(name+'-'+str(number)+'.log')
        number+=1
    with logfile.open('xb') as log:
        code=subprocess.run(args,cwd=ROOT,env=ENV,stdout=log,stderr=subprocess.STDOUT).returncode
    if code:
        raise RuntimeError(name+':'+str(code))

def module(name,*args):
    run('windows-'+name,[sys.executable,'-m','scripts.p6_windows_isolation_probe',name,'--root',str(TARGET),*args])

def wait_for(path,seconds,check_exit=False):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        if path.is_file():
            return
        if check_exit:
            exit_file=TARGET/'inbox/application-exit.txt'
            if exit_file.is_file() and exit_file.read_text().strip() not in ('','0'):
                raise RuntimeError('ApplicationFailed')
        time.sleep(1)
    raise TimeoutError(path.name)

prepared=False
result={}
try:
    old_directory_log=WORK/'windows-user-directories.log'
    if old_directory_log.exists():
        old_directory_log.rename(WORK/('windows-user-directories-'+str(time.time_ns())+'.log'))
    phase('preparing_directories')
    run('directories-user',[str(Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/native/powershell/pwsh.exe'),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(WORK/'prepare_windows_directories.ps1')])
    phase('waiting_candidate')
    wait_for(WORK/'windows-candidate-ready.json',7200)
    ready=json.loads((WORK/'windows-candidate-ready.json').read_text(encoding='utf-8'))
    candidate=Path(ready['candidate']).resolve()
    if candidate.parent!=WORK.resolve():
        raise ValueError('UnexpectedCandidateDirectory')
    frozen,fingerprint=load_candidate(candidate)
    if fingerprint!=ready['candidate_sha256'] or frozen['external_nonce']!=ready['candidate_nonce']:
        raise ValueError('CandidateMismatch')
    phase('preparing_database_and_sources')
    module('prepare','--candidate-sha256',fingerprint,'--candidate-nonce',frozen['external_nonce'])
    prepared=True
    interpreter=TARGET/'tooling/python-env/Scripts/python.exe'
    probe=TARGET/'tooling/scripts/p6_windows_isolation_probe.py'
    launch=TARGET/'tooling/application-run.ps1'
    launch.write_text("$ErrorActionPreference='Stop'\n$env:PYTHONUTF8='0'\n& '"+str(interpreter)+"' '"+str(probe)+"' application --root '"+str(TARGET)+"' --timeout 600 *> '"+str(TARGET/'inbox/application-console.log')+"'\n$taskExit=$LASTEXITCODE\n[IO.File]::WriteAllText('"+str(TARGET/'inbox/application-exit.txt')+"',[string]$taskExit)\nWrite-Output ('ApplicationExit='+$taskExit)\n",encoding='utf-8')
    phase('ready_for_engineering_console',root=str(TARGET),launch=str(launch))
    wait_for(TARGET/'inbox/application-before.json',1200,True)
    phase('publishing_second_anchor')
    module('finish')
    wait_for(TARGET/'inbox/application-after.json',90,True)
    wait_for(TARGET/'inbox/application-exit.txt',30)
    if (TARGET/'inbox/application-exit.txt').read_text().strip()!='0':
        raise RuntimeError('ApplicationExit')
    phase('registering')
    run('register',[sys.executable,'-m','scripts.p6_unified_acceptance','windows','--candidate',str(candidate),'--isolation-root',str(TARGET)])
    result={'status':'passed','application_exit':0,'candidate_sha256':fingerprint}
except Exception as exc:
    current=json.loads(STATUS.read_text(encoding='utf-8')) if STATUS.exists() else {}
    result={'status':'incomplete','phase':current.get('phase'),'error_type':type(exc).__name__}
finally:
    if prepared:
        try:
            module('cleanup')
            result['owned_database_cleanup']='passed'
        except Exception as exc:
            result['owned_database_cleanup']=type(exc).__name__
write_json(STATUS,result)
print(json.dumps(result),flush=True)
raise SystemExit(0 if result.get('status')=='passed' else 2)
