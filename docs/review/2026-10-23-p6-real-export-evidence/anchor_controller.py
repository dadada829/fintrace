"""独立锚定身份周期签名；不创建意图、不审批、不执行业务工具。"""
import json
import sys
import time
from pathlib import Path

ROOT=Path.cwd();WORK=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/'backend')]
from app.config.manager import ConfigManager
from app.config.models import ConfigFile,GovernanceSection
from app.config.settings import EnvSettings
from app.gating import anchor
from scripts.p6_windows_isolation_probe import identity

private=json.loads((WORK/'private.json').read_text(encoding='utf-8'))
target=Path(private['root']);deployment=json.loads((WORK/'deployment.json').read_text(encoding='utf-8'))
actor=identity();assert actor['sid']==deployment['anchor_sid'] and actor['sid']!=deployment['application_sid']
cfg=ConfigManager(EnvSettings(_env_file=None,database_url=private['anchor_database_url'],redis_enabled=False,llm_api_key=None,embedding_api_key=None,rerank_api_key=None),file_config=ConfigFile(governance=GovernanceSection(enabled=True,audit_anchor_dir=str(target/'public'),audit_private_key_file=str(target/'private/anchor_key.json'),audit_public_key_file=str(target/'public/public_key.json'))))
try:
    while not (WORK/'stop-anchor.flag').exists():
        result=anchor.publish_once(cfg)
        state={'status':'running','identity':actor,'last_publish':result,'production_enabled':False}
        (WORK/'anchor-controller.json').write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        time.sleep(2)
except Exception as exc:
    (WORK/'anchor-controller-error.json').write_text(json.dumps({'status':'failed','error_type':type(exc).__name__})+'\n',encoding='utf-8')
    raise SystemExit(1) from None
