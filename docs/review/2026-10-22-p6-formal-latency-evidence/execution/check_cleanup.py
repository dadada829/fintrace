"""只读核验本轮具名资源，不扫描/清理不明归属的 P6 对象。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.config.settings import EnvSettings
from sqlalchemy import create_engine, text
from scripts.p6_unified_acceptance import write_json

suffixes = ["eb8ca6d6756c4ed895adf81945ac308b"]
target = Path((WORK / "windows-root.txt").read_text().strip())
suffixes.append(target.name.rsplit("-", 1)[1])
baseline = json.loads(next((WORK / "candidate/external/isolated_latency").glob(
    "attempt-*/evidence/baseline.json")).read_text(encoding="utf-8"))
latency_suffix = baseline["environment"][0].removeprefix("p6_application_")
schemas = ["p6_os_" + suffix for suffix in suffixes] + ["p6_acl_" + latency_suffix]
roles = [f"p6_os_{kind}_{suffix}" for suffix in suffixes for kind in ("owner", "application", "anchor")]
roles += [f"p6_{kind}_{latency_suffix}" for kind in ("owner", "application", "anchor", "outsider")]
engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
try:
    with engine.connect() as connection:
        found_schemas = [name for name in schemas if connection.scalar(
            text("SELECT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname=:name)"), {"name": name})]
        found_roles = [name for name in roles if connection.scalar(
            text("SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=:name)"), {"name": name})]
finally:
    engine.dispose()
result = {"checked_schemas": schemas, "checked_roles": roles,
          "remaining_schemas": found_schemas, "remaining_roles": found_roles,
          "passed": not found_schemas and not found_roles}
write_json(WORK / "database-cleanup.json", result)
print(json.dumps(result))
