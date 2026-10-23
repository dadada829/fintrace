"""只读检查本轮受管 SQLite；不调用 MCP 或创建业务回执。"""
import json
import sys
from pathlib import Path

ROOT=Path.cwd();WORK=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'backend'))
from app.mcp.report_store import ReportStore

private=json.loads((WORK/'private.json').read_text(encoding='utf-8'))
store=ReportStore(private['profile'],readonly=True)
with store.connection() as conn:
    counts={table:conn.execute('SELECT count(*) FROM '+table).fetchone()[0] for table in ('artifacts','calls')}
print(json.dumps({'schema':'p6-real-report-readonly-storage-counts-v1','counts':counts,'readonly':True,'production_enabled':False}))
