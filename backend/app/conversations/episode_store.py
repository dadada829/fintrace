"""Owner-scoped PostgreSQL storage and lexical retrieval for M2 episodes."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import cast
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.conversations.episodes import EpisodeDraft, EpisodeQuery, EpisodeReference, EpisodeTopic
from app.conversations.resolver import SelectedDocument
from app.conversations.schemas import SourceIdentity
from app.rag.models import Intent, PeriodWindow

_PERIOD = TypeAdapter(PeriodWindow)
_REFERENCES = TypeAdapter(tuple[EpisodeReference, ...])
_SOURCES = TypeAdapter(tuple[SourceIdentity, ...])
_INSERT = text("""
    INSERT INTO memory_episodes (
        episode_id, session_id, memory_epoch, source_seq, entity_id, topic, metric_code,
        intent, period, evidence_refs, dependencies, terms, revision, pending_index_revision
    )
    SELECT t.turn_id, s.session_id, s.memory_epoch, t.seq, :entity, :topic, :metric,
           :intent, CAST(:period AS jsonb), CAST(:references AS jsonb), t.source_dependencies,
           CAST(:terms AS text[]), 1, 1
    FROM conversation_sessions AS s
    JOIN conversation_turns AS t ON t.session_id=s.session_id AND t.memory_epoch=s.memory_epoch
    WHERE s.session_id=:session_id AND s.principal_id=:principal AND t.turn_id=:turn_id
      AND s.status='active' AND (s.expires_at IS NULL OR s.expires_at > now())
      AND s.last_turn_seq=t.seq AND s.context_version=t.context_version_used+1
      AND t.execution_status='completed' AND t.resolution_status='resolved'
      AND t.sufficiency='sufficient' AND t.source_dependencies=CAST(:dependencies AS jsonb)
      AND t.answer_snapshot IS NOT NULL AND t.evidence_bundle_id IS NOT NULL
    ON CONFLICT (session_id, source_seq) DO NOTHING
    RETURNING episode_id
""")

_ELIGIBLE = """
    SELECT e.episode_id, e.revision, t.turn_id, e.source_seq, e.entity_id, e.topic, e.metric_code,
           e.intent, e.period, e.evidence_refs, e.terms
    FROM conversation_sessions AS s
    JOIN memory_episodes AS e ON e.session_id=s.session_id AND e.memory_epoch=s.memory_epoch
    JOIN conversation_turns AS t
      ON t.session_id=e.session_id AND t.memory_epoch=e.memory_epoch AND t.seq=e.source_seq
    WHERE s.session_id=:session_id AND s.principal_id=:principal
      AND s.status='active' AND (s.expires_at IS NULL OR s.expires_at > now())
      AND e.status='valid' AND e.dependencies=t.source_dependencies
      AND t.execution_status='completed' AND t.resolution_status='resolved'
      AND t.sufficiency='sufficient' AND t.answer_snapshot IS NOT NULL
      AND t.evidence_bundle_id IS NOT NULL
      AND EXISTS (
          SELECT 1 FROM jsonb_array_elements(CAST(:bindings AS jsonb)) AS b(value)
          WHERE b.value->>'entity' = e.entity_id::text
            AND b.value->'source'->>'doc_id'=ANY(s.selected_doc_ids::text[])
      )
      AND NOT EXISTS (
          SELECT 1 FROM jsonb_array_elements(e.dependencies) AS d(source)
          WHERE NOT EXISTS (
              SELECT 1 FROM jsonb_array_elements(CAST(:bindings AS jsonb)) AS b(value)
              WHERE b.value->'source'=d.source
                AND d.source->>'doc_id'=ANY(s.selected_doc_ids::text[])
          )
      )
"""
_RANK = text(f"""
    WITH eligible AS MATERIALIZED ({_ELIGIBLE}), total AS (
        SELECT count(*) AS n FROM eligible
    ), idf AS (
        SELECT word, ln(1 + (total.n-count(*)+0.5)/(count(*)+0.5)) AS weight
        FROM eligible CROSS JOIN total CROSS JOIN LATERAL unnest(eligible.terms) AS lexeme(word)
        WHERE word=ANY(CAST(:terms AS text[]))
        GROUP BY word, total.n
    )
    SELECT eligible.*, (
        SELECT sum(weight ORDER BY word) FROM idf WHERE word=ANY(eligible.terms)
    ) AS score
    FROM eligible
    WHERE topic=ANY(CAST(:topics AS text[]))
      AND (CAST(:entity AS uuid) IS NULL OR entity_id=CAST(:entity AS uuid))
      AND (cardinality(CAST(:required_metrics AS text[]))=0
           OR metric_code=ANY(CAST(:required_metrics AS text[])))
      AND (CAST(:year AS integer) IS NULL
           OR extract(year FROM CAST(period->>'period_end' AS date))=CAST(:year AS integer))
    ORDER BY score DESC NULLS LAST, source_seq DESC, episode_id
    LIMIT :limit
