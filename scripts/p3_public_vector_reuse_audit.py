"""独立回读新旧公开库，逐条核验全部复用向量的来源、原文与存储摘要。"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from dotenv import dotenv_values
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from scripts.p3_public_corpus import RUNTIME, runtime_dsn
from scripts.p3_public_runtime import registered
from scripts.p3_public_vector_reuse import validate_pair
from scripts.p3_split_gold import write_new


def matches(mapping: dict[str, Any], old: dict[str, Any], new: dict[str, Any], model: str) -> bool:
    return bool(
        old["id"] == mapping["old_chunk_id"]
        and new["id"] == mapping["new_chunk_id"]
        and old["file_hash"] == new["file_hash"] == mapping["source_sha256"]
        and old["text_sha256"] == new["text_sha256"] == mapping["exact_utf8_input_sha256"]
        and old["vector_sha256"] == new["vector_sha256"] == mapping["stored_vector_sha256"]
        and old["model"] == new["model"] == model
        and old["dimension"] == new["dimension"] == 1024
    )


def read_rows(conn: Any, ids: list[str]) -> dict[str, dict[str, Any]]:
    rows = conn.execute(
        "SELECT c.chunk_id::text AS id,d.file_hash,e.model,"
        "vector_dims(e.embedding) AS dimension,"
        "encode(sha256(convert_to(c.text,'UTF8')),'hex') AS text_sha256,"
        "encode(sha256(convert_to(e.embedding::text,'UTF8')),'hex') AS vector_sha256 "
        "FROM chunks c JOIN documents d USING(doc_id) JOIN chunk_embeddings e USING(chunk_id) "
        "WHERE c.chunk_id=ANY(%s::uuid[])",
        (ids,),
    ).fetchall()
    return {r["id"]: r for r in rows}


def audit(reuse: Path, output: Path) -> dict[str, Any]:
    legacy = registered(os.environ.get("FINTRACE_P3_VECTOR_SOURCE_RUNTIME", "legacy-v1"))
    validate_pair(legacy.name, RUNTIME.name)
    receipt = json.loads((reuse / "reuse.json").read_bytes())
    if (
        receipt["target_runtime"] != RUNTIME.describe()
        or receipt.get("source_runtime", registered("legacy-v1").describe()) != legacy.describe()
    ):
        raise ValueError("vector_audit_receipt_source_or_target_mismatch")
    mappings = json.loads((reuse / "mappings.json").read_bytes())
    if len(mappings) != receipt["reused_vectors"] or len(
        {m["new_chunk_id"] for m in mappings}
    ) != len(mappings):
        raise ValueError("vector_reuse_mapping_count_or_uniqueness_invalid")
    model = json.loads((reuse / "compatibility.json").read_bytes())["descriptor"]["model"]
    old_dsn = dotenv_values(ROOT / legacy.private_directory / "runtime.env")[
        "FINTRACE_P3_READ_DATABASE_URL"
    ]
    if not old_dsn:
        raise ValueError("vector_audit_legacy_credentials_missing")
    legacy.validate(old_dsn, "reader")
    urls = [make_url(u).set(drivername="postgresql") for u in (old_dsn, runtime_dsn("reader"))]
    checked = 0
    with (
        psycopg.connect(
            urls[0].render_as_string(hide_password=False), row_factory=dict_row, connect_timeout=10
        ) as old,
        psycopg.connect(
            urls[1].render_as_string(hide_password=False), row_factory=dict_row, connect_timeout=10
        ) as new,
    ):
        for conn, role, database in (
            (old, legacy.reader, legacy.target[2]),
            (new, RUNTIME.reader, RUNTIME.target[2]),
        ):
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            row = conn.execute(
                "SELECT current_database() AS database,current_user AS role,"
                "current_setting('transaction_read_only') AS readonly"
            ).fetchone()
            if row != {"database": database, "role": role, "readonly": "on"}:
                raise ValueError("vector_audit_registered_reader_identity_mismatch")
        for start in range(0, len(mappings), 1024):
            batch = mappings[start : start + 1024]
            old_rows = read_rows(old, [m["old_chunk_id"] for m in batch])
            new_rows = read_rows(new, [m["new_chunk_id"] for m in batch])
            for m in batch:
                if m["old_chunk_id"] not in old_rows or m["new_chunk_id"] not in new_rows:
                    raise ValueError("vector_audit_source_or_target_row_missing")
                if not matches(m, old_rows[m["old_chunk_id"]], new_rows[m["new_chunk_id"]], model):
                    raise ValueError("vector_audit_actual_source_text_or_value_mismatch")
                checked += 1
    result = {
        "status": "public_vector_reuse_independently_verified",
        "verified_vectors": checked,
        "expected_vectors": receipt["reused_vectors"],
        "failed_vectors": 0,
        "reads": [list(legacy.target), list(RUNTIME.target)],
        "private_holdout_read": False,
        "model_api_calls": 0,
        "formal_acceptance": False,
    }
    write_new(output, result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = audit(args.reuse, args.output)
    except Exception as exc:  # noqa: BLE001 — 驱动异常仅回显类型。
        print(json.dumps({"status": "vector_reuse_audit_failed", "error_type": type(exc).__name__}))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
