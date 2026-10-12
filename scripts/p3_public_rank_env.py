"""公开排名实验的真实输入/模型/原文覆盖适配；所有 SQL 使用共享校验快照。"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.api.routers.retrieve import RetrievalDeps, _parse
from app.api.schemas.retrieve import RetrieveManifest, RetrieveRequest
from app.config.manager import ConfigManager
from app.embed.client import EmbeddingClient
from app.facts.models import PeriodType, Scope
from app.rag.hydration import (
    HydrationContext,
    attach_original_pdf_context,
    hydrate_narrative_chunk,
    hydrate_table_chunk,
    load_hydration_snapshot,
)
from app.rag.rerank_stage import RankedItem
from app.rerank.client import RerankClient
from scripts.p3_corpus_guard import ValidatedCorpus
from scripts.p3_evidence_match import MatchCandidate, SourceCatalog
from scripts.p3_filter_ceiling import delivered_candidate, possible_member_ids
from scripts.p3_gold_contract import Case, load_gold
from scripts.p3_public_binding import LiveSources
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p3_public_preaccept import ActualAdapter, public_target_metric


class PublicRankEnvironment:
    def __init__(self, ctx: ValidatedCorpus, binding: Path) -> None:
        ctx.require_active()
        self.ctx = ctx
        self.gold, self.gold_sha = load_gold(
            binding / "gold.json", binding / "gold.access.json", operator="engineer"
        )
        self.catalog = SourceCatalog.model_validate_json((binding / "sources.json").read_bytes())
        self.recipe = json.loads((binding / "producer.json").read_bytes())
        self.bound = json.loads((binding / "unit-bindings.json").read_bytes())
        self.adapter = ActualAdapter(
            self.catalog, ctx.connection, self.recipe["parser_version"], self.bound
        )
        self.live = LiveSources(ctx.connection, self.catalog)
        self.live.load()
        sources, _ = inventory()
        self.live.load_original_contexts(sources)
        if json.loads(json.dumps(self.live.units, default=str)) != self.bound["matched"]:
            raise ValueError("public_rank_source_binding_changed")
        self.members = possible_member_ids(ctx, self.catalog, self.live)
        self.sources = {s.document.source_sha256: verified_bytes(s) for s in sources}
        self.entities = {
            r["file_hash"]: r["entity_id"]
            for r in ctx.connection.execute(
                "SELECT DISTINCT d.file_hash,f.entity_id FROM documents d "
                "JOIN tables t USING(doc_id) "
                "JOIN table_cells c USING(table_id) JOIN facts f ON f.source_cell_id=c.cell_id"
            ).fetchall()
        }
        self.engine = ctx.async_engine()
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.config = ConfigManager()
        self.models: list[Any] = []

    async def original(self, doc_id: UUID, digest: str) -> bytes | None:
        if self.adapter.documents[digest]["doc_id"] != str(doc_id):
            raise ValueError("rank_original_source_scope_changed")
        return self.sources.get(digest)

    def model_dependencies(self) -> RetrievalDeps:
        c = self.config
        if not c.embedding_api_key or not c.rerank_api_key:
            raise ValueError("public_rank_real_model_credentials_missing")
        e, r = c.file.embedding, c.file.rerank
        embedding = EmbeddingClient(
            base_url=c.embedding_base_url,
            api_key=c.embedding_api_key,
            model=c.embedding_model,
            dim=e.dim,
            batch_size=e.batch_size,
            timeout_s=e.timeout_s,
            max_retries=e.max_retries,
        )
        rerank = RerankClient(
            base_url=c.rerank_base_url,
            api_key=c.rerank_api_key,
            model=c.rerank_model,
            timeout_s=r.timeout_s,
            max_retries=r.max_retries,
        )
        self.models.extend([embedding, rerank])
        return RetrievalDeps(self.sessions, rerank, embedding, self.original)

    def request(self, case: Case) -> RetrieveRequest:
        documents = {d.document_id: d for d in self.catalog.documents}
        docs = [documents[d] for d in case.allowed_document_ids]
        identity = case.financial_identities[0] if case.financial_identities else None
        return RetrieveRequest(
            query=case.query,
            allowed_doc_ids=[UUID(self.adapter.documents[d.source_sha256]["doc_id"]) for d in docs],
            entity_id=UUID(str(self.entities[docs[0].source_sha256])),
            metric_code=public_target_metric(case),
            scope=Scope(identity.scope) if identity else None,
            period_start=date.fromisoformat(identity.period_start)
            if identity and identity.period_start
            else None,
            period_end=date.fromisoformat(identity.period_end) if identity else None,
            period_type=PeriodType(identity.period_type) if identity else None,
            currency=identity.currency if identity else None,
            manifest=RetrieveManifest(
                parser_version=self.recipe["parser_version"], evaluation_schema_frozen=False
            ),
        )

    async def source_universe(self, case: Case) -> tuple[Case, dict[UUID, MatchCandidate | None]]:
        """独立于各 arm 排名的全合法来源成员，只用于覆盖/IDCG，不用于生成候选。"""
        reduced = case.model_copy(
            update={
                "evidence_groups": [
                    g for g in case.evidence_groups if g.space in ("narrative", "table")
                ]
            }
        )
        request = self.request(case)
        docs = list(request.allowed_doc_ids)
        possible = sorted({x for d in case.allowed_document_ids for x in self.members[d]})
        # IDCG 是各路共同的合法来源全集，不以词法匹配排除向量路可命中的成员。
        rows = self.ctx.connection.execute(
            "SELECT c.chunk_id FROM chunks c WHERE c.doc_id=ANY(%s) "
            "AND c.chunk_id=ANY(%s) AND NOT(c.chunk_type='intro' AND c.table_id IS NOT NULL "
            "AND EXISTS(SELECT 1 FROM table_cells x WHERE x.table_id=c.table_id) "
            "AND NOT EXISTS(SELECT 1 FROM table_cells h WHERE h.table_id=c.table_id "
            "AND h.is_header AND btrim(coalesce(h.norm_text,''))<>'')) ORDER BY c.chunk_id",
            (docs, possible),
        ).fetchall()
        return reduced, await self.hydrate_candidates(case, {r["chunk_id"] for r in rows})

    async def hydrate_candidates(
        self, case: Case, ids: set[UUID]
    ) -> dict[UUID, MatchCandidate | None]:
        if not ids:
            return {}
        request = self.request(case)
        parsed = _parse(request)
        docs = list(request.allowed_doc_ids)
        async with self.sessions() as session:
            snapshot = await load_hydration_snapshot(session, chunk_ids=ids, doc_ids=docs)
            snapshot = await attach_original_pdf_context(snapshot, self.original, docs)
        context = HydrationContext(frozenset(docs), self.recipe["parser_version"])
        result: dict[UUID, MatchCandidate | None] = {}
        for identifier in sorted(ids):
            chunk = snapshot.chunks[identifier]
            hydrate = hydrate_narrative_chunk if chunk.chunk_type == "text" else hydrate_table_chunk
            raw = hydrate(chunk, RankedItem(identifier, chunk.text, 1, 0), snapshot, context)
            result[identifier] = (
                delivered_candidate(raw.item, parsed, self.adapter, identifier)
                if raw.item
                else None
            )
        return result

    async def close(self) -> None:
        for model in self.models:
            await model.close()
        await self.engine.dispose()
