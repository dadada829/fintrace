"""以已验 Python 3.11/Middle 完整性解释器完成部署；不重建角色或重复登记授权。"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

from sqlalchemy import create_engine,text

ROOT=Path.cwd();WORK=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'backend')]
from app.config.manager import ConfigManager
from app.config.models import ConfigFile,GovernanceSection
from app.config.settings import EnvSettings
from app.gating import anchor

def write(path,value):
    with path.open('x',encoding='utf-8') as file:
        json.dump(value,file,ensure_ascii=False,indent=2);file.write('\n')

def main():
    private=json.loads((WORK/'private.json').read_text(encoding='utf-8'))
    target=Path(private['root']);meta=private['metadata'];roles=private['roles'];profile=private['profile']
    assert not (target/'deployment.json').exists()
    prep=json.loads((target/'preparation.json').read_text(encoding='utf-8-sig'))
    candidate_dir=ROOT/'docs/review/2026-10-23-p6-report-qualification-evidence/candidate'
    data=(candidate_dir/'candidate.json').read_bytes();fingerprint=hashlib.sha256(data).hexdigest()
    assert fingerprint==meta['engineer_candidate_sha256']
    candidate=json.loads(data)
    for row in candidate['sources']:assert hashlib.sha256((ROOT/row['path']).read_bytes()).hexdigest()==row['sha256']
    engine=create_engine(private['application_database_url'].replace('+asyncpg','+psycopg'),hide_parameters=True)
    with engine.connect() as conn:
        head=conn.execute(text('SELECT version,decision_id FROM report_authorities WHERE report_key=:key'),{'key':meta['report_key']}).one()
        assert head.version==1 and str(head.decision_id)=='316e3da7-436d-4be1-a7ab-e8dea762a122'
        assert conn.scalar(text('SELECT count(*) FROM tool_calls'))==0
    engine.dispose()
    for source in (ROOT/'backend/app').rglob('*.py'):
        dest=target/'tooling/backend/app'/source.relative_to(ROOT/'backend/app')
        dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest)
    probe=target/'tooling/scripts/p6_windows_isolation_probe.py'
    probe.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/'scripts/p6_windows_isolation_probe.py',probe)
    shutil.copyfile(WORK/'serve_export.py',target/'tooling/serve_export.py')
    source_hashes={p.relative_to(target/'tooling').as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in [*(target/'tooling/backend/app').rglob('*.py'),probe,target/'tooling/serve_export.py']}
    frozen={row['path']:row['sha256'] for row in candidate['sources']}
    for name,digest in source_hashes.items():
        if name!='serve_export.py':assert frozen[name]==digest
    cfg=ConfigManager(EnvSettings(_env_file=None,database_url=private['anchor_database_url'],redis_enabled=False,llm_api_key=None,embedding_api_key=None,rerank_api_key=None),file_config=ConfigFile(governance=GovernanceSection(enabled=True,audit_anchor_dir=str(target/'public'),audit_private_key_file=str(target/'private/anchor_key.json'),audit_public_key_file=str(target/'public/public_key.json'))))
    anchor.init_anchor(cfg);initial=anchor.publish_once(cfg)
    assert initial['status']=='signed'
    write(target/'private/anchor-state.json',{'database_url':private['anchor_database_url'],'root':str(target)})
    write(target/'client.json',{'database_url':private['application_database_url'],'profile':profile})
    deployment={'schema':'p6-real-report-local-deployment-v1','scope':'internal_local_archive_with_unassessed_limits','root':str(target),'owned_schema':private['owned_schema'],'application_role':private['application_role'],'anchor_role':roles['anchor'],'anchor_sid':prep['anchor_sid'],'application_sid':prep['application_sid'],'source_hashes':source_hashes,'candidate_sha256':fingerprint,'candidate_nonce':candidate['external_nonce'],'source_run_id':meta['source_run_id'],'artifact_id':meta['artifact_id'],'bytes_sha256':meta['bytes_sha256'],'byte_size':meta['byte_size'],'profile':profile,'actor_id':private['actor_id'],'signoff_id':str(head.decision_id),'signoff_version':1,'initial_anchor':initial,'production_enabled':False}
    write(target/'deployment.json',deployment);write(WORK/'deployment.json',deployment)
    print(json.dumps({'status':'prepared','source_files':len(source_hashes),'signoff_version':1,'initial_anchor':initial,'production_enabled':False}))

if __name__=='__main__':
    try:main()
    except Exception as exc:
        import traceback
        print(json.dumps({'status':'failed','error_type':type(exc).__name__,'lines':[frame.lineno for frame in traceback.extract_tb(exc.__traceback__) if Path(frame.filename).name==Path(__file__).name]}),file=sys.stderr)
        raise SystemExit(1) from None
