"""从实际双身份回执/JUnit 封存本轮证据；明确排除私钥和两类连接配置。"""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[3]
WORK=Path(__file__).resolve().parent
RAW=ROOT/'docs/review/2026-10-21-p6-windows-isolation-evidence'
def write(p,value):
 p.parent.mkdir(parents=True,exist_ok=True)
 p.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
def passed(name):
 rows=list(ET.parse(WORK/name).getroot().iter('testcase'))
 assert all(not any(r.findall(t) for t in ['failure','error','skipped']) for r in rows),name
 return rows

def seal():
 candidate=json.loads((WORK/'candidate.json').read_text(encoding='utf-8'))
 for row in candidate['source_files']+candidate['dependencies']:
  assert hashlib.sha256((ROOT/row['path']).read_bytes()).hexdigest()==row['sha256'],row['path']
 units=passed('unit-final.xml'); assert len(units)==24
 assert sum('test_p6_anchor_private_path' in r.attrib['classname'] for r in units)==8
 assert len(passed('legacy-regression.xml'))==1
 hook=passed('unit-hook.xml')
 result=json.loads((WORK/'os-results.json').read_text(encoding='utf-8'))
 assert result['status']=='passed' and result['access_denials']==20
 ps=json.loads((WORK/'powershell-checks.json').read_text(encoding='utf-8-sig'))
 assert ps['parse_errors']==0 and len(ps['guard_cases'])==4 and all(x['denied'] for x in ps['guard_cases'])
 cleanup=json.loads((WORK/'database-cleanup.json').read_text(encoding='utf-8'))
 assert not any(cleanup.values())
 result.update({'code_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip(),
  'new_unit_cases':8,'scoped_unit_cases':24,'legacy_integration_cases':1,'mandatory_worktree_unit_cases':len(hook),
  'setup_positive_cases':1,'setup_negative_cases':4,'failures':0,'errors':0,'skipped':0,
  'production_enabled':False,'unified_wp06_candidate':False,'private_material_archived':False})
 write(WORK/'results.json',result)
 RAW.mkdir(parents=True,exist_ok=True)
 redactions=[]
 pattern=re.compile(r'(postgresql(?:\+\w+)?://[^:\s\'"<>]+:)[^@\s\'"<>]+(@)')
 for p in WORK.iterdir():
  if p.is_file() and p.suffix in ('.json','.log','.xml','.txt','.py'):
   if p.suffix=='.log' and p.read_bytes().startswith((b'\xff\xfe',b'\xfe\xff')):
    shutil.copyfile(p,RAW/p.name);continue
   body=p.read_text(encoding='utf-8-sig')
   body,n=pattern.subn(r'\1[REDACTED_URI_PASSWORD]\2',body)
   if n:redactions.append({'path':p.name,'replacements':n,'original_sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
   (RAW/p.name).write_text(body,encoding='utf-8',newline='\n')
 stage=Path((WORK/'root.txt').read_text(encoding='utf-8-sig').strip())
 # allowlist，绝不递归复制 stage，也不复制 client.json/private 或测试运行环境。
 for name in ('preparation.json','manifest.json','anchor-initial.json','anchor-final.json','cleanup.json'):
  shutil.copyfile(stage/name,RAW/name)
 for name in ('application-before.json','application-after.json','application-console.log'):
  source=stage/'inbox'/name
  if source.exists():shutil.copyfile(source,RAW/name)
 for source in sorted((stage/'public').rglob('*.json')):
  dest=RAW/'public'/source.relative_to(stage/'public');dest.parent.mkdir(parents=True,exist_ok=True)
  shutil.copyfile(source,dest)
 for row in candidate['source_files']:
  dest=RAW/'source'/row['path'];dest.parent.mkdir(parents=True,exist_ok=True)
  shutil.copyfile(ROOT/row['path'],dest)
 write(RAW/'redaction.json',{'policy':'统一遮盖 PostgreSQL URI 密码字段（含单元夹具/既有掩码），原件只保留摘要','files':redactions})
 assert not (RAW/'private').exists() and not (RAW/'client.json').exists()
 print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':seal()
