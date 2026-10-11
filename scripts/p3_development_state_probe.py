"""隔离 schema 集成测试前后核验开发库；只读哈希，不回传业务正文或凭证。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

from app.config.settings import EnvSettings
from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_split_gold import write_new


def snapshot() -> dict[str, Any]:
    url = make_url(EnvSettings().database_url)
    target = (url.host, url.port, url.database)
    if target != ("192.168.100.128", 5432, "postgres") or url.username != "postgres":
        raise ValueError("development_probe_target_not_registered")
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False), connect_timeout=10
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        if conn.execute(
            "SELECT current_database(),current_user,current_setting('transaction_read_only')"
        ).fetchone() != ("postgres", "postgres", "on"):
            raise ValueError("development_probe_reader_transaction_invalid")
        names = conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"
        ).fetchall()
        tables = {}
        for (name,) in names:
            with conn.cursor(name="state_" + name) as cursor:
                cursor.itersize = 10_000
                cursor.execute(
                    sql.SQL(
                        "SELECT encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')),'hex') "
                        "FROM public.{} t"
                    ).format(sql.Identifier(name))
                )
                hashes = sorted(row[0] for row in cursor)
            tables[name] = {"rows": len(hashes), "row_content_sha256": canonical_sha256(hashes)}
        indices = conn.execute(
            "SELECT tablename,indexname,indexdef FROM pg_indexes "
            "WHERE schemaname='public' ORDER BY tablename,indexname"
        ).fetchall()
        columns = conn.execute(
            "SELECT table_name,column_name,data_type,udt_name,is_nullable,column_default,"
            "is_generated,generation_expression FROM information_schema.columns "
            "WHERE table_schema='public' ORDER BY table_name,ordinal_position"
        ).fetchall()
        functions = conn.execute(
            "SELECT pg_get_functiondef(p.oid) FROM pg_proc p "
            "JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='fts' ORDER BY p.oid"
        ).fetchall()
        leftovers = conn.execute(
            "SELECT nspname FROM pg_namespace WHERE nspname LIKE 'p1_jobs_%' "
            "OR nspname LIKE 'p3_dedup_%' ORDER BY nspname"
        ).fetchall()
    result = {
        "target": list(target),
        "transaction_readonly": True,
        "tables": tables,
        "schema_definition_sha256": canonical_sha256([columns, indices, functions]),
        "test_schema_leftovers": [r[0] for r in leftovers],
        "private_holdout_read": False,
    }
    result["state_sha256"] = canonical_sha256(result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = snapshot()
        write_new(args.output, result)
    except Exception as exc:  # noqa: BLE001 — 驱动异常可能含凭证，仅回显类型。
        print(json.dumps({"status": "development_probe_failed", "error_type": type(exc).__name__}))
        return 1
    print(json.dumps({"state_sha256": result["state_sha256"], "tables": len(result["tables"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
