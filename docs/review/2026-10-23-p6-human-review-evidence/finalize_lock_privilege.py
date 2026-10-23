"""仅对本轮随机 schema 补齐共享资源行的 INSERT ON CONFLICT 加锁权限。"""

import json
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path.cwd() / "backend"))
from app.config.settings import EnvSettings

work = Path(__file__).resolve().parent
metadata = json.loads((work / "review-metadata.json").read_text(encoding="utf-8"))
schema = metadata["owned_schema"]
role = metadata["owned_roles"]["web"]
assert schema.startswith("p6_review_") and len(schema) == 42
assert role == "p6_rv_web_" + schema.removeprefix("p6_review_")
engine = create_engine(
    EnvSettings().database_url.replace("+asyncpg", "+psycopg"), hide_parameters=True
)
with engine.begin() as conn:
    conn.execute(text(f'GRANT INSERT ON "{schema}".governance_resources TO "{role}"'))
engine.dispose()
print('{"status":"passed","scope":"owned_schema_resource_lock_only"}')
