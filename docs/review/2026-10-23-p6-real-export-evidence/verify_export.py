"""核对本人动作决定、实际字节/逐调用回执/预算与独立锚点；不新发业务。"""
import hashlib
import json
import sys
import time
from datetime import UTC,datetime
from decimal import Decimal
from pathlib import Path

import httpx
from sqlalchemy import create_engine,text

ROOT=Path.cwd();WORK=Path(__file__).resolve().parent
OLD=ROOT/'backend/var/p6-human-review-20261023-9aa64b02ea4745ae89ec91d913d7e6d4'
sys.path[:0]=[str(ROOT),str(ROOT/'backend')]
from app.mcp.report_store import ReportStore
from app.mcp.report_types import ReportResult
from app.runs.canonical import canonical_json
from scripts.p6_windows_isolation_probe import process_sid,storage_acl

private=json.loads((WORK/'private.json').read_text(encoding='utf-8'))
submitted=json.loads((WORK/'submitted-request.json').read_text(encoding='utf-8'))
target=Path(private['root']);meta=private['metadata']
deployment=json.loads((WORK/'deployment.json').read_text(encoding='utf-8'))
ready=json.loads((target/'inbox/server-ready.json').read_text(encoding='utf-8'))
engine=create_engine(private['application_database_url'].replace('+asyncpg','+psycopg'),hide_parameters=True)
with engine.connect() as conn:
    approval=dict(conn.execute(text('SELECT * FROM approvals WHERE approval_id=:id'),{'id':submitted['result']['approval_id']}).mappings().one())
    call=dict(conn.execute(text('SELECT * FROM tool_calls WHERE call_id=:id'),{'id':submitted['result']['call_id']}).mappings().one())
    binding=dict(conn.execute(text('SELECT * FROM report_call_bindings WHERE call_id=:id'),{'id':call['call_id']}).mappings().one())
    assert approval['status']=='approved' and approval['decided_by']==private['actor_id']
    assert approval['reason'].strip() and approval['intent_sha256']==submitted['approval']['intent_sha256']
    assert call['status']=='succeeded' and call['dispatched_at'] is not None
    assert call['dispatched_at']>=approval['decided_at'] and call['dispatched_at']<approval['expires_at']
    result=ReportResult.model_validate(call['result_summary'])
    assert result.outcome=='created' and result.final is True
    assert result.bytes_sha256==meta['bytes_sha256'] and result.exported_bytes==meta['byte_size']
    assert result.created_call_id==str(call['call_id']) and result.new_stored_bytes==meta['byte_size']
    assert result.deployment_id==private['profile']['deployment_id'] and result.storage_id==private['profile']['storage_id']
    assert binding['signoff_version']==1 and str(binding['signoff_id'])==submitted['request']['input']['signoff_id']
    assert binding['requester_grant_version']==binding['approver_grant_version']==1
    assert binding['approver_id']==private['actor_id']
    head=conn.execute(text('SELECT version,decision_id FROM report_authorities WHERE report_key=:key'),{'key':meta['report_key']}).one()
    assert head.version==1 and str(head.decision_id)==str(binding['signoff_id'])
    run_status=conn.scalar(text('SELECT status FROM runs WHERE run_id=:id'),{'id':call['run_id']});assert run_status=='succeeded'
    ledger=[dict(row) for row in conn.execute(text('SELECT dimension,op,amount,ref FROM budget_ledger WHERE run_id=:id ORDER BY entry_id'),{'id':call['run_id']}).mappings().all()]
    totals={dim:{op:sum((row['amount'] for row in ledger if row['dimension']==dim and row['op']==op),Decimal(0)) for op in ('reserve','settle','release')} for dim in ('tokens','tool_calls','replans')}
    for row in totals.values():assert row['reserve']-row['settle']-row['release']==0
    assert totals['tokens']['settle']==0 and totals['tool_calls']['settle']==1
    counts={'tool_calls':conn.scalar(text('SELECT count(*) FROM tool_calls')),'dispatched_calls':conn.scalar(text('SELECT count(*) FROM tool_calls WHERE dispatched_at IS NOT NULL')),'pending_approvals':conn.scalar(text("SELECT count(*) FROM approvals WHERE status='pending'")),'unknown_calls':conn.scalar(text("SELECT count(*) FROM tool_calls WHERE status='unknown'"))}
    assert counts=={'tool_calls':2,'dispatched_calls':1,'pending_approvals':0,'unknown_calls':0}
