"""Supplement attribution retrieval with one located narrative candidate."""

from __future__ import annotations

import re
import uuid
from typing import Final

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunks import Chunk, ChunkType
from app.rag.models import Intent, ParsedQuery
from app.rag.rrf import DISCLOSURE_NARRATIVE, RankedCandidate

_WHY = re.compile(r"为什么|为何|原因|缘由")
_CAUSAL = re.compile(r"主要原因|主要系|主要由于|主要是|原因为|是由于|所致|的原因")
_METRICS: Final = {
    "cfo_operating": re.compile(r"经营活动(?:产生的)?(?:现金流量净额|现金流净额|现金流量|现金流)"),
    "total_revenue": re.compile(r"营业(?:总)?收入|销售收入|营收"),
}


def disclosure_metric(parsed: ParsedQuery) -> str | None:
    code = parsed.constraints.metric_code
    if (
        parsed.intent is Intent.TEXT_EVIDENCE
        and len(parsed.constraints.allowed_doc_ids) == 1
        and code in _METRICS
        and _WHY.search(parsed.query)
    ):
        return code
    return None


def cue_distance(text: str, metric_code: str) -> int | None:
    normalized = "".join(text.split())
    metrics = [match.start() for match in _METRICS[metric_code].finditer(normalized)]
    causes = [match.start() for match in _CAUSAL.finditer(normalized)]
    return min((abs(metric - cause) for metric in metrics for cause in causes), default=None)


async def retrieve_disclosure_narrative(
    session: AsyncSession, *, doc_id: uuid.UUID, metric_code: str
) -> RankedCandidate | None:
    rows = await session.stream(
        select(Chunk.chunk_id, Chunk.text).where(
            Chunk.doc_id == doc_id, Chunk.chunk_type == ChunkType.TEXT
        )
    )
    best: tuple[int, uuid.UUID, str] | None = None
    async for chunk_id, original in rows:
        distance = cue_distance(original, metric_code)
        if distance is not None and (best is None or (distance, chunk_id) < best[:2]):
            best = distance, chunk_id, original
    if best is None:
        return None
    distance, chunk_id, original = best
    return RankedCandidate(chunk_id, original, 1.0 / (1 + distance), DISCLOSURE_NARRATIVE)
