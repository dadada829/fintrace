"""Supplement attribution retrieval with one located disclosure candidate."""

from __future__ import annotations

import re
import unicodedata
import uuid
from typing import TYPE_CHECKING, Final

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunks import Chunk, ChunkType
from app.db.models.ingest import Document, Table, TableCell
from app.observability.logging import get_logger
from app.rag.models import Intent, ParsedQuery
from app.rag.original_pdf import read_pdf_regions
from app.rag.rrf import DISCLOSURE_NARRATIVE, RankedCandidate

if TYPE_CHECKING:
    from app.rag.hydration import OriginalSourceLoader

_logger = get_logger(__name__)
_MAX_ANCHOR_PAGES = 8
DISCLOSURE_RRF_TOP_N = 32
_WHY = re.compile(r"为什么|为何|原因|缘由")
_CAUSAL = re.compile(r"主要原因|主要系|主要由于|主要是|原因为|是由于|所致|的原因")
_REASON_COLUMN = re.compile(r"(?:同比|主要)?(?:变动|变化|增减)原因(?:说明|分析)?")
_ROW_NUMBER = re.compile(r"^(?:\(?[0-9]+[.)、]|[一二三四五六七八九十]+、)")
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
_REVENUE_FOLLOWING_CAUSE = re.compile(
    r"(?:本?报告期(?:内)?|本期|本年度|\d{4}年(?:度)?),?"
    r"(?:公司|集团|本集团|本公司)(?:实现|录得|取得|的)?营业(?:总)?收入"
    r"(?:为|达)?[0-9,.]+(?:亿元|百万元|万元|千元|元),?"
    r"(?:较上年(?:同期)?)?同比(?:增长|下降|增加|减少|下滑|上升)[0-9.]+%。"
    r"(?:主要由于|主要系|主要是|原因为)[^。；;！？]{2,}[。；;！？]"
)
_CASH_CHANGE_BREAKDOWN = re.compile(
    r"经营活动(?:(?:产生|使用)的)?现金流(?:量)?净额:"
    r"(?:本?报告期(?:内)?|本期|本年度)?(?:本公司|本集团|公司|集团)?"
    r"经营活动(?:(?:产生|使用)的)?现金净流[入出](?:为|:)?"
    r"[0-9,.]+(?:亿元|百万元|万元|千元|元),[^。；;！？]*。"
    r"主要变动(?:原因)?如下:(?:\(?[0-9]+\))?"
    r"[^。；;！？]{2,}较上年(?:同期)?(?:增加|减少)净流[入出][0-9,.]+"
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


_EXPLICIT_CAUSE = {
    "cfo_operating": (_CASH_CHANGE_BREAKDOWN,),
    "total_revenue": (
        _REVENUE_CAUSE_FIRST,
        _REVENUE_CAUSE_HEADING,
        _REVENUE_CHANGE_EXPLANATION,
        _REVENUE_FOLLOWING_CAUSE,
    ),
}


def _explicit_cause(normalized: str, metric_code: str) -> bool:
    return any(pattern.search(normalized) for pattern in _EXPLICIT_CAUSE[metric_code])


def _metric_after_reason_header(normalized: str, metric_code: str) -> bool:
    """Recognize a reason column before the metric in the page's table text."""
    metric = _METRICS[metric_code]
    return any(
        metric.search(normalized, header.end(), header.end() + 1500)
        for header in _REASON_COLUMN.finditer(normalized)
    )


def selector_cues(text: str, metric_code: str) -> tuple[bool, bool]:
    """Rank possible disclosures without treating lexical cues as evidence of coverage."""
    normalized = "".join(unicodedata.normalize("NFKC", text).split())
    if _explicit_cause(normalized, metric_code):
        return True, True
    metric = _METRICS[metric_code]
    if not metric.search(normalized):
        return False, False
    if _metric_after_reason_header(normalized, metric_code):
        return True, True
    for clause in _COMPLETE_CLAUSE.findall(normalized):
        for subject in metric.finditer(clause):
            for cause in _CAUSAL.finditer(clause, subject.end()):
                if cause.start() - subject.end() <= 160 and len(clause) - cause.end() > 2:
                    return True, True
    return True, False


def has_selector_profile(metric_code: object) -> bool:
    return isinstance(metric_code, str) and metric_code in _METRICS


async def _table_page_anchor(
    session: AsyncSession,
    *,
    doc_id: uuid.UUID,
    metric_code: str,
    original_source: OriginalSourceLoader | None,
) -> RankedCandidate | None:
    """Locate an indexed metric row on a page with an explicit explanation."""
    metric = _METRICS[metric_code]
    headings = await session.execute(
        select(TableCell.table_id, TableCell.page_no, TableCell.raw_text)
        .join(Table)
        .where(
            Table.doc_id == doc_id,
            TableCell.page_no.is_not(None),
            TableCell.raw_text.contains("原因"),
        )
    )
    headings = [
        (table_id, page, "".join(unicodedata.normalize("NFKC", raw).split()))
        for table_id, page, raw in headings
    ]
    reason_tables = {table_id for table_id, _, raw in headings if _REASON_COLUMN.fullmatch(raw)}
    pages = {
        page_no
        for _, page_no, raw in headings
        if re.match(
            rf"(?:\(?[0-9]+[.)、])?{metric.pattern}(?:变动|变化)原因",
            raw,
        )
    }
    if not (pages or reason_tables) and original_source is None:
        return None
    anchors = await session.stream(
        select(
            Chunk.chunk_id, Chunk.text, TableCell.table_id, TableCell.page_no, TableCell.raw_text
        )
        .join(
            TableCell, (Chunk.table_id == TableCell.table_id) & (Chunk.row_idx == TableCell.row_idx)
        )
        .where(
            Chunk.doc_id == doc_id,
            Chunk.chunk_type == ChunkType.ROW,
            TableCell.page_no.is_not(None),
            TableCell.raw_text.is_not(None),
        )
        .order_by(TableCell.page_no, Chunk.chunk_id)
    )
    fallback: dict[int, RankedCandidate] = {}
    heading_anchor = None
    try:
        async for chunk_id, text, table_id, page, label in anchors:
            label = "".join(unicodedata.normalize("NFKC", label).split())
            if not metric.fullmatch(_ROW_NUMBER.sub("", label)):
                continue
            candidate = RankedCandidate(chunk_id, text, 1.0, DISCLOSURE_NARRATIVE)
            if table_id in reason_tables:
                return candidate
            if page in pages and heading_anchor is None:
                heading_anchor = candidate
            if len(fallback) < _MAX_ANCHOR_PAGES:
                fallback.setdefault(page, candidate)
    finally:
        await anchors.close()
    if heading_anchor is not None:
        return heading_anchor
    if not fallback or original_source is None:
        return None
    file_hash = await session.scalar(select(Document.file_hash).where(Document.doc_id == doc_id))
    if file_hash is None or (raw := await original_source(doc_id, file_hash)) is None:
        return None
    try:
        regions = read_pdf_regions(raw, source_sha256=file_hash, pages=frozenset(fallback))
    except (ValueError, RuntimeError):
        _logger.warning("disclosure_original_page_unavailable", extra={"doc_id": str(doc_id)})
        return None
    # The PDF verifies the page nomination. Hydration still has to recover a
    # citation from the indexed row and its own source locations.
    for region in regions:
        if region.kind != "page":
            continue
        normalized = "".join(unicodedata.normalize("NFKC", region.quote).split())
        if _explicit_cause(normalized, metric_code) or _metric_after_reason_header(
            normalized, metric_code
        ):
            return fallback[region.page_no]
    return None


async def retrieve_disclosure_narrative(
    session: AsyncSession,
    *,
    doc_id: uuid.UUID,
    metric_code: str,
    original_source: OriginalSourceLoader | None = None,
) -> RankedCandidate | None:
    rows = await session.stream(
        select(Chunk.chunk_id, Chunk.text).where(
            Chunk.doc_id == doc_id, Chunk.chunk_type == ChunkType.TEXT
        )
    )
    best: tuple[int, int, uuid.UUID, str] | None = None
    async for chunk_id, original in rows:
        explicit = _explicit_cause(
            "".join(unicodedata.normalize("NFKC", original).split()), metric_code
        )
        distance = 0 if explicit else cue_distance(original, metric_code)
        if distance is None:
            continue
        candidate = (0 if explicit else 1, distance, chunk_id, original)
        if best is None or candidate[:3] < best[:3]:
            best = candidate
    if best is None or best[0] != 0:
        anchor = await _table_page_anchor(
            session, doc_id=doc_id, metric_code=metric_code, original_source=original_source
        )
        if anchor is not None or best is None:
            return anchor
    _, distance, chunk_id, original = best
    return RankedCandidate(chunk_id, original, 1.0 / (1 + distance), DISCLOSURE_NARRATIVE)