engine.dispose()
store=ReportStore(private['profile'],readonly=True)
receipt=store.lookup(str(call['call_id']),call['action_fingerprint'])
assert receipt is not None and receipt['result']==call['result_summary']
stored=store.read(result.artifact_ref,private['actor_id'],meta['report_key'])
assert stored==(OLD/'published.json').read_bytes() and hashlib.sha256(stored).hexdigest()==meta['bytes_sha256']
with store.connection() as conn:
    storage_counts={table:conn.execute('SELECT count(*) FROM '+table).fetchone()[0] for table in ('artifacts','calls')}
    assert storage_counts=={'artifacts':1,'calls':1}
app_identity=process_sid(ready['pid']);mcp_identity=process_sid(ready['mcp_process']['pid'])
assert app_identity['sid']==mcp_identity['sid']==deployment['application_sid']
assert mcp_identity['creation_time_100ns']==ready['mcp_process']['creation_time_100ns']
acl=storage_acl(Path(private['profile']['database_file']));assert acl['owner_sid']==deployment['application_sid']
headers={'Authorization':'Bearer '+private['action_token']}
old=json.loads((OLD/'private.json').read_text(encoding='utf-8'))
download_path='/api/v1/governance/reports/'+meta['source_run_id']+'/exports/'+result.artifact_ref
with httpx.Client(base_url=submitted['base_url'],timeout=30,trust_env=False) as client:
    response=client.get(download_path,headers=headers)
    assert response.status_code==200 and response.content==stored
    assert response.headers['cache-control']=='no-store' and response.headers['x-content-type-options']=='nosniff'
    assert 'attachment' in response.headers['content-disposition']
    with (WORK/'authorized-download.json').open('xb') as file:file.write(response.content)
    assert client.get(download_path).status_code==401
    assert client.get(download_path,headers={'Authorization':'Bearer '+old['token']}).status_code==404
    audit=None
    for _ in range(10):
        response=client.post('/api/v1/audit/verify',headers=headers,json={});assert response.status_code==200
        audit=response.json()['data']
        if audit['status']=='complete':break
        time.sleep(1)
    assert audit['status']=='complete' and not audit['errors'] and audit['trusted_anchor']
proof={'schema':'p6-real-report-completed-export-v1','status':'passed','observed_at':datetime.now(UTC).isoformat(),
       'source_run_id':meta['source_run_id'],'artifact_id':meta['artifact_id'],'report_status':meta['report_status'],'rule_outcomes':meta['rule_outcomes'],
       'signoff_id':str(binding['signoff_id']),'signoff_version':1,'approval_id':str(approval['approval_id']),'action_decision':'approved','decided_by':approval['decided_by'],'decision_request_id':str(approval['decision_request_id']),
       'action_reason_sha256':hashlib.sha256(approval['reason'].encode()).hexdigest(),'action_reason_utf8_bytes':len(approval['reason'].encode()),
       'call_id':str(call['call_id']),'run_id':str(call['run_id']),'run_status':run_status,'intent_sha256':approval['intent_sha256'],
       'result':result.model_dump(mode='json'),'result_digest':call['result_digest'],'receipt_equals_pg_result':True,
       'download':{'status':200,'bytes':len(stored),'sha256':hashlib.sha256(stored).hexdigest(),'no_store':True,'unauthenticated_status':401,'other_principal_status':404},
       'ledger':ledger,'ledger_totals':totals,'outstanding_all_dimensions':0,'model_calls':0,
       'database_counts':counts,'sqlite_counts':storage_counts,'actual_application_process':app_identity,'actual_mcp_process':mcp_identity,'storage_acl':acl,
       'audit_verification':audit,'production_enabled':False,'business_send_count':1,'first_failed_attempt_preserved':True}
with (WORK/'export-proof.json').open('x',encoding='utf-8') as file:
    json.dump(proof,file,ensure_ascii=False,default=str,indent=2);file.write('\n')
print(json.dumps({'status':'passed','exported_bytes':len(stored),'business_sends':1,'sqlite':storage_counts,'audit_status':audit['status'],'verified_events':audit['verified_events'],'budget_tool_calls_settled':str(totals['tool_calls']['settle']),'production_enabled':False}))
