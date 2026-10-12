"""六份公开报告的新原文片段检索回归；不改规则、不读私有、不代替 Holdout。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.rag.lexical import LEXICAL_RULE_VERSION, retrieve_lexical_channel
from app.rag.vector import EvidenceSpace
from scripts.p3_build_corpus_manifest import public_connection
from scripts.p3_gold_contract import content_sha256, normalize_quote
from scripts.p3_public_corpus import runtime_dsn
from scripts.p3_split_gold import write_new


async def run(output: Path, binding: Path) -> dict:
    await asyncio.to_thread(output.mkdir, parents=True, exist_ok=False)
    catalog = json.loads((binding / "sources.json").read_bytes())
    bound = json.loads((binding / "unit-bindings.json").read_bytes())
    known = {str(c) for row in bound["matched"].values() for c in row["chunk_ids"]}
    old_quotes = [normalize_quote(u["quote"]) for u in catalog["units"]]
    cases = []
    with public_connection() as connection:
        connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        documents = connection.execute("SELECT doc_id FROM documents ORDER BY doc_id").fetchall()
        for doc in documents:
            rows = connection.execute(
                "SELECT chunk_id,doc_id,text FROM chunks WHERE doc_id=%s "
                "AND chunk_type='text' AND length(text) BETWEEN 300 AND 8000 "
                "ORDER BY chunk_id LIMIT 100",
                (doc["doc_id"],),
            ).fetchall()
            for row in rows:
                raw = row["text"]
                normalized = normalize_quote(raw)
                if str(row["chunk_id"]) in known or any(q in normalized for q in old_quotes):
                    continue
                # 来自实库真实文本，不生成财务问题、答案或期望数值。
                query = " ".join(raw.split())[:160]
                cases.append(
                    {
                        "doc_id": str(row["doc_id"]),
                        "chunk_id": str(row["chunk_id"]),
                        "source_text_sha256": content_sha256(raw.encode()),
                        "query": query,
                    }
                )
                break
            if len(cases) == 6:
                break
    if len(cases) != 6 or len({c["doc_id"] for c in cases}) != 6:
        raise ValueError("new_public_source_samples_missing")
    script_hash = content_sha256(await asyncio.to_thread(Path(__file__).read_bytes))
    write_new(
        output / "cases.json",
        {
            "selection": "first_eligible_chunk_per_sorted_document",
            "registered_before_query_execution": True,
            "source_members_exclude_original_bindings_and_quotes": True,
            "script_sha256": script_hash,
            "cases": cases,
        },
    )
    engine = create_async_engine(runtime_dsn("reader"), connect_args={"timeout": 10})
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    results = []
    try:
        for case in cases:
            doc_id, chunk_id = UUID(case["doc_id"]), UUID(case["chunk_id"])
            async with sessions() as session:
                await session.execute(text("SET TRANSACTION READ ONLY"))
                result = await retrieve_lexical_channel(
                    session, case["query"], allowed_doc_ids=[doc_id], space=EvidenceSpace.NARRATIVE
                )
                source = await session.execute(
                    text("SELECT text FROM chunks WHERE chunk_id=:id AND doc_id=:doc"),
                    {"id": chunk_id, "doc": doc_id},
                )
                actual_hash = content_sha256(source.scalar_one().encode())
                if actual_hash != case["source_text_sha256"]:
                    raise ValueError("new_source_sample_changed")
                ids = [c.chunk_id for c in result.candidates]
                # 实际所有交付候选回查范围，不能靠 requested 参数自证隔离。
                outside = await session.scalar(
                    text("SELECT count(*) FROM chunks WHERE chunk_id=ANY(:ids) AND doc_id<>:doc"),
                    {"ids": ids, "doc": doc_id},
                )
            results.append(
                {
                    **case,
                    "rank": ids.index(chunk_id) + 1 if chunk_id in ids else None,
                    "hit": chunk_id in ids,
                    "requested": result.requested,
                    "returned": result.returned,
                    "out_of_scope": outside,
                }
            )
    finally:
        await engine.dispose()
    if content_sha256(await asyncio.to_thread(Path(__file__).read_bytes)) != script_hash:
        raise ValueError("probe_script_changed")
    report = {
        "schema_version": "p3-new-public-source-query-regression-v1",
        "lexical_rule_version": LEXICAL_RULE_VERSION,
        "cases": results,
        "hits": sum(r["hit"] for r in results),
        "total": len(results),
        "out_of_scope": sum(r["out_of_scope"] for r in results),
        "budget_violations": sum(r["returned"] > r["requested"] for r in results),
        "scope": "new_literal_source_fragment_queries_on_seen_public_reports",
        "independent_semantic_generalization_proved": False,
        "private_holdout_read": False,
        "formal_acceptance": False,
    }
    write_new(output / "report.json", report)
    return {k: report[k] for k in ("hits", "total", "out_of_scope", "budget_violations")}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(asyncio.run(run(args.output, args.binding))))
        return 0
    except Exception as exc:  # noqa: BLE001 — 数据库异常不得泄漏凭证。
        print(json.dumps({"status": "new_public_probe_refused", "error_type": type(exc).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
