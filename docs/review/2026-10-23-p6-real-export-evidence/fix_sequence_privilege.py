"""仅补本轮执行角色的预算序列 USAGE；真实角色回滚预检，保留旧失败终态。"""
import json
import sys
import uuid
from pathlib import Path

from sqlalchemy import create_engine,text

ROOT=Path.cwd();WORK=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'backend'))
from app.config.settings import EnvSettings
from app.gating.permissions import identifier

private=json.loads((WORK/'private.json').read_text(encoding='utf-8'))
submitted=json.loads((WORK/'submitted-request.json').read_text(encoding='utf-8'))
schema=private['owned_schema'];role=private['application_role']
assert schema==private['metadata']['owned_schema'] and role.startswith('p6_live_app_')
admin=create_engine(EnvSettings().database_url.replace('+asyncpg','+psycopg'),hide_parameters=True)
with admin.begin() as conn:
    sequences=conn.scalars(text('SELECT sequencename FROM pg_sequences WHERE schemaname=:schema'),{'schema':schema}).all()
    assert sequences==['budget_ledger_entry_id_seq']
    before=conn.scalar(text('SELECT has_sequence_privilege(:role,:sequence,\'USAGE\')'),{'role':role,'sequence':schema+'.budget_ledger_entry_id_seq'})
    conn.execute(text(f'GRANT USAGE ON SEQUENCE {identifier(schema)}.budget_ledger_entry_id_seq TO {identifier(role)}'))
    conn.execute(text(f'REVOKE DELETE ON ALL TABLES IN SCHEMA {identifier(schema)} FROM {identifier(role)}'))
    for table in ('budget_ledger','run_events','report_signoffs'):
        conn.execute(text(f'REVOKE UPDATE ON {identifier(schema)}.{identifier(table)} FROM {identifier(role)}'))
admin.dispose()
app=create_engine(private['application_database_url'].replace('+asyncpg','+psycopg'),hide_parameters=True)
with app.connect() as conn:
    count_before=conn.scalar(text('SELECT count(*) FROM budget_ledger'))
    conn.rollback()
    transaction=conn.begin()
    row=conn.execute(text("INSERT INTO budget_ledger(run_id,dimension,op,amount,detail,ref) VALUES (:run,'tokens','reserve',0,'{}'::jsonb,:ref) RETURNING entry_id"),{'run':submitted['result']['run_id'],'ref':'operator-readiness-rollback-'+uuid.uuid4().hex}).scalar_one()
    assert row>0;transaction.rollback()
    count_after=conn.scalar(text('SELECT count(*) FROM budget_ledger'))
    assert count_before==count_after==0
    assert conn.scalar(text("SELECT has_sequence_privilege(current_user,:sequence,'USAGE')"),{'sequence':schema+'.budget_ledger_entry_id_seq'})
    for table in ('budget_ledger','run_events','report_signoffs'):
        assert not conn.scalar(text("SELECT has_table_privilege(current_user,:table,'UPDATE') OR has_table_privilege(current_user,:table,'DELETE')"),{'table':table})
    failed=conn.execute(text('SELECT status,dispatched_at FROM tool_calls WHERE call_id=:id'),{'id':submitted['result']['call_id']}).one()
    assert failed.status=='failed' and failed.dispatched_at is None
app.dispose()
proof={'schema':'p6-real-report-sequence-privilege-fix-v1','status':'passed','usage_before':before,'usage_after':True,'sequence':'budget_ledger_entry_id_seq','actual_application_insert_returning_rollback':True,'sequence_value_consumed_but_no_ledger_row':True,'ledger_rows_before':count_before,'ledger_rows_after':count_after,'old_failed_call_preserved':True,'old_business_dispatched_at':None,'append_only_updates_deletes_denied':['budget_ledger','run_events','report_signoffs'],'production_enabled':False}
with (WORK/'sequence-privilege-proof.json').open('x',encoding='utf-8') as file:
    json.dump(proof,file,ensure_ascii=False,indent=2);file.write('\n')
print(json.dumps({'status':'passed','actual_ledger_insert_rollback':True,'ledger_rows':0,'old_dispatch':None}))
