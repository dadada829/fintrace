import asyncio,json,sys,uuid
from pathlib import Path
from datetime import date
from decimal import Decimal
ROOT=Path.cwd()
sys.path.insert(0,str(ROOT/'backend'))
from sqlalchemy import select,text
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.facts import Fact
from app.facts.production import job_info
B=ROOT/'docs/implementation/2026-11-02-other-b23-evidence'
O=B/'database-incremental-existing-20261103'
async def main():
 resources=json.loads((ROOT/'backend/var/other-b23-20261103/final-v2/database/resources.json').read_bytes())
 receipts=json.loads((O/'uploads.json').read_bytes())
 prior=json.loads((B/'database-final-v2-resumed-20261103/uploads.json').read_bytes())
 documents=json.loads((O/'documents.json').read_bytes())['documents']
 assert len(receipts)==len(documents)==96
 byid={r['document_id']:r for r in receipts}
 engine=create_async_engine(resources['reader_url'],hide_parameters=True)
 preserved=[];mismatches=[];positives=0;counts={}
 async with async_sessionmaker(engine)() as session:
  ident=(await session.execute(text("select current_database(),current_user,current_setting('transaction_read_only')"))).one()
  assert tuple(ident)==(resources['database'],resources['reader_role'],'on')
  for table in ['documents','ingest_jobs','fact_production_jobs']:
   counts[table]=await session.scalar(text('select count(*) from '+table))
  counts['ingest_statuses']=[list(x) for x in (await session.execute(text('select status,count(*) from ingest_jobs group by status'))).all()]
  counts['fact_job_versions_statuses']=[list(x) for x in (await session.execute(text('select producer_version,status,count(*) from fact_production_jobs group by producer_version,status'))).all()]
  for r in prior:
   old=r['processing']['facts'];actual=job_info(await session.get(FactProductionJob,uuid.UUID(old['job_id'])))
   assert actual==old,r['document_id']
   preserved.append(r['document_id'])
  for doc in documents:
   r=byid[doc['document_id']];fact=await session.get(FactProductionJob,uuid.UUID(r['processing']['facts']['job_id']))
   assert fact.status=='succeeded' and fact.source_file_sha256==doc['sha256']
   for ref in doc['references']:
    if not ref['expected_qualified']:continue
    positives+=1
    start=date.fromisoformat(ref['period_start']) if ref.get('period_start') else None
    value=await session.scalar(select(Fact.value_num).where(Fact.entity_id==fact.entity_id,Fact.metric_code==ref['metric_code'],Fact.period_start==start,Fact.period_end==date.fromisoformat(ref['period_end']),Fact.period_type==('duration' if start else 'point_in_time'),Fact.scope=='consolidated',Fact.unit==ref['unit'],Fact.scale==ref['scale'],Fact.currency==ref['currency'],Fact.superseded_by.is_(None)))
    if value is None or value!=Decimal(ref['value']):mismatches.append({'document_id':doc['document_id'],'reference':ref,'actual_active_value':str(value) if value is not None else None,'producer_sha256':fact.producer_sha256})
 await engine.dispose()
 result={'database':resources['database'],'read_only':True,'documents_completed':len(receipts),'prior_completed_jobs_unchanged':len(preserved),'incremental_completed':len(receipts)-len(prior),'counts':counts,'positive_references':positives,'positive_values_matching':positives-len(mismatches),'positive_mismatches':mismatches,'qualification_or_forgery_tests_rerun':False,'same_candidate_final_acceptance':False}
 (O/'completion-readback-after-source-repair.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print({k:v for k,v in result.items() if k!='positive_mismatches'})
 print({'mismatch_documents':sorted(set(x['document_id'] for x in mismatches))})
asyncio.run(main())
