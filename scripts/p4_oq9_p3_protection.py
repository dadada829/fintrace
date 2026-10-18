"""P3 最新 v4 独立只读保护审计；全表行摘要流式采集，不导出正文。"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg
from dotenv import dotenv_values
from psycopg import sql
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.runs.isolation import _SCHEMA_QUERIES
from app.runs.usage import receipt_json
from scripts.p3_build_corpus_manifest import (
    ContainerEvidence,
    canonical_container_content,
    environment_snapshot,
)
from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_public_runtime import registered

RUNTIME = registered("public-v4-complete-source-20261011")
HISTORY = Path("docs/review/2026-10-12-p3-corpus-manifest-evidence/manifest.json")
MAX_ROWS = 2_000_000


def sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def write_new(path: Path, payload: Any) -> None:
    with path.open("x", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)


def digest_rows(hashes: Iterable[str], max_rows: int) -> dict[str, Any]:
    """输入须为 C 排序的行 SHA，保留重复行；同时生成 P3 和既有 P4 摘要。"""
    p3 = hashlib.sha256(b"[")
    p4 = hashlib.sha256()
    count = 0
    previous = ""
    for value in hashes:
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError("invalid_row_digest")
        if value < previous:
            raise ValueError("row_digests_not_sorted")
        count += 1
        if count > max_rows:
            raise ValueError("row_scan_limit_exceeded")
        if count > 1:
            p3.update(b",")
            p4.update(b"\n")
        p3.update(('"' + value + '"').encode())
        p4.update(value.encode())
        previous = value
    p3.update(b"]")
    p4.update(f"\nrows={count}".encode())
    return {"rows": count, "row_content_sha256": p3.hexdigest(), "p4_table_sha256": p4.hexdigest()}


def table_snapshot(
    conn: psycopg.Connection[dict[str, Any]], schema: str, name: str
) -> dict[str, Any]:
    # 数据库内散列及 C 排序；只传回固定长度摘要，不收集数十 GB 的正文和向量。
    statement = sql.SQL(
        "SELECT digest FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')),"
        "'hex') AS digest FROM {} t LIMIT {}) q ORDER BY digest COLLATE \"C\""
    ).format(sql.Identifier(schema, name), sql.Literal(MAX_ROWS + 1))
    with conn.cursor(name="p4_protected_rows") as cursor:
        cursor.itersize = 10000
        cursor.execute(statement)
        return digest_rows((row["digest"] for row in cursor), MAX_ROWS)


def capture_container(key: Path) -> ContainerEvidence:
    helper = "/usr/local/sbin/fintrace-public-container-snapshot"
    result = subprocess.run(
        [
            shutil.which("ssh") or "C:/Windows/System32/OpenSSH/ssh.exe",
            "-i",
            str(key.resolve(strict=True)),
            "-o",
            "BatchMode=yes",
            "-o",
            "IdentitiesOnly=yes",
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            "ConnectTimeout=8",
            "-o",
            "ForwardAgent=no",
            "fintrace-engineer@192.168.100.128",
            "sha256sum " + helper + "; sudo -n " + helper,
        ],
        capture_output=True,
        timeout=30,
        check=True,
    )
    digest, body = result.stdout.split(b"\n", 1)
    if digest.split()[0].decode("ascii") != sha(
        (ROOT / "scripts/p3_public_container_snapshot.sh").read_bytes()
    ):
        raise ValueError("public_container_helper_drift")
    return ContainerEvidence.model_validate_json(body)


def historical_manifest() -> dict[str, Any]:
    raw = (ROOT / HISTORY).read_bytes()
    bindings = json.loads((ROOT / HISTORY.parent / "files.sha256.json").read_bytes())
    if sha(raw) != bindings["manifest.json"]:
        raise ValueError("historical_manifest_bytes_changed")
    result: dict[str, Any] = json.loads(raw)
    if (
        result.get("schema_version") != "p3-corpus-manifest-v1"
        or result["corpus"].get("runtime") != RUNTIME.describe()
        or canonical_sha256(result["corpus"]) != result["corpus_sha256"]
    ):
        raise ValueError("historical_manifest_invalid_or_wrong_runtime")
    return result


def capture_database(dsn: str, container: ContainerEvidence) -> dict[str, Any]:
    RUNTIME.validate(dsn, "reader")
    with psycopg.connect(
        make_url(dsn).set(drivername="postgresql").render_as_string(hide_password=False),
        connect_timeout=10,
        options="-c default_transaction_read_only=on -c statement_timeout=180000",
        row_factory=dict_row,
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        identity = conn.execute(
            "SELECT current_database() AS database,current_user AS role,"
            "current_setting('transaction_read_only') AS readonly,"
            "current_setting('default_transaction_read_only') AS default_readonly,"
            "current_setting('search_path') AS search_path,"
            "current_setting('TimeZone') AS timezone,"
            "current_setting('DateStyle') AS datestyle,"
            "current_setting('extra_float_digits') AS extra_float_digits"
        ).fetchone()
        if identity is None or any(
            identity[field] != expected
            for field, expected in {
                "database": RUNTIME.target[2],
                "role": RUNTIME.reader,
                "readonly": "on",
                "default_readonly": "on",
            }.items()
        ):
            raise ValueError("actual_identity_or_readonly_mismatch")
        flags = conn.execute(
            "SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls,"
            "has_database_privilege(current_user,current_database(),'CREATE') AS database_create "
            "FROM pg_roles WHERE rolname=current_user"
        ).fetchone()
        if flags is None or any(flags.values()):
            raise ValueError("reader_has_administrative_privileges")
        schemas = conn.execute(
            "SELECT nspname AS name,nspacl::text AS acl,"
            "has_schema_privilege(current_user,oid,'CREATE') AS can_create "
            "FROM pg_namespace WHERE nspname !~ '^pg_' AND nspname<>'information_schema' "
            "ORDER BY nspname"
        ).fetchall()
        definitions = {}
        tables = {}
        for schema in schemas:
            name = schema["name"]
            if schema["can_create"]:
                raise ValueError("reader_has_schema_create_permission")
            definitions[name] = [
                [
                    list(row.values())
                    for row in conn.execute(
                        query.replace(":schema", "%(schema)s"), {"schema": name}
                    ).fetchall()
                ]
                for query in _SCHEMA_QUERIES
            ]
            relations = conn.execute(
                "SELECT c.relname AS name,c.relkind::text AS kind,c.relrowsecurity AS rls,"
                "has_table_privilege(current_user,c.oid,'SELECT') AS can_read,"
                "has_table_privilege(current_user,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER') "
                "AS can_write FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname=%s AND c.relkind IN ('r','p','m','f') ORDER BY c.relname",
                (name,),
            ).fetchall()
            for relation in relations:
                if (
                    relation["rls"]
                    or relation["can_write"]
                    or not relation["can_read"]
                    or relation["kind"] == "f"
                ):
                    raise ValueError("relation_not_fully_readable_or_reader_can_write")
                qualified = name + "." + relation["name"]
                tables[qualified] = table_snapshot(conn, name, relation["name"])
                print(f"scanned {qualified}: {tables[qualified]['rows']}", flush=True)
        revisions = [
            row["version_num"]
            for row in conn.execute(
                "SELECT version_num FROM public.alembic_version ORDER BY version_num"
            ).fetchall()
        ]
        if revisions != [RUNTIME.revision]:
            raise ValueError("registered_migration_mismatch")
        dependencies = environment_snapshot(conn, container)
        return {
            "schema_version": "p4-protected-p3-snapshot-v1",
            "runtime": RUNTIME.describe(),
            "identity": identity,
            "role_flags": flags,
            "schemas": schemas,
            "schema_definitions": definitions,
            "schema_sha256": sha(receipt_json(definitions).encode()),
            "tables": tables,
            "migration_revisions": revisions,
            "dependencies": dependencies,
            "dependency_sha256": sha(receipt_json(dependencies).encode()),
            "container": canonical_container_content(container),
            "max_rows_per_table": MAX_ROWS,
        }


def compare_history(current: dict[str, Any], history: dict[str, Any]) -> dict[str, Any]:
    frozen = history["corpus"]
    changes = []
    for name, expected in frozen["tables"].items():
        actual = current["tables"].get("public." + name)
        if actual is None or {key: actual[key] for key in expected} != expected:
            changes.append("public." + name)
    dependency_changes = [
        name
        for name, expected in frozen["environment"].items()
        if current["dependencies"].get(name) != expected
    ]
    return {
        "historical_tables": len(frozen["tables"]),
        "table_changes": changes,
        "historical_dependency_groups": len(frozen["environment"]),
        "dependency_changes": dependency_changes,
        "passed": not changes and not dependency_changes,
        "historical_full_schema_and_control_table_baseline_available": False,
    }


def collect(out: Path, key: Path, compare: Path | None) -> int:
    history = historical_manifest()
    dsn = dotenv_values(ROOT / RUNTIME.private_directory / "runtime.env").get(
        "FINTRACE_P3_READ_DATABASE_URL"
    )
    if not dsn:
        raise ValueError("registered_reader_credentials_missing")
    RUNTIME.validate(dsn, "reader")
    previous = None
    if compare is not None:
        before = json.loads((compare / "manifest.json").read_bytes())
        raw = (compare / "snapshot.json").read_bytes()
        if before["snapshot_sha256"] != sha(raw):
            raise ValueError("before_snapshot_bytes_changed")
        previous = json.loads(raw)
        if previous["runtime"] != RUNTIME.describe():
            raise ValueError("before_snapshot_wrong_runtime")
    out.mkdir(parents=True, exist_ok=False)
    current = capture_database(dsn, capture_container(key))
    write_new(out / "snapshot.json", current)
    historic_result = compare_history(current, history)
    equal = current == previous if previous is not None else None
    result = {
        "schema_version": "p4-protected-p3-manifest-v1",
        "captured_at_utc": datetime.now(UTC).isoformat(),
        "runtime": RUNTIME.name,
        "snapshot_sha256": sha((out / "snapshot.json").read_bytes()),
        "audit_source_sha256": sha(Path(__file__).read_bytes()),
        "historical_manifest": HISTORY.as_posix(),
        "historical_manifest_sha256": sha((ROOT / HISTORY).read_bytes()),
        "historical_comparison": historic_result,
        "before_snapshot_sha256": sha((compare / "snapshot.json").read_bytes())
        if compare is not None
        else None,
        "before_after_equal": equal,
        "model_api_calls": 0,
        "private_holdout_read": False,
        "full_p4_isolation_gate_closed": False,
        "passed": historic_result["passed"] and equal is not False,
    }
    write_new(out / "manifest.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--ssh-key", type=Path, required=True, help="仅供工程账号的公开元数据助手使用"
    )
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()
    try:
        status = collect(args.out, args.ssh_key, args.compare)
    except (psycopg.Error, subprocess.SubprocessError, OSError, ValueError, KeyError) as exc:
        # 失败仅给类型；不把驱动、SSH stderr 或凭据放入公共日志。
        print(json.dumps({"status": "failed", "error_type": type(exc).__name__}))
        status = 1
    raise SystemExit(status)
