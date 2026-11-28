"""Boundary cases for a same-filing ESEF conflict without an HTML table."""

import hashlib
from datetime import date
from decimal import Decimal

import pytest

from app.facts.models import PeriodPrecision, PeriodType
from app.ingest.models import SourceKind
from app.ingest.parser import detect_source_kind
from app.rag.esef_conflicts import _lookup
from app.rag.models import PeriodWindow

_LEI = "969500P8M3W2XX376054"
_PERIOD = PeriodWindow(
    PeriodType.DURATION, date(2021, 1, 1), date(2021, 12, 31), PeriodPrecision.EXACT
)
_SECOND = '<ix:nonFraction id="high" name="ifrs:ProfitLoss" contextRef="fy" unitRef="money"'
_RAW = f"""<html xmlns="http://www.w3.org/1999/xhtml"
 xmlns:ix="http://www.xbrl.org/2013/inlineXBRL" xmlns:x="http://www.xbrl.org/2003/instance"
 xmlns:i="http://www.xbrl.org/2003/iso4217" xmlns:ifrs="http://xbrl.ifrs.org/taxonomy/2021-03-24/ifrs-full"
 xmlns:t="http://www.xbrl.org/inlineXBRL/transformation/2020-02-12"
 xmlns:esef="http://www.esma.europa.eu/taxonomy/2021-03-24/esef_cor">
 <body><ix:header><ix:resources>
 <x:context id="fy"><x:entity><x:identifier scheme="http://standards.iso.org/iso/17442">{_LEI}</x:identifier></x:entity>
 <x:period><x:startDate>2021-01-01</x:startDate><x:endDate>2021-12-31</x:endDate></x:period></x:context>
 <x:unit id="money"><x:measure>i:EUR</x:measure></x:unit>
 </ix:resources></ix:header>
 <ix:nonFraction id="low" name="ifrs:ProfitLoss" contextRef="fy" unitRef="money"
 scale="3" decimals="-3" format="t:num-comma-decimal">1 294 027</ix:nonFraction>
 {_SECOND} scale="3" decimals="-3" format="t:num-comma-decimal">1 294 029</ix:nonFraction>
 </body></html>""".encode()


def _compare(raw: bytes, *, lei: str = _LEI, currency: str = "EUR", original: bytes | None = None):
    return _lookup(
        raw,
        source_hash=hashlib.sha256(original if original is not None else raw).hexdigest(),
        lei=lei,
        period=_PERIOD,
        currency=currency,
    )


def test_esef_conflict_preserves_exact_values_and_anchors():
    assert detect_source_kind(_RAW, "original.xhtml") is SourceKind.HTML_FILING
    assert detect_source_kind(b"<html>plain XML</html>", "original.xhtml") is SourceKind.UNKNOWN
    assert [(fact.anchor, fact.quote, fact.value, fact.quantum) for fact in _compare(_RAW)] == [
        ("low", "1 294 027", Decimal("1294027000"), Decimal("1000")),
        ("high", "1 294 029", Decimal("1294029000"), Decimal("1000")),
    ]


@pytest.mark.parametrize(
    ("needle", "replacement"),
    [
        (b"1 294 029", b"1 294 028"),
        (b"1 294 029", b"12 94 029"),
        (b'id="high"', b'id="high" style="display : none"'),
        (b'id="high"', b'id="high" target="alternate"'),
        (b'id="high"', b'id="low"'),
        (b'id="high"', b'id="high" xmlns:ifrs="https://unrelated.example/ifrs"'),
        (b'id="high"', b'id="high" xmlns:t="https://unrelated.example/transform"'),
        (b">1 294 029<", b"><span>1 294 029</span><"),
        (b"</x:entity>", b"<x:segment><member/></x:segment></x:entity>"),
        (b"</x:period>", b"</x:period><x:scenario><member/></x:scenario>"),
        (b"2021-01-01", b"2021-01-02"),
        (b"i:EUR", b"i:USD"),
        (b"</body>", b'<div id="high"/></body>'),
        (b"</html>", b"<unclosed></html>"),
    ],
)
def test_esef_incomparable_or_unverifiable_tags_do_not_block(needle, replacement):
    assert not _compare(_RAW.replace(needle, replacement))


def test_esef_ignores_mismatched_issuer_currency_and_digest():
    assert not _compare(_RAW, lei="5493001KJTIIGC8Y1R12")
    assert not _compare(_RAW, currency="USD")
    assert not _compare(_RAW, original=_RAW + b" ")
