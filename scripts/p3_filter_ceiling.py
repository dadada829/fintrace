"""Task 7：公开 Train/Dev 无排序候选上限；固定分母，来源覆盖与实库快照共用。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from psycopg import sql
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import RetrieveRequest, item_model
from app.facts.models import PeriodType, Scope
from app.rag.evaluation import _retrieval_items
from app.rag.hydration import (
    HydrationContext,
    RankingHydration,
    attach_original_pdf_context,
    hydrate_narrative_chunk,
    hydrate_table_chunk,
    load_hydration_snapshot,
)
from app.rag.lexical import JIEBA_CONFIG, LEXICAL_RULE_VERSION, build_tsquery
from app.rag.query_analysis import retrieval_query
from app.rag.rerank_stage import RankedItem
from app.rag.vector import EvidenceSpace
from scripts.p3_adopted_protocol import load_adopted
from scripts.p3_corpus_guard import ValidatedCorpus, corpus_guard
from scripts.p3_evidence_match import MatchCandidate, SourceCatalog, covers
from scripts.p3_gold_contract import load_gold
from scripts.p3_protocol_contract import ProtocolGates
from scripts.p3_public_binding import LiveSources
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p3_public_preaccept import ActualAdapter, public_target_metric
from scripts.p3_split_gold import write_new


def match_clause(tsq: str) -> str:
    # 仅接受生产函数返回的 SQL 骨架，问句始终作为绑定值。
    return "c.content_tsv @@ " + tsq.replace(":query", "%(query)s")


def eligible_ids(
    ctx: ValidatedCorpus,
    query: str,
    docs: list[UUID],
    space: EvidenceSpace,
    possible: list[UUID],
) -> tuple[list[UUID], str]:
    ctx.require_active()
    has_text, _, tsq = build_tsquery(query)
    if tsq is None:
        return [], "empty_query"
    params = {
        "query": query,
        "docs": docs,
        "types": list(space.chunk_types),
        "ids": possible,
    }
    base = "c.doc_id=ANY(%(docs)s) AND c.chunk_type=ANY(%(types)s)"
    conn = ctx.connection
    strict = conn.execute(
        sql.SQL("SELECT EXISTS(SELECT 1 FROM chunks c WHERE {} AND {}) AS hit").format(
            sql.SQL(base), sql.SQL(match_clause(tsq))
        ),
        params,
    ).fetchone()["hit"]
    mode = "strict"
    if not strict and has_text:
        tsq = (
            f"(replace(plainto_tsquery('{JIEBA_CONFIG}'::regconfig, :query)::text, "
            "' & ', ' | ')::tsquery)"
        )
        mode = "relaxed_text"
    # 与线上融合前相同的 intro 源格资格。严格→OR 的裁决在资格过滤前。
    eligibility = (
        "NOT(c.chunk_type='intro' AND c.table_id IS NOT NULL "
        "AND EXISTS(SELECT 1 FROM table_cells x WHERE x.table_id=c.table_id) "
        "AND NOT EXISTS(SELECT 1 FROM table_cells h WHERE h.table_id=c.table_id "
        "AND h.is_header AND btrim(coalesce(h.norm_text,''))<>''))"
    )
    rows = conn.execute(
        sql.SQL(
            "SELECT c.chunk_id FROM chunks c WHERE {} AND {} "
            "AND c.chunk_id=ANY(%(ids)s) AND {} ORDER BY c.chunk_id"
        ).format(sql.SQL(base), sql.SQL(match_clause(tsq)), sql.SQL(eligibility)),
        params,
    ).fetchall()
    return [r["chunk_id"] for r in rows], mode


def possible_member_ids(
    ctx: ValidatedCorpus, catalog: SourceCatalog, live: LiveSources
) -> dict[str, set[UUID]]:
    """原格绑定不是所有成员：补枚举包含原页块的真实正文切片，随后 hydration 证明覆盖。"""
    ctx.require_active()
    members: dict[str, set[UUID]] = {d.document_id: set() for d in catalog.documents}
    for unit in catalog.units:
        members[unit.document_id].update(
            UUID(c) for c in live.units.get(unit.key, {}).get("chunk_ids", [])
        )
    # 文档/页成对过滤，避免不同报告同页号污染；不根据 Gold ID 或期望答案造候选。
    documents = {
        name: UUID(row["doc_id"]) for name, row in live.document_ids.items() if row is not None
    }
    if set(documents) != set(members):
        raise ValueError("ceiling_source_document_missing")
    source_pages = sorted(
        {
            (documents[u.document_id], u.locator.page)
            for u in catalog.units
            if u.locator.page is not None
        }
    )
    if source_pages:
        rows = ctx.connection.execute(
            "SELECT DISTINCT c.doc_id,c.chunk_id FROM chunks c JOIN blocks b "
            "ON b.doc_id=c.doc_id AND b.order_index "
            "BETWEEN c.min_block_order AND c.max_block_order "
            "JOIN unnest(%(docs)s::uuid[],%(pages)s::integer[]) p(doc_id,page_no) "
            "ON p.doc_id=b.doc_id AND p.page_no=b.page_no "
            "WHERE c.chunk_type='text' ORDER BY c.doc_id,c.chunk_id",
            {"docs": [d for d, _ in source_pages], "pages": [p for _, p in source_pages]},
        ).fetchall()
        ids = {doc_id: name for name, doc_id in documents.items()}
        for row in rows:
            members[ids[row["doc_id"]]].add(row["chunk_id"])
    return members


def delivered_candidate(
    hydrated: Any, parsed: Any, adapter: ActualAdapter, chunk_id: UUID
) -> MatchCandidate | None:
    # 同一线上转换：纯文字 table row 可成为 Narrative；不能按物理存储类型错计分母。
    ranking = RankingHydration(items=(hydrated,), dropped=(), requested=1, refilled=False)
    items, _ = _retrieval_items(ranking, parsed)
    if len(items) != 1:
        raise ValueError("ceiling_production_evidence_conversion_failed")
    actual = item_model(items[0]).model_dump(mode="json")
    if not adapter.references(actual):
        return None
    return adapter.candidate(actual).model_copy(update={"candidate_id": str(chunk_id)})


async def evaluate(ctx: ValidatedCorpus, binding: Path, gates: ProtocolGates) -> dict[str, Any]:
    ctx.require_active()
    gold, _ = load_gold(binding / "gold.json", binding / "gold.access.json", operator="engineer")
    catalog = SourceCatalog.model_validate_json((binding / "sources.json").read_bytes())
    recipe = json.loads((binding / "producer.json").read_bytes())
    bound = json.loads((binding / "unit-bindings.json").read_bytes())
    conn = ctx.connection
    sources, _ = inventory()
    live = LiveSources(conn, catalog)
    live.load()
    live.load_original_contexts(sources)
    if json.loads(json.dumps(live.units, default=str)) != bound["matched"]:
        raise ValueError("ceiling_source_unit_binding_drift")
    members = possible_member_ids(ctx, catalog, live)
    adapter = ActualAdapter(catalog, conn, recipe["parser_version"], bound)
    originals = {s.document.source_sha256: verified_bytes(s) for s in sources}
    registered = {s.document.document_id: s.document for s in sources}

    async def original(doc_id: UUID, sha: str) -> bytes | None:
        if adapter.documents[sha]["doc_id"] != str(doc_id):
            raise ValueError("ceiling_original_scope_changed")
        return originals.get(sha)

    engine = ctx.async_engine()
    reader = async_sessionmaker(engine, expire_on_commit=False)
    rows: list[dict[str, Any]] = []
    try:
        for case in gold.cases:
            groups = [g for g in case.evidence_groups if g.space in {"narrative", "table"}]
            if not groups:
                continue
            docs = [
                UUID(adapter.documents[registered[d].source_sha256]["doc_id"])
                for d in case.allowed_document_ids
            ]
            identity = case.financial_identities[0] if case.financial_identities else None
            request = RetrieveRequest(
                query=case.query,
                allowed_doc_ids=docs,
                metric_code=public_target_metric(case),
                scope=Scope(identity.scope) if identity else None,
                period_start=date.fromisoformat(identity.period_start)
                if identity and identity.period_start
                else None,
                period_end=date.fromisoformat(identity.period_end) if identity else None,
                period_type=PeriodType(identity.period_type) if identity else None,
                currency=identity.currency if identity else None,
            )
            parsed = _parse(request)
            query = retrieval_query(parsed)
            possible = sorted({c for d in case.allowed_document_ids for c in members[d]})
            ids = set()
            modes = {}
            for physical_space in (EvidenceSpace.NARRATIVE, EvidenceSpace.TABLE):
                eligible, mode = eligible_ids(ctx, query, docs, physical_space, possible)
                ids.update(eligible)
                modes[physical_space.value] = mode
            matches: dict[str, list[str]] = {g.group_id: [] for g in groups}
            failures: dict[str, str] = {}
            async with reader() as session:
                snapshot = await load_hydration_snapshot(session, chunk_ids=ids, doc_ids=docs)
                snapshot = await attach_original_pdf_context(snapshot, original, docs)
            context = HydrationContext(frozenset(docs), recipe["parser_version"])
            for chunk_id in sorted(ids):
                chunk = snapshot.chunks[chunk_id]
                ranked = RankedItem(
                    chunk_id=chunk_id, text=chunk.text, pre_rerank_rank=1, rrf_score=0
                )
                hydrate = (
                    hydrate_narrative_chunk if chunk.chunk_type == "text" else hydrate_table_chunk
                )
                hydrated = hydrate(chunk, ranked, snapshot, context)
                if hydrated.item is None:
                    failures[str(chunk_id)] = str(hydrated.failure)
                    continue
                candidate = delivered_candidate(hydrated.item, parsed, adapter, chunk_id)
                if candidate is None:
                    failures[str(chunk_id)] = "no_original_source_match"
                    continue
                for group in groups:
                    if covers(candidate, group, case=case, catalog=catalog).hit:
                        matches[group.group_id].append(str(chunk_id))
            for group in groups:
                rows.append(
                    {
                        "gold_id": case.gold_id,
                        "split": case.split,
                        "space": group.space,
                        "group_id": group.group_id,
                        "hit": bool(matches[group.group_id]),
                        "members": matches[group.group_id],
                        "query_modes": modes,
                        "legal_candidates_examined": len(ids),
                        "miss_reason": None
                        if matches[group.group_id]
                        else "scope_space_tsquery_excludes_source"
                        if not ids
                        else "no_legal_member_proves_complete_source",
                        "hydration_failures": failures,
                    }
                )
    finally:
        await engine.dispose()
    metrics = {}
    for split in ("train", "dev", "train_dev"):
        for metric_space in ("narrative", "table", "overall_retrieval"):
            selected = [
                r
                for r in rows
                if (metric_space == "overall_retrieval" or r["space"] == metric_space)
                and (split == "train_dev" or r["split"] == split)
            ]
            cases = {r["gold_id"] for r in selected}
            hit = sum(r["hit"] for r in selected)
            complete = sum(all(r["hit"] for r in selected if r["gold_id"] == cid) for cid in cases)
            metrics[f"{split}/{metric_space}"] = {
                "group_hits": hit,
                "group_total": len(selected),
                "recall": hit / len(selected),
                "complete_cases": complete,
                "case_total": len(cases),
                "complete": complete / len(cases),
                "gate_pass": hit / len(selected) >= gates.ceiling.recall_min
                and complete / len(cases) >= gates.ceiling.complete_min,
            }
    return {
        "schema_version": "p3-filter-ceiling-report-v2",
        "scope": "public_train_dev",
        "fixed_public_positive_cases": len(gold.cases),
        "structured_cases_excluded": 48,
        "lexical_rule_version": LEXICAL_RULE_VERSION,
        "rank_limit": None,
        "metrics": metrics,
        "groups": rows,
        "ceiling_gate_passed": all(
            m["gate_pass"] for k, m in metrics.items() if not k.endswith("/overall_retrieval")
        ),
        "ranking_promotion_allowed": False,
        "formal_input_freeze_completed": False,
        "source_type_policy": "production_retrieval_items_after_hydration",
        "private_holdout_read": False,
        "formal_acceptance": False,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--binding", type=Path, required=True)
    p.add_argument("--gates", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    try:
        gates = load_adopted(a.gates)
        with corpus_guard(a.manifest, a.binding) as ctx:
            report = asyncio.run(evaluate(ctx, a.binding, gates))
        report["guard"] = ctx.receipt
        a.output.mkdir(parents=True, exist_ok=False)
        write_new(a.output / "report.json", report)
        print(
            json.dumps(
                {
                    "status": "ceiling_measured",
                    "metrics": report["metrics"],
                    "ceiling_gate_passed": report["ceiling_gate_passed"],
                    "ranking_promotion_allowed": report["ranking_promotion_allowed"],
                }
            )
        )
        return 0
    except Exception as exc:  # noqa: BLE001 — 驱动异常不得泄漏凭证。
        print(json.dumps({"status": "ceiling_refused", "error_type": type(exc).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
