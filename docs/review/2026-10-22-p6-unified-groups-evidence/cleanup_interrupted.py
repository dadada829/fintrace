import json,re,sys
from pathlib import Path
root=Path.cwd();sys.path.insert(0,str(root/'backend'))
from app.config.settings import EnvSettings
from sqlalchemy import create_engine,text
work=root/'backend/var/p6-unified-finish-20261021';proof=json.loads((work/'interrupted-resource-check.json').read_text(encoding='utf-8'));schema=proof['schema'];roles=proof['roles']
assert re.fullmatch('p6_acl_[0-9a-f]{32}',schema);suffix=schema.removeprefix('p6_acl_');assert roles==['p6_'+kind+'_'+suffix for kind in ('owner','application','anchor','outsider')]
e=json.loads((root/'backend/var/p6-external-20261021/candidate/governance/attempt-001/evidence/automatic-expiry-grant.json').read_text(encoding='utf-8'));assert e['first']['schema']==schema and e['first']['role'] in roles
engine=create_engine(EnvSettings(_env_file=root/'backend/.env').database_url.replace('+asyncpg','+psycopg'))
try:
 with engine.begin() as conn:
  assert conn.scalar(text('SELECT count(*) FROM pg_stat_activity WHERE usename=ANY(:roles)'),{'roles':roles})==0
  outside=conn.scalar(text('SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace JOIN pg_roles r ON r.oid=c.relowner WHERE r.rolname=ANY(:roles) AND n.nspname<>:schema'),{'roles':roles,'schema':schema});assert outside==0
  conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
  for role in reversed(roles):
   exists=conn.scalar(text('SELECT count(*) FROM pg_roles WHERE rolname=:r'),{'r':role})
   if exists:
    conn.execute(text(f'DROP OWNED BY "{role}"'));conn.execute(text(f'DROP ROLE "{role}"'))
 with engine.connect() as conn:
  result={'schema':schema,'roles':roles,'remaining_schemas':list(conn.scalars(text('SELECT nspname FROM pg_namespace WHERE nspname=:n'),{'n':schema})),'remaining_roles':list(conn.scalars(text('SELECT rolname FROM pg_roles WHERE rolname=ANY(:n)'),{'n':roles})),'active_connections_before_cleanup':0,'outside_schema_owned_relations':outside}
finally:engine.dispose()
assert not result['remaining_schemas'] and not result['remaining_roles'];(work/'interrupted-resource-cleanup.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result))
