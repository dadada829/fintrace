"""Reconcile a PDF statement's revenue line with totals in its own disclosures."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from itertools import pairwise

import pymupdf

from app.ingest.normalize import parse_number
from app.rag.original_pdf import OriginalPdfRegion
from app.rag.original_source import require_source_digest

RECONCILABLE_REVENUE_LABELS = frozenset({"revenue", "net sales"})
_YEAR = r"(?:19|20)\d{2}"
_VALUE = r"\$?\s*(?:\(?\d[\d,.]*\)?|[—–])"
_DISAGGREGATION = re.compile(
    rf"\bdisaggregation of revenue\b.{{0,180}}?\(in millions\)\s+"
    rf"(?P<years>{_YEAR}\s+{_YEAR}(?:\s+{_YEAR})?)"
    rf"\s+revenue from contracts with customers(?P<contracts>(?:\s+{_VALUE}){{2,3}})"
    rf"\s+lease revenue(?P<leases>(?:\s+{_VALUE}){{2,3}})"
    rf"\s+total(?P<totals>(?:\s+{_VALUE}){{2,3}})(?![\d,.])",
    re.I,
)
_SEGMENTS = re.compile(
    r"\bsummarized financial information for our segments is presented below\b"
    r".{0,350}?\btotal \(in millions\) net revenue:\s+(?P<rows>.{20,400}?)"
    r"(?=\s+operating income\b)",
    re.I,
)


@dataclass(frozen=True, slots=True)
class RevenueReconciliation:
    values: tuple[tuple[int, Decimal], ...]
    source: OriginalPdfRegion


def _numbers(text: str) -> list[Decimal]:
    result = []
    for token in re.findall(_VALUE, text):
        val = parse_number(token)
        if val is None:
            if token.strip().removeprefix("$").strip() not in {"—", "–"}:
                return []
            val = Decimal(0)
        result.append(val)
    return result


def _disaggregated(match: re.Match[str]) -> tuple[tuple[int, Decimal], ...]:
    years = [int(year) for year in match["years"].split()]
    contracts, leases, totals = (_numbers(match[key]) for key in ("contracts", "leases", "totals"))
    if len(years) == len(contracts) == len(leases) == len(totals) and all(
        first + second == total
        for first, second, total in zip(contracts, leases, totals, strict=True)
    ):
        return tuple(zip(years, totals, strict=True))
    return ()


def _segmented(match: re.Match[str]) -> tuple[tuple[int, Decimal], ...]:
    remaining = match["rows"].strip()
    # Years are row labels. Each row must contain the same number of amounts,
    # including its terminal total, and reconcile exactly at displayed scale.
    parts = re.split(rf"(?:^|\s)({_YEAR})(?=\s)", remaining)
    if parts[0] or len(parts) not in (5, 7, 9):
        return ()
    values = []
    width = None
    for year, amounts in zip(parts[1::2], parts[2::2], strict=True):
        if not re.fullmatch(rf"(?:\s+{_VALUE}){{3,8}}\s*", amounts):
            return ()
        numeric = _numbers(amounts)
        if width is None:
            width = len(numeric)
        if len(numeric) != width or len(numeric) < 3 or sum(numeric[:-1]) != numeric[-1]:
            return ()
        values.append((int(year), numeric[-1]))
    return tuple(values)


@lru_cache(maxsize=32)
def read_revenue_reconciliations(
    data: bytes, *, source_sha256: str
) -> tuple[RevenueReconciliation, ...]:
    require_source_digest(data, source_sha256)
    evidence = []
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        for page_no, page in enumerate(pdf, 1):
            source = " ".join(page.get_text().split())
            for pattern, extract in ((_DISAGGREGATION, _disaggregated), (_SEGMENTS, _segmented)):
                for match in pattern.finditer(source):
                    values = extract(match)
                    years = [year for year, _ in values]
                    if len(years) < 2 or any(b != a - 1 for a, b in pairwise(years)):
                        continue
                    evidence.append(
                        RevenueReconciliation(
                            values,
                            OriginalPdfRegion(page_no, tuple(page.rect), match[0], "page"),
                        )
                    )
    return tuple(evidence)
