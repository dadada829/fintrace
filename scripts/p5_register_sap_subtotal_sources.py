"""按原件隔离摄取SAP小计候选，经原生抽取／Committer后独立回读。"""

import asyncio
import gzip
import hashlib
import json
import sys
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
import psycopg
from psycopg.rows import dict_row
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.facts import Entity
from app.db.models.ingest import Document
from app.facts.committer import commit_facts, seed_metric_dict
from app.facts.extractor import extract_facts
from app.ingest.parser import parse_document
from app.ingest.store import store_document
from scripts.p5_register_lottery_fy2023_source import helper

SOURCE = ROOT / "docs/review/2026-10-28-p5-subtotal-source-evidence"
REVIEW = ROOT / "docs/review/2026-10-29-p5-subtotal-review-evidence"
BASE = ROOT / "docs/review/2026-10-29-p5-subtotal-runtime-evidence"


def save(path, content):
    raw = (json.dumps(content, ensure_ascii=False, indent=2, default=str) + "\n").encode()
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("禁止覆盖冻结回执")
    path.write_bytes(raw)


async def main():
    decision = json.loads((REVIEW / "user-decision.json").read_bytes())
    if hashlib.sha256((SOURCE / "cases.json").read_bytes()).hexdigest() != decision["cases_sha256"]:
        raise ValueError("已签收清单变化")
    cases = json.loads((SOURCE / "cases.json").read_bytes())
    sources = json.loads((SOURCE / "sources.json").read_bytes())
    BASE.mkdir(exist_ok=True)
    for spec in sources:
        key = spec["key"]
        out = BASE / key
        out.mkdir(exist_ok=True)
        if (out / "readback.json").exists():
            raise ValueError("已有成功回读，不重复执行")
        raw = gzip.decompress((SOURCE / (key + ".html.gz")).read_bytes())
        if hashlib.sha256(raw).hexdigest() != spec["sha256"] or len(raw) != spec["bytes"]:
            raise ValueError("原件身份不符")
        parsed = parse_document(raw, filename=key + ".html")
        expected = {
            (c["table_ordinal"], (c["row"], c["col"])): c
            for case in cases
            if case["source_key"] == key
            for c in case["cells_total_current_noncurrent"]
        }
        extracted, _ = extract_facts(parsed.tables, parsed.blocks)
        selected = [c for c in extracted if (c.source_table_ordinal, c.source_cell) in expected]
        if len(selected) != 12 or len(expected) != 12:
            raise ValueError("原生候选不完整或有重复")
        for c in selected:
            e = expected[c.source_table_ordinal, c.source_cell]
            if (c.value, c.period_end.isoformat(), c.currency, c.scale, str(c.scope)) != (
                Decimal(e["value"]),
                e["period_end"],
                "EUR",
                1000000,
                "consolidated",
            ):
                raise ValueError("源格、期间、倍率或合并范围不符")
        helpers = helper()
        helpers.OUT = out
        helpers.PRIVATE = ROOT / ("backend/var/p5-sap-subtotals-20261029/" + key)
        if not (helpers.PRIVATE / "owned-target.json").exists():
            helpers.initialize()
        _, target, owned = helpers.urls()
        if (out / "ingestion.json").exists():
            previous = json.loads((out / "ingestion.json").read_bytes())
            if (
                previous["database"] != owned["database"]
                or previous["source_sha256"] != spec["sha256"]
            ):
                raise ValueError("恢复环境与冻结原件不符")
            doc_id, entity_id = UUID(previous["doc_id"]), UUID(previous["entity_id"])
        else:
            engine = create_async_engine(target.set(drivername="postgresql+asyncpg"))
            try:
                factory = async_sessionmaker(engine, expire_on_commit=False)
                async with factory() as session, session.begin():
                    entity = await session.scalar(select(Entity).where(Entity.cik == "1000184"))
                    if entity is None:
                        entity = Entity(
                            name="SAP SE", cik="1000184", market="SEC", reporting_currency="EUR"
                        )
                        session.add(entity)
                        await session.flush()
                    existing = await session.scalar(
                        select(Document).where(Document.file_hash == spec["sha256"])
                    )
                    if existing is not None and existing.filename != key + ".html":
                        raise ValueError("恢复目标身份不符")
                    stored = await store_document(
                        session, data=raw, result=parsed, filename=key + ".html"
                    )
                    await seed_metric_dict(session)
                    committed = await commit_facts(
                        session,
                        entity_id=entity.entity_id,
                        document_id=stored.doc_id,
                        candidates=selected,
                    )
                    doc_id, entity_id = stored.doc_id, entity.entity_id
            finally:
                await engine.dispose()
            save(
                out / "ingestion.json",
                {
                    "source_key": key,
                    "source_sha256": spec["sha256"],
                    "doc_id": doc_id,
                    "entity_id": entity_id,
                    "database": owned["database"],
                    "commit": asdict(committed),
                },
            )
        with psycopg.connect(
            helpers.reader_url().set(drivername="postgresql").render_as_string(hide_password=False),
            row_factory=dict_row,
            options="-c default_transaction_read_only=on",
        ) as conn:
            rows = conn.execute(
                "SELECT f.fact_id,f.metric_code,f.value_num AS value,f.period_end,f.currency, "
                "f.scale,f.scope,(f.superseded_by IS NULL) AS is_active, "
                "t.ordinal,c.row_idx,c.col_idx,c.raw_text,c.norm_text "
                "FROM facts f JOIN table_cells c ON c.cell_id=f.source_cell_id "
                "JOIN tables t ON t.table_id=c.table_id WHERE t.doc_id=%s",
                (doc_id,),
            ).fetchall()
            if len(rows) != 12 or any(not r["is_active"] for r in rows):
                raise ValueError("实际事实回读不完整")
            for row in rows:
                e = expected[row["ordinal"], (row["row_idx"], row["col_idx"])]
                if (
                    row["value"],
                    row["period_end"].isoformat(),
                    row["currency"],
                    row["scale"],
                    row["scope"],
                ) != (Decimal(e["value"]), e["period_end"], "EUR", 1000000, "consolidated"):
                    raise ValueError("实际事实及源格回读不符")
            readonly = conn.execute("SHOW transaction_read_only").fetchone()[
                "transaction_read_only"
            ]
        save(
            out / "readback.json",
            {
                "source_key": key,
                "source_sha256": spec["sha256"],
                "doc_id": doc_id,
                "entity_id": entity_id,
                "transaction_read_only": readonly,
                "facts": rows,
                "new_gold": 0,
                "model_calls": 0,
            },
        )
        await helpers.freeze_environment()
        await helpers.freeze_environment(check=True)
        print(json.dumps({"source_key": key, "facts": len(rows), "read_only": readonly}))


if __name__ == "__main__":
    asyncio.run(main())
