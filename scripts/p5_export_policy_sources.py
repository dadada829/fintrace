"""只读回查公开副本的 R12 完整段落与真实 chunk，保存后续离线接线依据。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import psycopg
from dotenv import dotenv_values
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from app.diligence.contracts import NarrativeSource
from scripts import p5_prepare_policy_numbers as readiness
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_assisted_direction_review import frozen_files, sha

OUT = readiness.BASE / "r12-source-readback-v1"


def export():
    readiness_sha = frozen_files(readiness.OUT)
    payloads = readiness.build_payloads()
    for name, raw in payloads.items():
        if (readiness.OUT / name).read_bytes() != raw:
            raise ValueError("R12 准入准备材料已变化")
    records = json.loads(payloads["cases.json"])
    results = []
    for case in records:
        folder = readiness.BASE / "sources" / case["source_id"]
        copied = json.loads((folder / "copy.json").read_bytes())
        binding = json.loads((folder / "reader-binding.json").read_bytes())
        if (
            copied["doc_id"] != case["doc_id"]
            or copied["source_document"] != case["source_id"]
            or copied["source_sha256"] != case["file_sha256"]
            or not copied["copy_matches"]
        ):
            raise ValueError("公开只读副本与既有 R12 原件不符")
        credentials = (ROOT / copied["credentials_file"]).resolve(strict=True)
        if not credentials.is_relative_to((ROOT / "backend/var/p4-reader").resolve()):
            raise ValueError("公开副本凭证路径超出已登记范围")
        url = make_url(dotenv_values(credentials)["FINTRACE_RUNS_RETRIEVAL_DATABASE_URL"])
        with psycopg.connect(
            url.set(drivername="postgresql").render_as_string(hide_password=False),
            row_factory=dict_row,
            connect_timeout=5,
            options="-c default_transaction_read_only=on -c statement_timeout=10000",
        ) as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            identity = conn.execute(
                "SELECT current_database() AS db,current_user AS role,"
                "current_setting('transaction_read_only') AS readonly"
            ).fetchone()
            if identity != {
                "db": binding["database"],
                "role": binding["role"],
                "readonly": "on",
            }:
                raise ValueError("公开副本只读身份不符")
            block = conn.execute(
                "SELECT text,source_anchor FROM blocks WHERE doc_id=%s AND block_id=%s",
                (case["doc_id"], case["block_id"]),
            ).fetchone()
            if (
                not block
                or sha(block["text"].encode()) != case["block_sha256"]
                or block["source_anchor"] != case["source_anchor"]
            ):
                raise ValueError("公开副本完整段落与已复核原文不符")
            chunks = conn.execute(
                "SELECT chunk_id,text FROM chunks WHERE doc_id=%s AND chunk_type='text' "
                "AND min_block_order<=%s AND max_block_order>=%s ORDER BY chunk_id LIMIT 20",
                (case["doc_id"], case["block_ordinal"], case["block_ordinal"]),
            ).fetchall()
            containing = [c for c in chunks if block["text"] in c["text"]]
            if not containing:
                raise ValueError("没有包含完整 R12 段落的真实 chunk，禁止截短或伪造身份")
            chunk = containing[0]
        source = NarrativeSource(
            doc_id=case["doc_id"],
            file_sha256=case["file_sha256"],
            chunk_id=chunk["chunk_id"],
            block_ids=(case["block_id"],),
            start=0,
            end=len(block["text"]),
            raw_text=block["text"],
            raw_sha256=case["block_sha256"],
            source_anchor=case["source_anchor"],
        )
        results.append(
            {
                "case_id": case["case_id"],
                "source_id": case["source_id"],
                "source": source.model_dump(mode="json"),
                "chunk_text": chunk["text"],
                "chunk_sha256": sha(chunk["text"].encode()),
                "quote_start_in_chunk": chunk["text"].index(block["text"]),
                "transaction_read_only": True,
            }
        )
    raw = json_bytes(results)
    write_new(OUT / "sources.json", raw)
    manifest = {
        "schema_version": "p5-r12-public-readback-v1",
        "date_local": "2026-10-19",
        "readiness_manifest_sha256": readiness_sha,
        "sources_read_back": len(results),
        "source_database_writes": 0,
        "model_send_attempts": 0,
        "files": {"sources.json": sha(raw)},
    }
    write_new(OUT / "manifest.json", json_bytes(manifest))
    return {k: v for k, v in manifest.items() if k != "files"}


if __name__ == "__main__":
    print(json.dumps(export(), ensure_ascii=True))
