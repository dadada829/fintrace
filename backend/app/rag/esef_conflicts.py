"""Refuse a direct numeric answer when its ESEF original disagrees with itself."""

from __future__ import annotations

import asyncio
import hashlib
import io
import re
import time
import uuid
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from xml.etree.ElementTree import Element, ParseError

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import iterparse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models.fact_jobs import EntityIdentifier
from app.db.models.ingest import Document
from app.facts.models import PeriodPrecision, PeriodType, Scope
from app.ingest.esef import INLINE_XBRL, XHTML, esef_namespace, ifrs_namespace, looks_like_esef
from app.ingest.models import SourceKind
from app.rag.evaluation import EvidenceItem, SourceType
from app.rag.hydration import (
    QUOTE_NORMALIZATION_VERSION,
    OriginalSourceLoader,
    SourceFragment,
    SourceLocator,
    normalize_quote,
    quote_hash,
)
from app.rag.models import Intent, ParsedQuery, PeriodWindow

_IX = f"{{{INLINE_XBRL}}}"
_HTML = f"{{{XHTML}}}"
_XBRLI = "{http://www.xbrl.org/2003/instance}"
_ISO_4217 = "http://www.xbrl.org/2003/iso4217"
_TRANSFORM = "http://www.xbrl.org/inlineXBRL/transformation/2020-02-12"
_ANCHOR = re.compile(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}")
_GROUP = r"[ \u00a0\u202f]"
_COMMA_NUMBER = re.compile(rf"(?:[0-9]+|[0-9]{{1,3}}(?:{_GROUP}[0-9]{{3}})+)(?:,[0-9]+)?")
_HIDDEN = re.compile(
    r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*(?:hidden|collapse))\b", re.I
)
_MAX_BYTES = 64 * 1024 * 1024
_LOCATOR_VERSION = "esef-element-id-v1"


@dataclass(frozen=True, slots=True)
class _Observation:
    anchor: str
    quote: str
    value: Decimal
    quantum: Decimal


@dataclass(frozen=True, slots=True)
class _Frame:
    node: Element
    namespaces: dict[str, str]
    hidden: bool
    body: bool
    resource: bool


def _qname(value: str, namespaces: dict[str, str]) -> tuple[str, str]:
    prefix, separator, name = value.partition(":")
    return (namespaces.get(prefix, ""), name) if separator else ("", prefix)


def _same_context(node: Element, lei: str, period: PeriodWindow) -> bool:
    entity, dates = node.find(_XBRLI + "entity"), node.find(_XBRLI + "period")
    if len(node) != 2 or entity is None or dates is None or len(entity) != 1 or len(dates) != 2:
        return False
    identifier = entity.find(_XBRLI + "identifier")
    return (
        identifier is not None
        and not len(identifier)
        and identifier.get("scheme") == "http://standards.iso.org/iso/17442"
        and (identifier.text or "").strip() == lei
        and period.period_start is not None
        and dates.findtext(_XBRLI + "startDate", "").strip() == period.period_start.isoformat()
        and dates.findtext(_XBRLI + "endDate", "").strip() == period.period_end.isoformat()
    )


def _statement_fact(
    node: Element, namespaces: dict[str, str]
) -> tuple[tuple[str, str, str], _Observation] | None:
    namespace, concept = _qname(node.get("name", ""), namespaces)
    anchor = node.get("id", "")
    scale, decimals = node.get("scale", "0"), node.get("decimals", "")
    sign = node.get("sign", "")
    quote = node.text or ""
    if (
        concept != "ProfitLoss"
        or not ifrs_namespace(namespace)
        or not _ANCHOR.fullmatch(anchor)
        or len(node)
        or node.get("target")
        or not re.fullmatch(r"-?[0-9]{1,2}", scale)
        or not re.fullmatch(r"-?[0-9]{1,2}|INF", decimals)
        or sign not in {"", "-"}
        or node.get("{http://www.w3.org/2001/XMLSchema-instance}nil") not in (None, "false", "0")
        or _qname(node.get("format", ""), namespaces) != (_TRANSFORM, "num-comma-decimal")
        or len(quote) > 48
        or not _COMMA_NUMBER.fullmatch(quote.strip())
    ):
        return None
    number = re.sub(_GROUP, "", quote.strip()).replace(",", ".")
    if len(number.replace(".", "")) > 24:
        return None
    value = Decimal(sign + number).scaleb(int(scale))
    quantum = Decimal(0) if decimals == "INF" else Decimal(1).scaleb(-int(decimals))
    return (
        (namespace, node.get("contextRef", ""), node.get("unitRef", "")),
        _Observation(anchor, quote, value, quantum),
    )


