"""Supplement attribution retrieval with one located narrative candidate."""

from __future__ import annotations

import re
import unicodedata
import uuid
from typing import Final

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunks import Chunk, ChunkType
from app.rag.models import Intent, ParsedQuery
from app.rag.rrf import DISCLOSURE_NARRATIVE, RankedCandidate

_WHY = re.compile(r"为什么|为何|原因|缘由")
_CAUSAL = re.compile(r"主要原因|主要系|主要由于|主要是|原因为|是由于|所致|的原因")
_COMPLETE_CLAUSE = re.compile(r"[^。；;！？]+[。；;！？]")
_REVENUE_CAUSE_FIRST = re.compile(
    r"受[^。；;！？]{2,80}(?:影响|带动|推动),(?:\d{4}年,)?"
    r"(?:公司|集团)(?:实现|录得|取得)营业(?:总)?收入"
    r"[^。；;！？]{0,60}(?:增长|下降|增加|减少|下滑|上升)"
)
_REVENUE_CAUSE_HEADING = re.compile(
    r"(?:营业(?:总)?收入|(?:公司|集团)(?:实现|录得|取得)收入)"
    r"[^。；;！？]{0,95}[。；;]?收入(?:同比)?(?:增长|下降|增加|减少)(?:的)?原因"
    r"(?:在于|是|:):?(?:\([0-9]+\))?[\u4e00-\u9fff]{2,}"
)
_REVENUE_CHANGE_EXPLANATION = re.compile(
    r"营业(?:总)?收入变动原因说明:(?:主要(?:是|因|系)|原因为)"
    r"[^。；;！？]{2,}"
)
_METRICS: Final = {
    "cfo_operating": re.compile(
        r"经营活动(?:(?:产生|使用)的)?(?:现金净流[入出]|现金流量净额|现金流净额|现金流量|现金流)"
    ),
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


def _explicit_revenue_cause(text: str) -> bool:
    normalized = unicodedata.normalize("NFKC", text)
    return bool(
        _REVENUE_CAUSE_FIRST.search(normalized)
        or _REVENUE_CAUSE_HEADING.search(normalized)
        or _REVENUE_CHANGE_EXPLANATION.search(normalized)
    )


def selector_cues(text: str, metric_code: str) -> tuple[bool, bool]:
    """Rank possible disclosures without treating lexical cues as evidence of coverage."""
    normalized = "".join(text.split())
    if metric_code == "total_revenue" and _explicit_revenue_cause(normalized):
        return True, True
    metric = _METRICS[metric_code]
    if not metric.search(normalized):
        return False, False
    for clause in _COMPLETE_CLAUSE.findall(normalized):
        for subject in metric.finditer(clause):
            for cause in _CAUSAL.finditer(clause, subject.end()):
                if cause.start() - subject.end() <= 160 and len(clause) - cause.end() > 2:
                    return True, True
    return True, False


def has_selector_profile(metric_code: object) -> bool:
    return isinstance(metric_code, str) and metric_code in _METRICS


async def retrieve_disclosure_narrative(
    session: AsyncSession, *, doc_id: uuid.UUID, metric_code: str
) -> RankedCandidate | None:
    rows = await session.stream(
        select(Chunk.chunk_id, Chunk.text).where(
            Chunk.doc_id == doc_id, Chunk.chunk_type == ChunkType.TEXT
        )
    )
    best: tuple[int, int, uuid.UUID, str] | None = None
    async for chunk_id, original in rows:
        explicit = metric_code == "total_revenue" and _explicit_revenue_cause(
            "".join(original.split())
        )
        distance = 0 if explicit else cue_distance(original, metric_code)
        if distance is None:
            continue
        candidate = (0 if explicit else 1, distance, chunk_id, original)
        if best is None or candidate[:3] < best[:3]:
            best = candidate
    if best is None:
        return None
    _, distance, chunk_id, original = best
    return RankedCandidate(chunk_id, original, 1.0 / (1 + distance), DISCLOSURE_NARRATIVE)
