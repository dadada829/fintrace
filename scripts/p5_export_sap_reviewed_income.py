"""只读绑定已签收SAP损益源格；保留实际other分类与成本负号。"""

import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
import psycopg
from psycopg.rows import dict_row

from app.diligence.contracts import CellSource
from scripts.p5_probe_sap_signed_fact_readiness import reviewed_cases
from scripts.p5_register_lottery_fy2023_source import helper
from scripts.p5_register_sap_subtotal_sources import save

BASE = ROOT / "docs/review/2026-10-29-p5-r04-sign-contract-evidence"
RUNTIME = ROOT / "docs/review/2026-10-29-p5-sap-r01-runtime-evidence"


def export_source(key, cases):
    record = json.loads((RUNTIME / key / "ingestion.json").read_bytes())
    binding = json.loads((RUNTIME / key / "reader-binding.json").read_bytes())
    helpers = helper()
    helpers.PRIVATE = ROOT / "backend/var/p5-sap-r01-20261029" / key
    expected = {(c["row"], c["col"]): c for case in cases for c in case["cells"]}
    ordinals = {c["table_ordinal"] for c in expected.values()}
    if len(expected) != 9 or len(ordinals) != 1:
        raise ValueError("每份原件必须唯一损益表及9个源格")
    with psycopg.connect(
        helpers.reader_url().set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        options="-c default_transaction_read_only=on -c statement_timeout=30000",
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        identity = conn.execute(
            "SELECT current_database() AS db,current_user AS role,"
            "current_setting('transaction_read_only') AS readonly"
        ).fetchone()
        if identity != {"db": binding["database"], "role": binding["role"], "readonly": "on"}:
            raise ValueError("实际只读来源身份不符")
        doc = conn.execute(
            "SELECT file_hash,byte_size FROM documents WHERE doc_id=%s", (record["doc_id"],)
        ).fetchone()
        if doc != {"file_hash": record["source_sha256"], "byte_size": record["retained_bytes"]}:
            raise ValueError("实际原件身份不同")
        table = conn.execute(
            "SELECT table_id,ordinal,unit,scale,currency,statement_kind,extractor FROM tables "
            "WHERE doc_id=%s AND ordinal=%s",
            (record["doc_id"], next(iter(ordinals))),
        ).fetchone()
        if (table["unit"], table["scale"], table["currency"]) != ("million", 1000000, "EUR"):
            raise ValueError("损益源表单位、倍率或币种不符")
        rows = conn.execute(
            "SELECT cell_id,row_idx,col_idx,raw_text,norm_text,value_num,header_path "
            "FROM table_cells "
            "WHERE table_id=%s ORDER BY row_idx,col_idx",
            (table["table_id"],),
        ).fetchall()
        selected = []
        for row in rows:
            prepared = expected.get((row["row_idx"], row["col_idx"]))
            if prepared is None:
                continue
            if (
                row["value_num"] != Decimal(prepared["displayed_value"])
                or row["raw_text"] != prepared["raw_text"]
                or prepared["source_sha256"] != record["source_sha256"]
            ):
                raise ValueError("损益源格与已签收材料不符")
            chunks = conn.execute(
                "SELECT chunk_id,text FROM chunks WHERE doc_id=%s AND table_id=%s "
                "AND chunk_type='row' AND row_idx=%s",
                (record["doc_id"], table["table_id"], row["row_idx"]),
            ).fetchall()
            if len(chunks) != 1:
                raise ValueError("损益源格没有唯一真实行片")
            source = CellSource(
                doc_id=record["doc_id"],
                file_sha256=record["source_sha256"],
                table_id=table["table_id"],
                table_ordinal=table["ordinal"],
                cell_id=row["cell_id"],
                row=row["row_idx"],
                col=row["col_idx"],
                chunk_id=chunks[0]["chunk_id"],
                raw_text=row["raw_text"],
                raw_sha256=hashlib.sha256(row["raw_text"].encode()).hexdigest(),
                header_path=row["header_path"],
                cell_value=str(row["value_num"]),
            )
            selected.append(
                {
                    "source": source.model_dump(mode="json"),
                    "concept": prepared["concept"],
                    "period_end_start": prepared["period_end_start"],
                    "ixbrl_matching_occurrences": prepared["ixbrl_matching_occurrences"],
                    "chunk_text": chunks[0]["text"],
                }
            )
        if len(selected) != 9:
            raise ValueError("实际损益源格回读不完整")
        count = conn.execute("SELECT count(*) AS count FROM facts").fetchone()["count"]
        if count != 6:
            raise ValueError("来源库L3事实发生变化")
    return json.loads(
        json.dumps(
            {
                "source_key": key,
                "doc_id": record["doc_id"],
                "entity_id": record["entity_id"],
                "source_sha256": record["source_sha256"],
                "table": table,
                "cells": selected,
                "full_statement_cells": rows,
                "source_l3_facts": count,
                "database_writes": 0,
                "model_calls": 0,
            },
            default=str,
        )
    )


def main():
    reviewed, _, decision_sha = reviewed_cases()
    BASE.mkdir(exist_ok=True)
    for key in ("sap-2025", "sap-2024"):
        cases = [
            c for c in reviewed if c.get("rule") == "R04" and c["cells"][0]["source_key"] == key
        ]
        evidence = export_source(key, cases)
        evidence["decision_sha256"] = decision_sha
        save(BASE / (key + "-source-cells.json"), evidence)
        print(
            json.dumps(
                {
                    "source": key,
                    "cells": len(evidence["cells"]),
                    "statement_kind": evidence["table"]["statement_kind"],
                }
            )
        )


if __name__ == "__main__":
    main()
