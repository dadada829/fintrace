"""只读取得动作审批与工具终态；不创建、批准、重发或对账结算。"""
import json
from pathlib import Path

from sqlalchemy import create_engine,text

WORK=Path(__file__).resolve().parent
private=json.loads((WORK/'private.json').read_text(encoding='utf-8'))
submitted=json.loads((WORK/'submitted-request.json').read_text(encoding='utf-8'))
engine=create_engine(private['application_database_url'].replace('+asyncpg','+psycopg'),hide_parameters=True)
with engine.connect() as conn:
    approval=conn.execute(text('SELECT approval_id,status,decided_by,expected_version,decision_request_id,expires_at FROM approvals WHERE approval_id=:id'),{'id':submitted['result']['approval_id']}).mappings().one()
    call=conn.execute(text('SELECT call_id,status,result_summary,result_digest,action_fingerprint,version FROM tool_calls WHERE call_id=:id'),{'id':submitted['result']['call_id']}).mappings().one()
    run=conn.execute(text('SELECT status FROM runs WHERE run_id=:id'),{'id':submitted['result']['run_id']}).scalar_one()
print(json.dumps({'approval':dict(approval),'call':dict(call),'run_status':run},ensure_ascii=False,default=str,indent=2))
engine.dispose()
