"""公开真库来源上下文探针；只读、固定公开样本，不启动 VM 或消费 Holdout。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.ingest import Document
from app.rag.facts_scope import query_facts_scoped
from app.rag.hydration import HydrationContext, hydrate_structured_facts, load_hydration_snapshot
from scripts.p3_evidence_match import SourceCatalog
from scripts.p3_gold_contract import content_sha256
from scripts.p3_public_corpus import runtime_dsn
from scripts.p3_split_gold import write_new

SAMPLES = ("aapl-2025", "msft-2025", "ashare-600585-2024")


async def collect() -> dict[str, Any]:
    binding = ROOT / "docs/evaluation/p3/public-live-binding-v1"
    catalog = SourceCatalog.model_validate_json((binding / "sources.json").read_bytes())
    version = json.loads((binding / "producer.json").read_bytes())["parser_version"]
    documents = {d.document_id: d for d in catalog.documents}
    engine = create_async_engine(runtime_dsn("reader"), connect_args={"timeout": 10})
    factory = async_sessionmaker(engine, expire_on_commit=False)
    samples: list[dict[str, Any]] = []
    try:
        async with factory() as session:
            for name in SAMPLES:
                doc = documents[name]
                if doc.split == "holdout":
                    raise PermissionError("holdout_source_read_forbidden")
                doc_id = (
                    await session.execute(
                        select(Document.doc_id).where(Document.file_hash == doc.source_sha256)
                    )
                ).scalar_one()
                allowed = frozenset({doc_id})
                facts = []
                for metric in ("total_assets", "cash_and_equivalents"):
                    selected = await query_facts_scoped(
                        session,
                        allowed_doc_ids=allowed,
                        metric_code=metric,
                        scope="consolidated",
                        limit=1,
                    )
                    if len(selected) != 1:
                        raise ValueError("public_sample_fact_missing")
                    facts.extend(selected)
                cell_ids = {f.fact.source.cell_id for f in facts if f.fact.source.cell_id}
                chunk_ids = {f.fact.source.chunk_id for f in facts if f.fact.source.chunk_id}
                modes = {}
                for mode, selected_chunks in (("fact_only", ()), ("with_rows", chunk_ids)):
                    snapshot = await load_hydration_snapshot(
                        session, chunk_ids=selected_chunks, fact_cell_ids=cell_ids, doc_ids=allowed
                    )
                    hydrated = hydrate_structured_facts(
                        snapshot, facts, HydrationContext(allowed, version)
                    )
                    if hydrated.dropped or len(hydrated.items) != len(facts):
                        raise ValueError("public_sample_hydration_failed")
                    modes[mode] = {
                        "snapshot": asdict(snapshot),
                        "delivered": [
                            {
                                "fact_id": str(item.fact.fact_id),
                                "primary": asdict(item.fragment),
                                "context": [asdict(f) for f in item.context_fragments],
                            }
                            for item in hydrated.items
                        ],
                    }
                samples.append(
                    {
                        "document_id": name,
                        "split": doc.split,
                        "facts": [asdict(f) for f in facts],
                        "modes": modes,
                    }
                )
    finally:
        await engine.dispose()
    # UUID 映射键不能直接交给 JSON encoder；把快照字典转换为稳定的行数组。
    for sample in samples:
        for mode in sample["modes"].values():
            raw = mode["snapshot"]
            for key in ("chunks", "tables", "documents"):
                raw[key] = list(raw[key].values())
            raw["table_anchors"] = [
                {"doc_id": k[0], "ordinal": k[1], "anchor": value}
                for k, value in raw["table_anchors"].items()
            ]
    return {"parser_version": version, "samples": samples}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = asyncio.run(collect())
        raw = (json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n").encode()
        write_new(args.output / "snapshots.json", json.loads(raw))
        print(
            json.dumps(
                {"samples": len(result["samples"]), "snapshot_sha256": content_sha256(raw)},
                ensure_ascii=False,
            )
        )
        return 0
    except Exception as exc:  # noqa: BLE001 — CLI 边界须隐藏连接凭据
        # 不打印可能带连接信息的第三方异常文本。
        print(json.dumps({"status": "failed", "error_type": type(exc).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
