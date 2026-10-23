import json,sys,time
from pathlib import Path
from sqlalchemy import create_engine,text
ROOT=Path.cwd();sys.path.insert(0,str(ROOT/'backend'))
from app.config.settings import EnvSettings
work=ROOT/'backend/var/p6-report-qualification-20261022'
root=Path((work/'windows-root.txt').read_text().strip())
suffix=root.name.rsplit('-',1)[-1]
schema='p6_os_'+suffix
roles=['p6_os_'+kind+'_'+suffix for kind in ('owner','application','anchor')]
engine=create_engine(EnvSettings().database_url.replace('+asyncpg','+psycopg'),hide_parameters=True)
with engine.connect() as conn:
    schema_remaining=conn.execute(text('SELECT count(*) FROM pg_namespace WHERE nspname=:name'),{'name':schema}).scalar_one()
    roles_remaining=sum(conn.execute(text('SELECT count(*) FROM pg_roles WHERE rolname=:name'),{'name':role}).scalar_one() for role in roles)
engine.dispose()
result={'schema':schema,'roles':roles,'schema_remaining':schema_remaining,'roles_remaining':roles_remaining,'verified_ns':time.time_ns(),'mode':'independent_readonly_check'}
(work/'database-cleanup.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result))
assert schema_remaining==roles_remaining==0
