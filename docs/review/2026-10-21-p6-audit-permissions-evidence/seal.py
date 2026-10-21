"""从实际 JUnit 与逐项证据生成权限专项清单；历史失败副本脱敏后封存。"""
import hashlib
import json
import platform
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[3]
WORK=Path(__file__).resolve().parent
RAW=ROOT/'docs/review/2026-10-21-p6-audit-permissions-evidence'
SOURCES=['backend/app/gating/permissions.py','backend/app/gating/repository.py',
         'backend/tests/test_p6_audit_permissions.py','backend/tests/test_p6_audit_permissions_integration.py',
         'scripts/p6_configure_audit_roles.py']
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,value):
 p.parent.mkdir(parents=True,exist_ok=True)
 p.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
def head(): return subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip()
def freeze():
 deps=set()
 for package in ('runs','gating','mcp','diligence','workflow','db/models'):
  deps.update((ROOT/'backend/app'/package).rglob('*.py'))
 deps.update(ROOT/p for p in ('backend/pyproject.toml','backend/uv.lock','.pre-commit-config.yaml','backend/tests/p6_acceptance_support.py','backend/tests/p6_support.py','backend/app/db/diligence_guards.py'))
 write(WORK/'candidate.json',{'base_commit':head(),'python':platform.python_version(),
  'platform':platform.platform(),'scope':'独立数据库角色增量；不声称 OS 隔离或全部 WP06 统一冻结',
  'source_files':[{'path':p,'sha256':sha(ROOT/p)} for p in SOURCES],
  'dependencies':[{'path':p.relative_to(ROOT).as_posix(),'sha256':sha(p)} for p in sorted(deps)]})
 print('candidate frozen')
def passed(name):
 rows=list(ET.parse(WORK/name).getroot().iter('testcase'))
 assert all(not any(r.findall(tag) for tag in ('failure','error','skipped')) for r in rows),name
 return rows
def validate():
 c=json.loads((WORK/'candidate.json').read_text(encoding='utf-8'))
 for row in c['source_files']+c['dependencies']:
  assert sha(ROOT/row['path'])==row['sha256'],row['path']
 assert len(passed('integration-final-v2.xml'))==30
 assert len(passed('workflow-v4.xml'))==1
 assert len(passed('final.xml'))==11
 assert len(passed('regression.xml'))==2
 return c

def seal():
 c=validate(); count=len(passed('unit-hook.xml'))
 result={'code_commit':head(),'integration_cases':31,'new_unit_cases':11,'regression_cases':2,
  'mandatory_worktree_unit_cases':count,'failures':0,'errors':0,'skipped':0,
  'actual_database_logins':True,'set_role_as_identity_proof':False,
  'workflow_tools':4,'workflow_business_sends':4,'os_isolation_verified':False,
  'protected_or_shared_schema_migrations':0,'cost_cny':'0','production_enabled':False,
  'valid_junit':['integration-final-v2.xml','workflow-v4.xml','final.xml','regression.xml','unit-hook.xml'],
  'source_reuse':'四工具工作流执行后仅格式化测试文件；其他三十项在最终源文件上复测。仓库单元含已有未提交 P3 测试。'}
 write(WORK/'results.json',result)
 RAW.mkdir(parents=True,exist_ok=True)
 redacted=[]
 pattern=re.compile(r'(postgresql(?:\+\w+)?://[^:\s\'"<>]+:)[^@\s\'"<>]+(@)')
 for p in WORK.iterdir():
  if p.is_file() and p.suffix in ('.json','.log','.xml','.py','.txt'):
   content=p.read_text(encoding='utf-8-sig')
   content,n=pattern.subn(r'\1[REDACTED_REVOKED_EPHEMERAL_CREDENTIAL]\2',content)
   if n: redacted.append({'path':p.name,'replacements':n,'original_sha256':sha(p)})
   (RAW/p.name).write_text(content,encoding='utf-8',newline='\n')
 for folder in ('cases-final','workflow-v4'):
  shutil.copytree(WORK/folder,RAW/folder,dirs_exist_ok=True)
 for rel in SOURCES:
  dest=RAW/'source'/rel; dest.parent.mkdir(parents=True,exist_ok=True)
  shutil.copyfile(ROOT/rel,dest)
 write(RAW/'redaction.json',{'policy':'发布副本统一遮盖 PostgreSQL URI 密码字段（含已撤销临时凭据、夹具和既有掩码），保留原件摘要','files':redacted})
 print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':
 {'freeze':freeze,'validate':lambda: print('validated' if validate() else ''),'seal':seal}[sys.argv[1]]()
