"""真实招商银行两题回归：冻结来源、严格非空阻断与线上预算内召回。"""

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

from psycopg import sql
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import RetrieveRequest
from app.rag.lexical import (
    LEXICAL_RULE_VERSION,
    build_candidate_tsquery,
    build_tsquery,
    retrieve_lexical_channel,
)
from app.rag.query_analysis import retrieval_query
from app.rag.vector import EvidenceSpace
from scripts.p3_corpus_guard import ValidatedCorpus, corpus_guard
from scripts.p3_filter_ceiling import match_clause
from scripts.p3_gold_contract import load_gold
from scripts.p3_split_gold import write_new


async def probe(ctx: ValidatedCorpus, binding: Path) -> dict:
    gold, _ = load_gold(binding / "gold.json", binding / "gold.access.json", operator="engineer")
    ids = {
        "public160-narrative-ashare-600036-2024-1",
        "public160-diagnostic-ashare-600036-2024-deferred_tax_assets-2024",
    }
    cases = [c for c in gold.cases if c.gold_id in ids]
    if len(cases) != 2:
        raise ValueError("real_regression_cases_missing")
    member = UUID("dc0dc275-b4dc-4863-9210-900940bb0dbc")
    source = ctx.connection.execute(
        "SELECT chunk_id,doc_id,text,chunk_type FROM chunks WHERE chunk_id=%s", (member,)
    ).fetchone()
    if source is None or source["chunk_type"] != "text":
        raise ValueError("actual_source_member_missing")
    engine = ctx.async_engine()
    reader = async_sessionmaker(engine, expire_on_commit=False)
    rows = []
    try:
        for case in cases:
            # 线上 probe 路由不使用 Gold 答案或期望命中来构造候选。
            request = RetrieveRequest(query=case.query, allowed_doc_ids=[source["doc_id"]])
            query = retrieval_query(_parse(request))
            _, _, strict = build_tsquery(query)
            _, _, candidate = build_candidate_tsquery(query)
            if strict is None or candidate is None:
                raise ValueError("actual_regression_query_empty")
            params = {"query": query, "doc": source["doc_id"], "member": member}
            row = ctx.connection.execute(
                sql.SQL(
                    "SELECT EXISTS(SELECT 1 FROM chunks c WHERE c.doc_id=%(doc)s "
                    "AND c.chunk_type='text' AND {}) AS strict_scope_hit,"
                    "({}) AS strict_member_hit,({}) AS candidate_member_hit "
                    "FROM chunks c WHERE c.chunk_id=%(member)s"
                ).format(
                    sql.SQL(match_clause(strict)),
                    sql.SQL(match_clause(strict)),
                    sql.SQL(match_clause(candidate)),
                ),
                params,
            ).fetchone()
            async with reader() as session:
                online = await retrieve_lexical_channel(
                    session,
                    query,
                    allowed_doc_ids=[source["doc_id"]],
                    space=EvidenceSpace.NARRATIVE,
                )
            ranks = [i for i, c in enumerate(online.candidates, 1) if c.chunk_id == member]
            rows.append(
                {
                    "gold_id": case.gold_id,
                    "query": query,
                    "source_chunk": str(member),
                    **row,
                    "online_requested": online.requested,
                    "online_returned": online.returned,
                    "online_source_rank": ranks[0] if ranks else None,
                    "online_budget_hit": bool(ranks),
                }
            )
    finally:
        await engine.dispose()
    if not all(
        r["strict_scope_hit"] and not r["strict_member_hit"] and r["candidate_member_hit"]
        for r in rows
    ):
        raise ValueError("actual_filter_regression_not_proved")
    return {
        "schema_version": "p3-candidate-union-real-regression-v1",
        "lexical_rule_version": LEXICAL_RULE_VERSION,
        "actual_cases": rows,
        "old_failure_reproduced": 2,
        "new_filter_source_hits": 2,
        "online_budget_hits": sum(r["online_budget_hit"] for r in rows),
        "source_text": source["text"],
        "private_holdout_read": False,
        "formal_acceptance": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        with corpus_guard(args.manifest, args.binding) as ctx:
            result = asyncio.run(probe(ctx, args.binding))
        result["guard"] = ctx.receipt
        args.output.mkdir(parents=True, exist_ok=False)
        write_new(args.output / "real-regression.json", result)
        print(
            json.dumps(
                {
                    k: result[k]
                    for k in (
                        "old_failure_reproduced",
                        "new_filter_source_hits",
                        "online_budget_hits",
                    )
                }
            )
        )
        return 0
    except Exception as exc:  # noqa: BLE001 — 不回显数据库凭证。
        print(json.dumps({"status": "probe_refused", "error_type": type(exc).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
