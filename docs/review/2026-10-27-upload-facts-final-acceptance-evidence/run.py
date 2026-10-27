"""真实上传产物→只读快照→实际八State→报告／发现／引用API；无供应商发送。"""
from __future__ import annotations

import asyncio
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / 'backend/var/upload-facts-final-acceptance-20261027/final-candidate'
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
import httpx
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from app.config.manager import ConfigManager
from app.config.models import ConfigFile, RunsSection
from app.config.settings import EnvSettings
from app.db.models.workflow import PromptTemplate
from app.diligence.analysis import DiligenceAnalysis, render_diligence, verify_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.store import register_inputs
from app.facts.production import producer_digest
from app.main import create_app
from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID
from app.runs import repository as core
from app.runs.worker import RunWorker
from app.workflow import repository as workflow


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str)+'\n', encoding='utf-8', newline='\n')


async def main():
    resources = json.loads((PRIVATE/'resources.json').read_bytes())
    assert resources['database'].startswith('fintrace_upload_facts_') and resources['database'] != 'fintrace_upload_facts_5f4f60f26e2a'
    url = make_url(resources['app_url'])
    assert url.database == resources['database'] and url.username == resources['app_role']
    candidate = producer_digest()
    if (BASE/'summary.json').exists():
        raise ValueError('本目录已有冻结结果；复做使用新证据目录和新隔离库')
    engine = create_async_engine(url)
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    bundles = {ticker:DiligenceInputs.model_validate_json((BASE/'report-inputs'/f'{ticker}.json').read_bytes()) for ticker in ('CVX','RBRK')}
    async with factory() as session:
        template = await session.get(PromptTemplate, (DEFAULT_TEMPLATE_ID,1))
        if template is None:
            session.add(PromptTemplate(template_id=DEFAULT_TEMPLATE_ID,version=1,content=DEFAULT_TEMPLATE,content_sha256=hashlib.sha256(DEFAULT_TEMPLATE.encode()).hexdigest(),variables=['task','subject','periods','documents'],active=True))
        for bundle in (*bundles.values(), DiligenceInputs.model_validate_json((BASE/'inputs/CVX.json').read_bytes())):
            await register_inputs(session,bundle,prepared_by='registered-upload-reader-final-acceptance')
        await session.commit()
    settings = EnvSettings(_env_file=None, env='test', database_url=resources['app_url'], redis_enabled=False, config_file='__final_acceptance__',log_level='ERROR')
    config = ConfigFile(runs=RunsSection(workflow_enabled=True,diligence_enabled=True,inline_worker=False,lease_ttl_s=600,heartbeat_interval_s=20,fake_provider_dir=str(PRIVATE/'unused-provider'),diligence_namespace='upload-facts-final-acceptance'))
    app = create_app(settings,config=ConfigManager(settings,file_config=config),configure_logging=False,load_db_overrides=False,runs_session_factory=factory)
    checkpoints_path = PRIVATE/'report-checkpoints.json'
    checkpoints = json.loads(checkpoints_path.read_bytes()) if checkpoints_path.exists() else {}
    records = []
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://final-acceptance',timeout=None) as client:
        oversized = DiligenceInputs.model_validate_json((BASE/'inputs/CVX.json').read_bytes())
        rejected = await client.post('/api/v1/runs', json={'kind':'due_diligence','diligence':{'input_sha256':oversized.sha256,'create_request_id':str(uuid4())},'budget_limits':{'tokens':'0','tool_calls':'0','replans':'2'}})
        assert 400 <= rejected.status_code < 500 and '缩小' in rejected.text, rejected.text
        save(BASE/'scope-rejection.json',{'status_code':rejected.status_code,'response':rejected.json(),'registered_periods':13,'run_created':False})
        for ticker,bundle in bundles.items():
            request_id = checkpoints.get(ticker,{}).get('request_id',str(uuid4()))
            body = {'kind':'due_diligence','diligence':{'input_sha256':bundle.sha256,'create_request_id':request_id},'budget_limits':{'tokens':'0','tool_calls':'0','replans':'2'}}
            response = await client.post('/api/v1/runs',json=body)
            assert response.status_code == 202, response.text
            rid = response.json()['data']['run_id']
            checkpoints[ticker] = {'request_id':request_id,'run_id':rid,'producer_app_sha256':candidate,'input_sha256':bundle.sha256}
            save(checkpoints_path,checkpoints)
            repeated = await client.post('/api/v1/runs',json=body)
            assert repeated.status_code == 202 and repeated.json()['data']['run_id']==rid
            worker = RunWorker(factory,registry=app.state.runs.registry,provider_root=str(PRIVATE/'unused-provider'),workflow_enabled=True,lease_ttl_s=600)
            current = await core.get_run(factory,UUID(rid))
            if current.status.value != 'succeeded':
                assert (await client.get(f'/api/v1/runs/{rid}/report')).status_code==404
                claimed = await core.claim_run(factory,UUID(rid),worker_instance=worker.instance_id,lease_ttl_s=600,include_workflows=True)
                assert claimed
                await worker.execute_run(UUID(rid),claimed[0])
            current = await core.get_run(factory,UUID(rid))
            assert current.status.value=='succeeded', (ticker,current.status)
            progress = await workflow.load_progress(factory,UUID(rid))
            assert len(progress['states'])==8 and all(state['status']=='passed' for state in progress['states'])
            response = await client.get(f'/api/v1/runs/{rid}/report')
            assert response.status_code==200,response.text
            published = response.json()['data']
            report = DiligenceAnalysis.model_validate(published['report'])
            verify_diligence(report,bundle)
            rendered = render_diligence(report)
            assert published['markdown']==rendered.markdown and rendered.unbound_occurrences==0
            assert report.schema_version=='p5-diligence-report-v3'
            assert dict(report.source_validation)=={fact.fact_id:fact.xbrl_agreement for fact in bundle.target.snapshot.facts}
            assert next(s for s in report.sections if s.name=='输入质量').status=='unassessed'
            assert '独立来源核验未覆盖全部输入' in published['markdown']
            findings = await client.get(f'/api/v1/runs/{rid}/findings')
            assert findings.status_code==200 and findings.json()['data']['sha256']==published['sha256']
            checked = []
            for citation in report.citations:
                fetched = await client.get(f'/api/v1/runs/{rid}/citations/{citation.citation_id}')
                assert fetched.status_code==200,fetched.text
                data = fetched.json()['data']
                assert data['sha256']==published['sha256'] and data['citation']==citation.model_dump(mode='json')
                facts = [fact for fact in bundle.target.snapshot.facts if fact.source==citation.source]
                assert len(facts)==1
                assert citation.source.cell_value==facts[0].value
                checked.append({'citation_id':str(citation.citation_id),'fact_id':str(facts[0].fact_id),'source_sha256':citation.source.raw_sha256,'page':citation.source.page,'row':citation.source.row,'col':citation.source.col})
            alien = await client.get(f'/api/v1/runs/{uuid4()}/citations/{report.citations[0].citation_id}')
            assert alien.status_code==404
            events = await client.get(f'/api/v1/runs/{rid}/events')
            assert events.status_code==200 and 'diligence_report_published' in events.text
            replay = await client.get(f'/api/v1/runs/{rid}/events',headers={'Last-Event-ID':str(current.event_seq)})
            assert replay.status_code==200 and 'event:' not in replay.text
            save(BASE/f'{ticker}-publication.json',published)
            (BASE/f'{ticker}-report.md').write_text(published['markdown'],encoding='utf-8',newline='\n')
            save(BASE/f'{ticker}-progress.json',progress)
            records.append({'ticker':ticker,'run_id':rid,'input_sha256':bundle.sha256,'published_sha256':published['sha256'],'snapshot_facts':len(bundle.target.snapshot.facts),'agreements':dict(Counter(str(state) for _,state in report.source_validation)),'rule_counts':dict(Counter(str(rule.outcome) for rule in report.rules)),'status':report.status,'claims':len(report.claims),'citations':len(checked),'financial_occurrences':rendered.financial_occurrences,'unbound_occurrences':rendered.unbound_occurrences,'states_passed':len(progress['states']),'citation_checks':checked,'repeat_create_same_run':True,'cross_run_citation_rejected':True,'terminal_sse_replay_empty':True})
    async with factory() as session:
        ledger = await session.scalar(text('SELECT count(*) FROM budget_ledger'))
        receipts = await session.scalar(text('SELECT count(*) FROM run_steps WHERE receipt IS NOT NULL'))
        publications = await session.scalar(text('SELECT count(*) FROM diligence_publications'))
        run_count = await session.scalar(text('SELECT count(*) FROM runs'))
    assert ledger==receipts==0 and publications==2 and run_count==2
    assert producer_digest()==candidate
    save(BASE/'report-chain-summary.json',{'producer_app_sha256':candidate,'database':resources['database'],'writer_role':resources['app_role'],'records':records,'publications':publications,'oversized_scope_rejected_without_500':True,'supplier_ledger_rows':ledger,'supplier_receipts':receipts,'model_calls':0,'new_downloads':0,'production_enabled':False})
    await engine.dispose()
    print('真实上传快照2份、八State各8/8、报告及引用API回查完成，供应商发送0')


if __name__=='__main__':
    asyncio.run(main())
