"""验证实际入口后提交单个 L2 意图；不执行批准/拒绝决定。"""
import hashlib
import json
import sys
import uuid
from pathlib import Path

import httpx

ROOT=Path.cwd();WORK=Path(__file__).resolve().parent
OLD=ROOT/'backend/var/p6-human-review-20261023-9aa64b02ea4745ae89ec91d913d7e6d4'
sys.path.insert(0,str(ROOT/'backend'))
from app.runs.canonical import canonical_json

private=json.loads((WORK/'private.json').read_text(encoding='utf-8'))
old=json.loads((OLD/'private.json').read_text(encoding='utf-8'))
target=Path(private['root']);meta=private['metadata']
ready=json.loads((target/'inbox/server-ready.json').read_text(encoding='utf-8'))
draft=json.loads((OLD/'next-export-draft.json').read_text(encoding='utf-8'))
base=f'http://127.0.0.1:{ready["port"]}'
headers={'Authorization':'Bearer '+private['action_token']}
request={'create_request_id':str(uuid.uuid4()),'tool':'export_report','input':draft['input'],'budget_limits':{'tokens':'0','tool_calls':'6','replans':'0'}}
if (WORK/'request-before-send.json').exists():
    request=json.loads((WORK/'request-before-send.json').read_text(encoding='utf-8'))
assert not (WORK/'submitted-request.json').exists()
checks={}
with httpx.Client(base_url=base,timeout=30,trust_env=False) as client:
    response=client.get('/api/v1/governance/reports/'+meta['source_run_id'],headers=headers)
    assert response.status_code==200,response.status_code
    report=response.json()['data']
    assert report['version']==1 and report['decision_id']==draft['input']['signoff_id']
    assert hashlib.sha256(canonical_json(report['payload']).encode()).hexdigest()==meta['bytes_sha256']
    checks['read_same_signed_report']=response.status_code
    response=client.post('/api/v1/audit/verify',headers=headers,json={})
    assert response.status_code==200
    audit=response.json()['data'];assert audit['status']=='complete' and not audit['errors']
    checks['initial_independent_audit_complete']=audit
    response=client.get('/api/v1/approvals',headers=headers);assert response.status_code==200
    previous=response.json()['data']
    assert all(item['intent_sha256']==draft['intent_sha256'] for item in previous)
    assert len(previous)<=1
    checks['initial_pending_approvals']=len(previous)
    response=client.post('/api/v1/governance/requests',headers={'Authorization':'Bearer '+old['token']},json=request)
    assert response.status_code==403,response.status_code
    checks['content_identity_cannot_submit']=response.status_code
    response=client.get('/api/v1/governance/reports/'+meta['source_run_id'])
    assert response.status_code==401
    checks['unauthenticated_read_rejected']=response.status_code
    response=client.get('/docs');assert response.status_code==404
    checks['docs_not_mounted']=response.status_code
    if not (WORK/'request-before-send.json').exists():
        with (WORK/'request-before-send.json').open('x',encoding='utf-8') as file:
            json.dump(request,file,ensure_ascii=False,indent=2);file.write('\n')
    response=client.post('/api/v1/governance/requests',headers=headers,json=request)
    assert response.status_code==202,response.status_code
    result=response.json()['data'];assert result['tool']=='export_report' and result['risk']=='L2'
    response=client.get('/api/v1/approvals',headers=headers);assert response.status_code==200
    approvals=response.json()['data']
    pending=next(item for item in approvals if item['approval_id']==result['approval_id'])
    assert pending['status']=='pending' and pending['intent_sha256']==draft['intent_sha256']
    assert draft['input']['target'] in json.dumps(pending,ensure_ascii=False)
    record={'schema':'p6-real-report-submitted-action-v1','status':'awaiting_human_action_approval','base_url':base,'request':request,'result':result,'approval':pending,'preflight_checks':checks,'production_enabled':False}
    with (WORK/'submitted-request.json').open('x',encoding='utf-8') as file:
        json.dump(record,file,ensure_ascii=False,indent=2);file.write('\n')
    print(json.dumps({'status':record['status'],'approval_id':result['approval_id'],'run_id':result['run_id'],'expires_at':pending['expires_at'],'intent_sha256':pending['intent_sha256']}))
