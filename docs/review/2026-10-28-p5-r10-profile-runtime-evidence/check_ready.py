"""独立只读核对新来源库与角色；运行开始后不再重复空库断言。"""

# ruff: noqa: E402, T201
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
import psycopg
from sqlalchemy.engine import make_url


def verify():
    private = ROOT / "backend/var/p5-r10-profile-runtime-20261028/runtime-resources.json"
    resources = json.loads(private.read_bytes())
    plan = json.loads((BASE / "environment-plan.json").read_bytes())
    target = make_url(resources["reader_url"]).set(drivername="postgresql")
    if (target.host, target.port, target.database, target.username) != (
        plan["host"],
        plan["port"],
        plan["database"],
        plan["reader"],
    ):
        raise ValueError("只读目标与本批登记不符")
    with psycopg.connect(target.render_as_string(hide_password=False)) as conn:
        identity = conn.execute(
            "SELECT current_database(),current_user,current_setting('transaction_read_only')"
        ).fetchone()
        if identity != (plan["database"], plan["reader"], "on"):
            raise ValueError("reader身份或只读状态不符")
        flags = conn.execute(
            "SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls "
            "FROM pg_roles WHERE rolname=current_user"
        ).fetchone()
        if any(flags):
            raise ValueError("reader权限越界")
        counts = conn.execute(
            "SELECT (SELECT count(*) FROM documents),(SELECT count(*) FROM ingest_jobs),"
            "(SELECT count(*) FROM facts),(SELECT count(*) FROM chunk_embeddings)"
        ).fetchone()
        if any(counts):
            raise ValueError("新库不再为空，先观察原执行而非重跑准备")
        if conn.execute("SELECT has_table_privilege(current_user,'documents','INSERT')").fetchone()[
            0
        ]:
            raise ValueError("reader具有写入权限")
    return {
        "database": plan["database"],
        "reader": plan["reader"],
        "read_only": True,
        "privileged_role_flags": list(flags),
        "documents": counts[0],
        "jobs": counts[1],
        "facts": counts[2],
        "embeddings": counts[3],
        "environment_plan_sha256": hashlib.sha256(
            (BASE / "environment-plan.json").read_bytes()
        ).hexdigest(),
        "engineering_ingestion_started": False,
        "model_calls": 0,
    }


if __name__ == "__main__":
    result = verify()
    path = BASE / "database-ready.json"
    raw = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("既有空库检查结果变化")
    path.write_bytes(raw)
    print("独立reader核对新库为空且无写入权限；不是摄取验收")
