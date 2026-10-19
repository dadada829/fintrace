"""从登记只读副本回查已复核现金源格、真实行片和现金范围锚点。"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import psycopg
from dotenv import dotenv_values
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from app.diligence.contracts import NarrativeSource
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p5_admit_reviewed_audits import sha
from scripts.p5_development_data import json_bytes, write_new

BASE = ROOT / "docs/review/2026-10-18-p5-development-expansion"
PACKET = ROOT / "docs/evaluation/p5/development-expansion-v3"
OUT = BASE / "cash-source-binding-v1"


def export_source(key, cases, source):
    verified_bytes(source)
    folder = (
        ROOT / "docs/review/2026-10-17-p4-reader-wiring/copy"
        if key == "aapl-2025"
        else BASE / "sources" / key
    )
    copied = json.loads((folder / "copy.json").read_bytes())
    binding = json.loads((folder / "reader-binding.json").read_bytes())
    if copied["source_sha256"] != source.document.source_sha256:
        raise ValueError("副本与公开原件摘要不同")
    private = (ROOT / copied["credentials_file"]).resolve(strict=True)
    if not private.is_relative_to((ROOT / "backend/var/p4-reader").resolve()):
        raise ValueError("凭证路径越界")
    url = make_url(dotenv_values(private)["FINTRACE_RUNS_RETRIEVAL_DATABASE_URL"])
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
        if identity != {"db": binding["database"], "role": binding["role"], "readonly": "on"}:
            raise ValueError("只读副本身份不符")
        doc = conn.execute(
            "SELECT file_hash FROM documents WHERE doc_id=%s", (copied["doc_id"],)
        ).fetchone()
        if doc is None or doc["file_hash"] != copied["source_sha256"]:
            raise ValueError("副本文档身份不符")
        tables = {v["cell"]["table_id"] for c in cases for v in c["values"].values()}
        if len(tables) != 1:
            raise ValueError("本批每份来源须为同一现金流量表")
        table_id = next(iter(tables))
        table = conn.execute(
            "SELECT ordinal,title,unit,scale,currency FROM tables WHERE table_id=%s AND doc_id=%s",
            (table_id, copied["doc_id"]),
        ).fetchone()
        blocks = conn.execute(
            "SELECT block_id,text,source_anchor FROM blocks "
            "WHERE doc_id=%s AND source_table_ordinal=%s",
            (copied["doc_id"], table["ordinal"]),
        ).fetchall()
        if len(blocks) != 1:
            raise ValueError("现金表正文块不唯一")
        block = blocks[0]
        rows = conn.execute(
            "SELECT c.cell_id,c.row_idx,c.col_idx,c.raw_text,c.value_num,c.header_path,"
            "k.chunk_id,k.text AS chunk_text,k.table_id AS chunk_table,k.row_idx AS chunk_row "
            "FROM table_cells c JOIN chunks k ON k.table_id=c.table_id AND k.row_idx=c.row_idx "
            "AND k.doc_id=%s AND k.chunk_type='row' WHERE c.table_id=%s "
            "ORDER BY c.row_idx,c.col_idx",
            (copied["doc_id"], table_id),
        ).fetchall()
        cells = {}
        for row in rows:
            cell_id = str(row["cell_id"])
            if cell_id in cells:
                raise ValueError("源格行片映射不唯一")
            cells[cell_id] = row
        selected = {}
        for case in cases:
            for item in case["values"].values():
                expected = item["cell"]
                actual = cells[expected["cell_id"]]
                if (
                    actual["row_idx"],
                    actual["col_idx"],
                    actual["raw_text"],
                    str(actual["value_num"]),
                    actual["header_path"],
                ) != (
                    expected["row_idx"],
                    expected["col_idx"],
                    expected["raw_text"],
                    expected["value_num"],
                    expected["header_path"],
                ) or (table["ordinal"], table["unit"], table["scale"], table["currency"]) != (
                    expected["ordinal"],
                    "million",
                    1000000,
                    "USD",
                ):
                    raise ValueError("实际现金源格与用户复核材料不符")
                selected[expected["cell_id"]] = {
                    "cell_id": expected["cell_id"],
                    "table_id": table_id,
                    "row": actual["row_idx"],
                    "col": actual["col_idx"],
                    "raw_text": actual["raw_text"],
                    "chunk_id": str(actual["chunk_id"]),
                    "chunk_text": actual["chunk_text"],
                    "chunk_sha256": sha(actual["chunk_text"].encode()),
                }
        # 只引用真实范围行标签作为定位锚点；完整性命题由实际复核记录及完整表格摘要支持。
        # 不用缩短金额引文来替代财务数字绑定，金额始终保留在各合格源格中。
        label = " ".join(cases[0]["values"]["closing"]["label"].split()).strip(" $")
        closing = selected[cases[0]["values"]["closing"]["cell"]["cell_id"]]
        match = re.search(r"\s+".join(re.escape(s) for s in label.split()), closing["chunk_text"])
        if match is None:
            raise ValueError("原表实际行片未包含已复核现金范围行标签")
        quote = match.group()
        if quote not in closing["chunk_text"]:
            raise ValueError("现金范围标签未绑定实际行片")
        narrative = NarrativeSource(
            doc_id=copied["doc_id"],
            file_sha256=copied["source_sha256"],
            chunk_id=closing["chunk_id"],
            block_ids=(block["block_id"],),
            start=match.start(),
            end=match.end(),
            raw_text=quote,
            raw_sha256=sha(quote.encode()),
            source_anchor=block["source_anchor"],
        )
    return {
        "source_id": key,
        "doc_id": copied["doc_id"],
        "file_sha256": copied["source_sha256"],
        "table_id": table_id,
        "table_ordinal": table["ordinal"],
        "table_block": {
            "block_id": str(block["block_id"]),
            "text": block["text"],
            "source_anchor": block["source_anchor"],
        },
        "statement_cells": json.loads(json.dumps(rows, default=str)),
        "statement_cells_sha256": sha(json_bytes(json.loads(json.dumps(rows, default=str)))),
        "scope_anchor_offset_basis": "actual_row_chunk_text",
        "scope_anchor": narrative.model_dump(mode="json"),
        "cells": selected,
        "review_record_sha256": sha((PACKET / "reviews/round-006/review.json").read_bytes()),
        "source_binding_only": True,
        "model_send_attempts": 0,
    }


def build():
    cases = json.loads((PACKET / "batches/r05-cash-v1/cases.json").read_bytes())
    sources, _ = inventory()
    public = {s.document.source_sha256: s for s in sources}
    records = []
    for key in dict.fromkeys(c["source_id"] for c in cases):
        selected = [c for c in cases if c["source_id"] == key]
        record = export_source(key, selected, public[selected[0]["source_sha256"]])
        write_new(OUT / f"{key}.json", json_bytes(record))
        records.append(record)
    result = {
        "verified_source_documents": len(records),
        "verified_cells_with_actual_row_chunks": sum(len(r["cells"]) for r in records),
        "model_send_attempts": 0,
        "files": {
            f"{r['source_id']}.json": sha((OUT / f"{r['source_id']}.json").read_bytes())
            for r in records
        },
    }
    write_new(OUT / "manifest.json", json_bytes(result))
    return {k: v for k, v in result.items() if k != "files"}


if __name__ == "__main__":
    try:
        result = build()
    except psycopg.Error:
        raise SystemExit("已登记只读副本连接或查询失败；未回显连接凭证") from None
    sys.stdout.write(json.dumps(result) + "\n")