""")  # noqa: S608 - static SQL fragments, with all runtime inputs bound
_REVALIDATE = text(_ELIGIBLE + " AND e.episode_id=:episode_id AND e.revision=:revision")
_LOCK = text(_REVALIDATE.text + " FOR SHARE OF e")


@dataclass(frozen=True)
class EpisodeCandidate:
    """An authenticated event reference and topic, without previous answer content."""

    episode_id: UUID
    revision: int
    source_turn_id: UUID
    source_seq: int
    entity_id: UUID
    topic: EpisodeTopic
    metric_code: str | None
    intent: Intent
    period: PeriodWindow
    references: tuple[EpisodeReference, ...]

    @classmethod
    def from_row(cls, row: RowMapping) -> EpisodeCandidate:
        return cls(
            row.episode_id,
            row.revision,
            row.turn_id,
            row.source_seq,
            row.entity_id,
            EpisodeTopic(row.topic),
            row.metric_code,
            Intent(row.intent),
            _PERIOD.validate_python(row.period),
            _REFERENCES.validate_python(row.evidence_refs),
        )


class EpisodeStore:
    def __init__(self, db: AsyncSession, principal: str, session_id: UUID) -> None:
        self.db = db
        self.principal = principal
        self.session_id = session_id

    async def publish(self, turn_id: UUID, episode: EpisodeDraft) -> UUID | None:
        """Stage a single immutable event with its index work in the caller's transaction."""
        await self.db.flush()
        episode_id = await self.db.scalar(
            _INSERT,
            {
                "session_id": self.session_id,
                "principal": self.principal,
                "turn_id": turn_id,
                "entity": episode.entity_id,
                "topic": episode.topic.value,
                "metric": episode.metric_code,
                "intent": episode.intent.value,
                "period": _PERIOD.dump_json(episode.period).decode(),
                "references": _REFERENCES.dump_json(episode.references).decode(),
                "dependencies": _SOURCES.dump_json(episode.dependencies).decode(),
                "terms": list(episode.terms),
            },
        )
        return cast(UUID | None, episode_id)

    def _scope(self, documents: tuple[SelectedDocument, ...]) -> dict | None:
        # SelectedDocument is built from the current server-authorized scope by the caller.
        if not documents or len({doc.source.doc_id for doc in documents}) != len(documents):
            return None
        return {
            "session_id": self.session_id,
            "principal": self.principal,
            "bindings": json.dumps(
                [
                    {"entity": str(doc.entity_id), "source": doc.source.model_dump(mode="json")}
                    for doc in documents
                ]
            ),
        }

    async def search(
        self,
        query: EpisodeQuery,
        documents: tuple[SelectedDocument, ...],
        *,
        entity_id: UUID | None = None,
        limit: int = 20,
    ) -> tuple[EpisodeCandidate, ...]:
        scope = self._scope(documents)
        if scope is None or not query.topics or not query.terms or limit <= 0:
            return ()
        result = await self.db.execute(
            _RANK,
            {
                **scope,
                "terms": list(query.terms),
                "topics": [topic.value for topic in query.topics],
                "required_metrics": list(query.required_metrics),
                "entity": entity_id,
                "year": query.year,
                "limit": min(limit, 20),
            },
        )
        return tuple(EpisodeCandidate.from_row(row) for row in result.mappings())

    async def revalidate(
        self,
        candidate: EpisodeCandidate,
        documents: tuple[SelectedDocument, ...],
        *,
        lock: bool = False,
    ) -> EpisodeCandidate | None:
        return await self.load_revision(
            candidate.episode_id, candidate.revision, documents, lock=lock
        )

    async def load_revision(
        self,
        episode_id: UUID,
        revision: int,
        documents: tuple[SelectedDocument, ...],
        *,
        lock: bool = False,
    ) -> EpisodeCandidate | None:
        scope = self._scope(documents)
        if scope is None:
            return None
        result = await self.db.execute(
            _LOCK if lock else _REVALIDATE,
            {
                **scope,
                "episode_id": episode_id,
                "revision": revision,
            },
        )
        row = result.mappings().one_or_none()
        return EpisodeCandidate.from_row(row) if row is not None else None
