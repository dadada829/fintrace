"""检查已登记公开 P3 的独立只读入口；仅身份/权限元数据，不读取评测正文。"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg
from dotenv import dotenv_values
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from scripts.p3_public_runtime import REGISTRATIONS, PublicRuntime


def probe(registration: PublicRuntime) -> dict[str, Any]:
    path = ROOT / registration.private_directory / "runtime.env"
    result: dict[str, Any] = {
        "registration": registration.name,
        "configuration": path.relative_to(ROOT).as_posix(),
        "status": "failed",
    }
    if not path.is_file():
        return {**result, "reason": "configuration_missing"}
    dsn = dotenv_values(path).get("FINTRACE_P3_READ_DATABASE_URL")
    if not dsn:
        return {**result, "reason": "readonly_credentials_missing"}
    try:
        registration.validate(dsn, "reader")
    except ValueError:
        return {**result, "reason": "registered_target_or_reader_mismatch"}
    try:
        with psycopg.connect(
            make_url(dsn).set(drivername="postgresql").render_as_string(hide_password=False),
            connect_timeout=5,
            options="-c default_transaction_read_only=on -c statement_timeout=10000",
            row_factory=dict_row,
        ) as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            identity = conn.execute(
                "SELECT current_database() AS database,current_user AS role,"
                "current_setting('transaction_read_only') AS transaction_read_only"
            ).fetchone()
            flags = conn.execute(
                "SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls "
                "FROM pg_roles WHERE rolname=current_user"
            ).fetchone()
            privileges = conn.execute(
                "SELECT has_schema_privilege(current_user,'public','CREATE') AS schema_create,"
                "has_database_privilege(current_user,current_database(),'CREATE') "
                "AS database_create"
            ).fetchone()
            revisions = [
                row["version_num"]
                for row in conn.execute(
                    "SELECT version_num FROM public.alembic_version ORDER BY version_num"
                ).fetchall()
            ]
            tables = conn.execute(
                "SELECT c.relname AS name,c.relrowsecurity AS rls,"
                "has_table_privilege(current_user,c.oid,'SELECT') AS can_read,"
                "has_table_privilege(current_user,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER') "
                "AS can_write FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname='public' AND c.relkind IN ('r','p','m') ORDER BY c.relname"
            ).fetchall()
    except (psycopg.Error, OSError) as exc:
        # 驱动异常可能包含连接细节；只保存类型与 SQLSTATE，不保存异常字符串。
        return {
            **result,
            "reason": "connection_or_metadata_query_failed",
            "error_type": type(exc).__name__,
            "sqlstate": getattr(exc, "sqlstate", None),
        }
    result.update(identity=identity, role_flags=flags, privileges=privileges, tables=tables)
    result["migration_revisions"] = revisions
    checks = {
        "actual_identity": identity
        == {
            "database": registration.target[2],
            "role": registration.reader,
            "transaction_read_only": "on",
        },
        "unprivileged_role": flags is not None and not any(flags.values()),
        "no_create_permission": privileges is not None and not any(privileges.values()),
        "registered_migration": revisions == [registration.revision],
        "all_public_tables_readable": bool(tables) and all(row["can_read"] for row in tables),
        "no_public_table_write_permission": bool(tables)
        and not any(row["can_write"] for row in tables),
        "no_rls_hiding_rows": bool(tables) and not any(row["rls"] for row in tables),
    }
    result["checks"] = checks
    result["status"] = "passed" if all(checks.values()) else "failed"
    return result


def main(out: Path) -> int:
    # 先独占输出，复跑不会覆盖历史，也不会在发现文件已存在前访问数据库。
    with out.open("x", encoding="utf-8") as handle:
        results = [probe(registration) for registration in REGISTRATIONS.values()]
        report = {
            "schema_version": "p4-registered-p3-readonly-probe-v1",
            "captured_at_utc": datetime.now(UTC).isoformat(),
            "scope": "registered public P3 identity and permission metadata only",
            "results": results,
            "passed": sum(result["status"] == "passed" for result in results),
            "total": len(results),
            "p3_content_fingerprints_verified": False,
            "private_holdout_accessed": False,
            "p4_retrieval_enabled": False,
        }
        json.dump(report, handle, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(main(args.out))