def _observations(
    raw: bytes, *, lei: str, period: PeriodWindow, currency: str
) -> tuple[_Observation, ...]:
    """Compare tagged values in the same undimensioned context, inside one XHTML."""
    ids: Counter[str] = Counter()
    contexts: set[str] = set()
    units: set[str] = set()
    measures: set[Element] = set()
    groups: dict[tuple[str, str, str], list[_Observation]] = {}
    scope: list[_Frame] = []
    pending: dict[str, str] = {}
    for event, item in iterparse(
        io.BytesIO(raw), events=("start-ns", "start", "end"), forbid_dtd=True
    ):
        if event == "start-ns":
            prefix, uri = item
            pending[prefix] = uri
            continue
        node = item
        if event == "start":
            parent = scope[-1] if scope else None
            if parent is None and (
                node.tag != _HTML + "html" or not any(map(esef_namespace, pending.values()))
            ):
                return ()
            parent_namespaces = parent.namespaces if parent else {}
            namespaces = parent_namespaces | pending if pending else parent_namespaces
            pending.clear()
            hidden = (
                bool(parent and parent.hidden)
                or node.tag in {_IX + "hidden", _IX + "header", _HTML + "script", _HTML + "style"}
                or "hidden" in node.attrib
                or bool(_HIDDEN.search(node.get("style", "")))
            )
            resource = bool(parent and parent.resource) or (
                bool(parent and parent.node.tag == _IX + "resources")
                and node.tag in {_XBRLI + "context", _XBRLI + "unit"}
            )
            body = bool(parent and parent.body) or node.tag == _HTML + "body"
            scope.append(_Frame(node, namespaces, hidden, body, resource))
            if anchor := node.get("id"):
                ids[anchor] += 1
            continue
        frame = scope.pop()
        namespaces, hidden, body, resource = (
            frame.namespaces,
            frame.hidden,
            frame.body,
            frame.resource,
        )
        anchor = node.get("id", "")
        if resource and node.tag == _XBRLI + "context" and _same_context(node, lei, period):
            contexts.add(anchor)
        elif resource and node.tag == _XBRLI + "measure" and not len(node):
            if _qname((node.text or "").strip(), namespaces) == (_ISO_4217, currency):
                measures.add(node)
        elif resource and node.tag == _XBRLI + "unit" and len(node) == 1 and node[0] in measures:
            measures.remove(node[0])
            units.add(anchor)
        elif (
            node.tag == _IX + "nonFraction"
            and body
            and not hidden
            and (result := _statement_fact(node, namespaces))
        ):
            key, observation = result
            groups.setdefault(key, []).append(observation)
        if scope and not (resource and scope[-1].resource):
            # Keep a fact's real child count, and only retain the full XML for resources.
            if scope[-1].node.tag != _IX + "nonFraction":
                scope[-1].node.remove(node)
            node.clear()
    for (_, context, unit), observations in groups.items():
        if context not in contexts or unit not in units or ids[context] != 1 or ids[unit] != 1:
            continue
        distinct = [obs for obs in observations if ids[obs.anchor] == 1]
        if len(distinct) < 2:
            continue
        low = min(distinct, key=lambda obs: (obs.value, -obs.quantum))
        high = max(distinct, key=lambda obs: (obs.value, obs.quantum))
        tolerance = max(
            Decimal("0.000001") * max(abs(low.value), abs(high.value)),
            (low.quantum + high.quantum) / 2,
        )
        if high.value - low.value > tolerance:
            return low, high
    return ()


def _lookup(
    raw: bytes, *, source_hash: str, lei: str, period: PeriodWindow, currency: str
) -> tuple[_Observation, ...]:
    if (
        len(raw) > _MAX_BYTES
        or not looks_like_esef(raw)
        or hashlib.sha256(raw).hexdigest() != source_hash
    ):
        return ()
    try:
        return _observations(raw, lei=lei, period=period, currency=currency)
    except (ParseError, DefusedXmlException):
        return ()


async def find_esef_conflicts(
    sessions: async_sessionmaker[AsyncSession],
    parsed: ParsedQuery,
    *,
    parser_version: str,
    deadline: float,
    original_source: OriginalSourceLoader | None,
) -> tuple[EvidenceItem, ...]:
    c = parsed.constraints
    period = c.period
    if (
        original_source is None
        or parsed.intent is not Intent.FACT_QUERY
        or parsed.unsupported_expression
        or c.metric_code != "net_income"
        or c.scope is not Scope.CONSOLIDATED
        or c.entity_id is None
        or c.currency is None
        or period is None
        or period.period_type is not PeriodType.DURATION
        or period.period_start is None
        or period.precision is not PeriodPrecision.EXACT
        or len(c.allowed_doc_ids) != 1
    ):
        return ()
    (doc_id,) = c.allowed_doc_ids
    try:
        async with asyncio.timeout(max(0, deadline - time.monotonic())):
            async with sessions() as session:
                document = await session.get(Document, doc_id)
                if (
                    document is None
                    or document.source_kind is not SourceKind.HTML_FILING
                    or not (document.filename or "").lower().endswith(".xhtml")
                    or document.byte_size > _MAX_BYTES
                ):
                    return ()
                leis = await session.scalars(
                    select(EntityIdentifier.value).where(
                        EntityIdentifier.namespace == "lei",
                        EntityIdentifier.entity_id == c.entity_id,
                    )
                )
                registered = leis.all()
                if len(registered) != 1:
                    return ()
            raw = await original_source(doc_id, document.file_hash)
            if raw is None:
                return ()
            observations = await asyncio.to_thread(
                _lookup,
                raw,
                source_hash=document.file_hash,
                lei=registered[0],
                period=period,
                currency=c.currency,
            )
    except TimeoutError:
        return ()
    items = []
    for obs in observations:
        normalized = normalize_quote(obs.quote)
        fragment = SourceFragment(
            doc_id=doc_id,
            document_hash=document.file_hash,
            source_version=document.version,
            parser_version=parser_version,
            locator_version=_LOCATOR_VERSION,
            quote_normalization_version=QUOTE_NORMALIZATION_VERSION,
            quote=obs.quote,
            quote_normalized=normalized,
            quote_hash=quote_hash(normalized),
            locators=(SourceLocator(source_anchor=f"#{obs.anchor}"),),
        )
        items.append(
            EvidenceItem(
                evidence_id=uuid.uuid5(doc_id, f"{_LOCATOR_VERSION}#{obs.anchor}"),
                source_type=SourceType.NARRATIVE,
                source_fragments=(fragment,),
            )
        )
    return tuple(items)
