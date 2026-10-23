"""实际工程账户启动的本机真实报告 API/worker；不持有操作者令牌或锚定凭据。"""
import asyncio
from contextlib import asynccontextmanager
import hashlib
import json
import logging
import os
from pathlib import Path
import socket
import sys

import uvicorn
from sqlalchemy.ext.asyncio import async_sessionmaker,create_async_engine

TARGET=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(TARGET/'tooling'),str(TARGET/'tooling/backend')]
from app.api.envelope import make_router
from app.config.manager import ConfigManager
from app.config.models import ConfigFile,GovernanceSection,ReportExportSection,RunsSection
from app.config.settings import EnvSettings
from app.gating.api import approval_page,create_governance_request,decide_approval_endpoint,governance_events,list_approvals_endpoint,list_tool_calls_endpoint,verify_audit_endpoint
from app.gating.report_api import export_content,report_content
from app.main import create_app
from app.mcp.report_store import initialize_store,ReportStore
from scripts.p6_windows_isolation_probe import identity,native_denial,process_sid,storage_acl

def read(name):return json.loads((TARGET/name).read_text(encoding='utf-8-sig'))
def write(name,value):
    with (TARGET/name).open('x',encoding='utf-8') as file:
        json.dump(value,file,ensure_ascii=False,indent=2);file.write('\n')

manifest=read('deployment.json');client=read('client.json');actor=identity()
assert actor['sid']==manifest['application_sid'] and not actor['administrator_group_present']
for name,digest in manifest['source_hashes'].items():assert hashlib.sha256((TARGET/'tooling'/name).read_bytes()).hexdigest()==digest
denials=[]
for name,access in [('private/anchor_key.json',0x80000000),('private/anchor_key.json',0x40000000),('private/anchor-state.json',0x80000000),('public/latest.json',0x40000000),('public/genesis.json',0x40000000),('tooling/serve_export.py',0x40000000),('client.json',0x40000000)]:
    result=native_denial(TARGET/name,access)
    assert result['denied'] and result['winerror']==5
    denials.append({'path':name,'access':access,**result})
if '--initialize-store' in sys.argv:
    initialize_store(client['profile'])
store=ReportStore(client['profile'],readonly=True)
with store.connection() as connection:
    assert connection.execute('SELECT count(*) FROM artifacts').fetchone()[0]==0
    assert connection.execute('SELECT count(*) FROM calls').fetchone()[0]==0
acl=storage_acl(Path(client['profile']['database_file']))
assert acl['owner_sid']==manifest['application_sid']
env=EnvSettings(_env_file=None,env='local',database_url=client['database_url'],redis_enabled=False,llm_api_key=None,embedding_api_key=None,rerank_api_key=None,runs_retrieval_database_url=None)
config=ConfigFile(governance=GovernanceSection(enabled=True,namespace='p6-real-report-'+client['profile']['deployment_id'],report_export=ReportExportSection(**client['profile']),mcp_cwd=str(TARGET/'tooling/backend'),audit_anchor_dir=str(TARGET/'public'),audit_public_key_file=str(TARGET/'public/public_key.json')),runs=RunsSection(inline_worker=True,fake_provider_dir=str(TARGET/'inbox/provider-unused')))
config.http.access_log=False;config.storage.data_dir=str(TARGET/'inbox/unused-data')
engine=create_async_engine(client['database_url'],hide_parameters=True)
factory=async_sessionmaker(engine,expire_on_commit=False,autoflush=False)
app=create_app(env,config=ConfigManager(env,file_config=config),configure_logging=False,load_db_overrides=False,runs_session_factory=factory)
router=make_router(tags=['local-real-report-export'])
routes=[('/governance/ui',approval_page,'GET'),('/governance/requests',create_governance_request,'POST'),('/approvals',list_approvals_endpoint,'GET'),('/approvals/{approval_id}/decisions',decide_approval_endpoint,'POST'),('/governance/events',governance_events,'GET'),('/runs/{run_id}/tool-calls',list_tool_calls_endpoint,'GET'),('/governance/reports/{run_id}',report_content,'GET'),('/governance/reports/{run_id}/exports/{artifact_ref}',export_content,'GET'),('/audit/verify',verify_audit_endpoint,'POST')]
for path,endpoint,method in routes:
    router.add_api_route('/api/v1'+path,endpoint,methods=[method],status_code=202 if path=='/governance/requests' else None)
app.router.routes[:]=router.routes
original_lifespan=app.router.lifespan_context
listener=socket.socket();listener.bind(('127.0.0.1',0));port=listener.getsockname()[1]
logging.getLogger().setLevel(logging.CRITICAL)

@asynccontextmanager
async def lifespan(app):
    async with original_lifespan(app):
        mcp=await app.state.governance.client.ensure()
        child=process_sid(mcp._process.pid)
        assert child['sid']==manifest['application_sid']
        write('inbox/server-ready.json',{'schema':'p6-real-report-application-ready-v1','pid':os.getpid(),'port':port,'host':'127.0.0.1','identity':actor,'mcp_process':child,'denials':denials,'storage_acl':acl,'source_files_verified':len(manifest['source_hashes']),'signoff_version':1,'production_enabled':False})
        async def stop_when_requested():
            while not (TARGET/'inbox/stop-server.flag').exists():await asyncio.sleep(1)
            server.should_exit=True
        stop=asyncio.create_task(stop_when_requested())
        try:yield
        finally:
            stop.cancel()
            await engine.dispose()
app.router.lifespan_context=lifespan
server=uvicorn.Server(uvicorn.Config(app,log_config=None,access_log=False,timeout_graceful_shutdown=10))
server.run(sockets=[listener])
