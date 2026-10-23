"""发送方停止后保存一致性备份及审计结论；不删除报告、签核或回执。"""
import asyncio
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

from sqlalchemy import create_engine,text
from sqlalchemy.ext.asyncio import async_sessionmaker,create_async_engine

ROOT=Path.cwd();WORK=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'backend'))
from app.gating.verification import verify_audit_chain
from app.mcp.report_store import ReportStore

private=json.loads((WORK/'private.json').read_text(encoding='utf-8'))
target=Path(private['root']);proof=json.loads((WORK/'export-proof.json').read_text(encoding='utf-8'))
assert (target/'inbox/server-exit.txt').read_text().strip()=='0'
engine=create_engine(private['application_database_url'].replace('+asyncpg','+psycopg'),hide_parameters=True)
with engine.connect() as conn:
    pending=conn.scalar(text("SELECT count(*) FROM tool_calls WHERE status IN ('pending','running','unknown')"))
    assert pending==0
    outstanding=conn.scalar(text("SELECT COALESCE(sum(CASE op WHEN 'reserve' THEN amount ELSE -amount END),0) FROM budget_ledger"));assert outstanding==0
    dispatches=conn.scalar(text('SELECT count(*) FROM tool_calls WHERE dispatched_at IS NOT NULL'));assert dispatches==1
engine.dispose()
backup=WORK/'report-consistent-backup.sqlite3';assert not backup.exists()
store=ReportStore(private['profile'],readonly=True)
with store.connection() as source,sqlite3.connect(backup) as output:
    source.backup(output)
    assert output.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    counts={name:output.execute('SELECT count(*) FROM '+name).fetchone()[0] for name in ('artifacts','calls')}
    assert counts=={'artifacts':1,'calls':1}
    data=output.execute('SELECT payload FROM artifacts').fetchone()[0]
    assert hashlib.sha256(data).hexdigest()==private['metadata']['bytes_sha256']
async def verify():
    engine=create_async_engine(private['application_database_url'],hide_parameters=True)
    try:
        return await verify_audit_chain(async_sessionmaker(engine,expire_on_commit=False),chain_id='governance',anchor_dir=str(target/'public'),public_key_file=str(target/'public/public_key.json'))
    finally:await engine.dispose()
audit=asyncio.run(verify());assert audit['status']=='complete' and not audit['errors']
result={'schema':'p6-real-report-local-closeout-v1','status':'passed','server_exit':0,'pending_running_unknown_calls':pending,'outstanding_all_dimensions':str(outstanding),'business_dispatches':dispatches,'sqlite_counts':counts,'native_sqlite_backup':{'file':backup.name,'bytes':backup.stat().st_size,'sha256':hashlib.sha256(backup.read_bytes()).hexdigest(),'integrity_check':'ok','payload_sha256':hashlib.sha256(data).hexdigest()},'audit_verification':audit,'owned_schema_retained':private['owned_schema'],'owned_role_names_retained':sorted(set(private['roles'].values())|{private['application_role']}),'production_enabled':False,'p6_overall_closed':False,'t0_ready':True}
with (WORK/'closeout-proof.json').open('x',encoding='utf-8') as file:
    json.dump(result,file,ensure_ascii=False,indent=2);file.write('\n')
print(json.dumps({'status':'passed','t0_ready':True,'pending_or_unknown':0,'outstanding':str(outstanding),'audit_status':audit['status'],'backup_integrity':'ok','production_enabled':False}))
