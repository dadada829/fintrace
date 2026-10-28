"""负责人通过独立只读reader回查32原件与实际身份，不复跑摄取。"""

# ruff: noqa: E402, T201
import gzip
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
ORIGINAL = ROOT / "docs/review/2026-10-28-p5-r10-profile-runtime-evidence"
sys.path[:0] = [str(BASE), str(ROOT / "backend")]

import ownership_parser
import psycopg
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url


def load(path):
    return json.loads(path.read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check_record(expected, result, stored):
    raw = gzip.decompress((ROOT / expected["archive"]).read_bytes())
    if (
        result["key"] != expected["key"]
        or result["sha256"] != expected["sha256"]
        or result["original_format"] != expected["format"]
        or str(stored["job_id"]) != result["job_id"]
        or str(stored["doc_id"]) != result["doc_id"]
        or stored["job_hash"] != expected["sha256"]
        or stored["doc_hash"] != expected["sha256"]
        or sha(bytes(stored["source_data"])) != expected["sha256"]
        or sha(raw) != expected["sha256"]
        or stored["byte_size"] != len(raw)
        or expected["bytes"] != len(raw)
        or result["original_bytes"] != len(raw)
        or stored["status"] != "succeeded"
        or stored["embed_requested"]
        or stored["source_kind"] != result["source_kind"]
        or result["financial_document_ref_compatible"] != (stored["source_kind"] != "unknown")
        or (expected["format"] == "xml" and stored["source_kind"] != "unknown")
    ):
        raise ValueError("原件字节、真实作业／文档、类型或费用范围不符")
    return {
        **result,
        "owner_reader_original_bytes_verified": True,
        "stored_job_attempt": stored["attempt"],
    }


def verify():
    plan = load(ORIGINAL / "source-plan.json")
    environment = load(ORIGINAL / "environment-plan.json")
    engine_root = Path(plan["execution_root"])
    artifact = engine_root / ORIGINAL.relative_to(ROOT) / "artifacts/runtime-result-v3.json"
    execution_path = engine_root / "backend/var/p5-r10-profile-runtime-20261028/execution-v3.json"
    result, execution = load(artifact), load(execution_path)
    if (
        result["actor"]["sid"] != plan["engineering_sid"]
        or execution["sid"] != plan["engineering_sid"]
        or execution["exit_code"] != 0
        or result["database"] != environment["database"]
        or result["plan_sha256"] != sha((ORIGINAL / "source-plan.json").read_bytes())
        or result["source_count"] != len(plan["sources"])
        or len({row["job_id"] for row in result["sources"]}) != len(plan["sources"])
        or {row["key"] for row in result["sources"]} != {row["key"] for row in plan["sources"]}
        or result["xml_parser_version"] != ownership_parser.VERSION
        or result["xml_parser_sha256"] != sha((BASE / "ownership_parser.py").read_bytes())
    ):
        raise ValueError("工程回执、原计划或成功分母不符")
    resources = load(ROOT / "backend/var/p5-r10-profile-runtime-20261028/runtime-resources.json")
    target = make_url(resources["reader_url"]).set(drivername="postgresql")
    if (target.host, target.port, target.database, target.username) != (
        environment["host"],
        environment["port"],
        environment["database"],
        environment["reader"],
    ):
        raise ValueError("独立reader不属于本批资源")
    with psycopg.connect(
        target.render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
        options="-c statement_timeout=30000",
    ) as connection:
        connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        identity = connection.execute(
            "SELECT current_database() AS db,current_user AS role,"
            "current_setting('transaction_read_only') AS read_only"
        ).fetchone()
        if identity != {
            "db": environment["database"],
            "role": environment["reader"],
            "read_only": "on",
        }:
            raise ValueError("实际reader身份或只读事务不符")
        flags = connection.execute(
            "SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls "
            "FROM pg_roles WHERE rolname=current_user"
        ).fetchone()
        if any(flags.values()):
            raise ValueError("reader有管理特权")
        if connection.execute(
            "SELECT has_table_privilege(current_user,'documents','INSERT') AS allowed"
        ).fetchone()["allowed"]:
            raise ValueError("reader具备写权限")
        rows = connection.execute(
            "SELECT j.job_id,j.doc_id,j.file_hash AS job_hash,j.source_data,j.status,"
            "j.attempt,j.embed_requested,d.file_hash AS doc_hash,d.byte_size,d.source_kind "
            "FROM ingest_jobs j JOIN documents d ON d.doc_id=j.doc_id"
        ).fetchall()
        stored = {str(row["job_id"]): row for row in rows}
        if len(stored) != len(plan["sources"]):
            raise ValueError("存在缺失或额外原生作业")
        actual = {row["key"]: row for row in result["sources"]}
        records = [
            check_record(row, actual[row["key"]], stored[actual[row["key"]]["job_id"]])
            for row in plan["sources"]
        ]
        xml_block_count = 0
        for expected, record in zip(plan["sources"], records, strict=True):
            if expected["format"] != "xml":
                continue
            raw = gzip.decompress((ROOT / expected["archive"]).read_bytes())
            fields = ownership_parser.fields(raw, ownership_parser.CIKS[expected["ticker"]])
            blocks = connection.execute(
                "SELECT text,source_anchor FROM blocks WHERE doc_id=%s ORDER BY order_index",
                (record["doc_id"],),
            ).fetchall()
            expected_blocks = [
                {
                    "text": field["path"] + " = " + json.dumps(field["value"], ensure_ascii=False),
                    "source_anchor": "xml:" + field["path"],
                }
                for field in fields
            ]
            if blocks != expected_blocks:
                raise ValueError("XML原值、路径或真实落库块不符")
            record["xml_field_blocks_verified"] = len(blocks)
            xml_block_count += len(blocks)
        unattached = connection.execute(
            "SELECT job_id,file_hash,source_data,status,attempt,embed_requested "
            "FROM ingest_jobs WHERE doc_id IS NULL"
        ).fetchall()
        failed_checkpoint = load(
            engine_root / "backend/var/p5-r10-profile-runtime-20261028/job-018.json"
        )
        failed_expected = plan["sources"][18]
        if (
            len(unattached) != 1
            or str(unattached[0]["job_id"]) != failed_checkpoint["job_id"]
            or unattached[0]["status"] != "failed"
            or unattached[0]["file_hash"] != failed_expected["sha256"]
            or sha(bytes(unattached[0]["source_data"])) != failed_expected["sha256"]
            or unattached[0]["embed_requested"]
        ):
            raise ValueError("保留的原XML失败作业与已诊断记录不符")
        failed_jobs = [
            {
                "job_id": str(unattached[0]["job_id"]),
                "status": "failed",
                "sha256": unattached[0]["file_hash"],
                "attempt": unattached[0]["attempt"],
                "original_bytes_verified": True,
                "superseded_by_job_id": actual[failed_expected["key"]]["job_id"],
            }
        ]
        counts = connection.execute(
            "SELECT (SELECT count(*) FROM documents) AS documents,"
            '(SELECT count(*) FROM ingest_jobs) AS jobs,(SELECT count(*) FROM "tables") AS tables,'
            "(SELECT count(*) FROM table_cells) AS cells,(SELECT count(*) FROM blocks) AS blocks,"
            "(SELECT count(*) FROM chunks) AS chunks,(SELECT count(*) FROM facts) AS facts,"
            "(SELECT count(*) FROM chunk_embeddings) AS embeddings"
        ).fetchone()
        if (
            counts["facts"]
            or counts["embeddings"]
            or counts["documents"] != len(records)
            or counts["jobs"] != len(records) + len(failed_jobs)
        ):
            raise ValueError("来源登记产生意外事实／向量或文档分母不符")
    return {
        "identity": identity,
        "privileged_role_flags": flags,
        "counts": counts,
        "source_kind_counts": dict(Counter(row["source_kind"] for row in records)),
        "original_format_counts": dict(Counter(row["original_format"] for row in records)),
        "sources": records,
        "xml_field_blocks_verified": xml_block_count,
        "preserved_failed_jobs": failed_jobs,
        "original_bytes_verified": sum(row["original_bytes"] for row in records),
        "runtime_receipt_sha256": sha(artifact.read_bytes()),
        "execution_receipt_sha256": sha(execution_path.read_bytes()),
        "new_human_decisions": 0,
        "model_calls": 0,
        "full_profile_receipt_issued": False,
    }


if __name__ == "__main__":
    value = verify()
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    output = BASE / "reader-verification.json"
    if output.exists():
        if output.read_bytes() != raw:
            raise ValueError("实时回读与封存结果不同，先核对变化")
    else:
        with output.open("xb") as stream:
            stream.write(raw)
    print(json.dumps({k: v for k, v in value.items() if k != "sources"}, ensure_ascii=False))
