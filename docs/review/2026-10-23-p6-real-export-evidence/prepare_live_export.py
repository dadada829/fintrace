"""为同一已签核报告准备隔离本地导出；不提交动作意图或审批决定。"""
import asyncio
import hashlib
import json
import secrets
import shutil
import sys
import uuid
from pathlib import Path

from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path.cwd()
WORK = Path(__file__).resolve().parent
OLD = ROOT / 'backend/var/p6-human-review-20261023-9aa64b02ea4745ae89ec91d913d7e6d4'
sys.path[:0] = [str(ROOT),str(ROOT/'backend')]
from app.config.manager import ConfigManager
from app.config.models import ConfigFile, GovernanceSection
from app.config.settings import EnvSettings
from app.gating import anchor
from app.gating.identity import new_token, upsert_principal
from app.gating.permissions import TABLES, configure_audit_permissions, identifier
from app.gating.repository import append_audit
from app.gating.reports import set_report_grant, verified_publication
from scripts.p6_unified_acceptance import load_candidate

def write(path,value):
    with path.open('x',encoding='utf-8') as file:
        json.dump(value,file,ensure_ascii=False,indent=2);file.write('\n')

async def main():
    assert not (WORK/'private.json').exists()
    target=Path((WORK/'windows-root.txt').read_text(encoding='utf-8').strip())
    prep=json.loads((target/'preparation.json').read_text(encoding='utf-8-sig'))
    old=json.loads((OLD/'private.json').read_text(encoding='utf-8'))
    meta=old['metadata'];schema=meta['owned_schema'];roles=meta['owned_roles']
    candidate,fingerprint=load_candidate(ROOT/'docs/review/2026-10-23-p6-report-qualification-evidence/candidate')
    assert fingerprint==meta['engineer_candidate_sha256']
    root_url=make_url(EnvSettings().database_url)
    engine=create_async_engine(root_url,connect_args={'server_settings':{'search_path':schema+',public'}},hide_parameters=True)
    factory=async_sessionmaker(engine,expire_on_commit=False,autoflush=False)
    async with factory() as session:
        head=(await session.execute(text('SELECT version,decision_id FROM report_authorities WHERE report_key=:key'),{'key':meta['report_key']})).one()
        assert head.version==1 and str(head.decision_id)=='316e3da7-436d-4be1-a7ab-e8dea762a122'
        assert await session.scalar(text("SELECT decision FROM report_signoffs WHERE decision_id=:id"),{'id':head.decision_id})=='approve'
        report=await verified_publication(session,uuid.UUID(meta['source_run_id']))
        assert report.bytes_sha256==meta['bytes_sha256'] and len(report.data)==meta['byte_size']
        assert await session.scalar(text('SELECT count(*) FROM tool_calls'))==0
    suffix=target.name.rsplit('-',1)[1]
    app_role='p6_live_app_'+suffix
    app_password=secrets.token_urlsafe(32);anchor_password=secrets.token_urlsafe(32)
    application_url=root_url.set(username=app_role,password=app_password).render_as_string(hide_password=False)
    signer_url=root_url.set(username=roles['anchor'],password=anchor_password).render_as_string(hide_password=False)
    actor_id='wyh30-local-report-export';token=new_token()
    profile={'deployment_id':suffix,'storage_id':secrets.token_hex(16),'database_file':str(target/'exports/report.sqlite3'),'max_storage_bytes':2097152,'max_receipt_rows':128,'call_timeout_s':15.0}
    private={'application_database_url':application_url,'anchor_database_url':signer_url,'action_token':token,'actor_id':actor_id,'application_role':app_role,'profile':profile,'metadata':meta,'roles':roles,'owned_schema':schema,'root':str(target)}
    write(WORK/'private.json',private)
    admin=create_engine(root_url.render_as_string(hide_password=False).replace('+asyncpg','+psycopg'),hide_parameters=True)
    with admin.begin() as conn:
        conn.exec_driver_sql(sql.SQL('CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD {}').format(sql.Identifier(app_role),sql.Literal(app_password)).as_string())
        conn.exec_driver_sql(sql.SQL('ALTER ROLE {} LOGIN PASSWORD {}').format(sql.Identifier(roles['anchor']),sql.Literal(anchor_password)).as_string())
        for name in (app_role,roles['anchor']):
            conn.exec_driver_sql(sql.SQL('ALTER ROLE {} SET search_path TO {},public').format(sql.Identifier(name),sql.Identifier(schema)).as_string())
        configure_audit_permissions(conn,schema=schema,owner=roles['owner'],application=app_role,anchor=roles['anchor'])
        tables=conn.scalars(text('SELECT tablename FROM pg_tables WHERE schemaname=:schema'),{'schema':schema}).all()
        for table in tables:
            if table in TABLES:continue
            conn.execute(text(f'GRANT SELECT,INSERT,UPDATE,DELETE ON {identifier(schema)}.{identifier(table)} TO {identifier(app_role)}'))
        external=conn.scalar(text("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE c.relkind IN ('r','p') AND n.nspname NOT IN (:schema,'pg_catalog','information_schema') AND n.nspname NOT LIKE 'pg_%' AND (has_table_privilege(:role,c.oid,'INSERT') OR has_table_privilege(:role,c.oid,'UPDATE') OR has_table_privilege(:role,c.oid,'DELETE'))"),{'schema':schema,'role':app_role})
        assert external==0
    admin.dispose()
    async with factory() as session:
        await upsert_principal(session,principal_id=actor_id,display_name='WYH30 本机报告导出动作审批',token=token,permissions=['view','view_report_content','submit_intent','decide_approval','verify_audit'])
        grant=await set_report_grant(session,source_run_id=uuid.UUID(meta['source_run_id']),principal_id=actor_id,rights=['read','export'],expected_version=0,reason='同一已由本人签核的报告，准备一次本机受管导出；动作仍需本人单独批准',chain_id='governance')
        assert grant.version==1
        await append_audit(session,chain_id='governance',event_type='report.local_deployment_prepared',principal_id=actor_id,run_id=uuid.UUID(meta['source_run_id']),payload={'deployment_id':suffix,'bytes_sha256':meta['bytes_sha256'],'byte_size':meta['byte_size'],'production_enabled':False})
        await session.commit()
    await engine.dispose()
    for source in (ROOT/'backend/app').rglob('*.py'):
        dest=target/'tooling/backend/app'/source.relative_to(ROOT/'backend/app')
        dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest)
    probe=target/'tooling/scripts/p6_windows_isolation_probe.py'
    probe.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(ROOT/'scripts/p6_windows_isolation_probe.py',probe)
    shutil.copyfile(WORK/'serve_export.py',target/'tooling/serve_export.py')
    source_hashes={p.relative_to(target/'tooling').as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in [*(target/'tooling/backend/app').rglob('*.py'),probe,target/'tooling/serve_export.py']}
    frozen={row['path']:row['sha256'] for row in candidate['sources']}
    for name,digest in source_hashes.items():
        if name=='serve_export.py':continue
        expected=name if name.startswith('scripts/') else name
        assert frozen[expected]==digest
    cfg=ConfigManager(EnvSettings(_env_file=None,database_url=signer_url,redis_enabled=False,llm_api_key=None,embedding_api_key=None,rerank_api_key=None),file_config=ConfigFile(governance=GovernanceSection(enabled=True,audit_anchor_dir=str(target/'public'),audit_private_key_file=str(target/'private/anchor_key.json'),audit_public_key_file=str(target/'public/public_key.json'))))
    anchor.init_anchor(cfg);initial=anchor.publish_once(cfg)
    assert initial['status']=='signed'
    write(target/'private/anchor-state.json',{'database_url':signer_url,'root':str(target)})
    write(target/'client.json',{'database_url':application_url,'profile':profile})
    deployment={'schema':'p6-real-report-local-deployment-v1','scope':'internal_local_archive_with_unassessed_limits','root':str(target),'owned_schema':schema,'application_role':app_role,'anchor_role':roles['anchor'],'anchor_sid':prep['anchor_sid'],'application_sid':prep['application_sid'],'source_hashes':source_hashes,'candidate_sha256':fingerprint,'candidate_nonce':candidate['external_nonce'],'source_run_id':meta['source_run_id'],'artifact_id':meta['artifact_id'],'bytes_sha256':meta['bytes_sha256'],'byte_size':meta['byte_size'],'profile':profile,'actor_id':actor_id,'signoff_id':str(head.decision_id),'signoff_version':1,'initial_anchor':initial,'production_enabled':False}
    write(target/'deployment.json',deployment);write(WORK/'deployment.json',deployment)
    print(json.dumps({'status':'prepared','source_files':len(source_hashes),'signoff_version':1,'initial_anchor':initial,'production_enabled':False}))

if __name__=='__main__':
    try:asyncio.run(main())
    except Exception as exc:
        import traceback
        print(json.dumps({'status':'failed','error_type':type(exc).__name__,'lines':[frame.lineno for frame in traceback.extract_tb(exc.__traceback__) if Path(frame.filename).name==Path(__file__).name]}),file=sys.stderr)
        raise SystemExit(1) from None
