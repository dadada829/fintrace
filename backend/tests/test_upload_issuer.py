"""上传主体的强标识、歧义及拒绝猜测边界。"""

import hashlib
import json

import pytest

from app.facts.issuer import IssuerCatalog, canonical_cik, identify_issuer
from app.ingest.models import PageData, ParseResult, SourceKind
from app.ingest.normalize import normalize_text


def sec(ciks=("0000320193",), names=("Apple Inc.",)):
    tags = "".join(
        f'<ix:nonNumeric name="dei:EntityCentralIndexKey">{c}</ix:nonNumeric>' for c in ciks
    )
    tags += "".join(
        f'<ix:nonNumeric name="dei:EntityRegistrantName">{n}</ix:nonNumeric>' for n in names
    )
    return (
        '<html xmlns:dei="http://xbrl.sec.gov/dei/2025" '
        'xmlns:ix="http://www.xbrl.org/2013/inlineXBRL">' + tags + "</html>"
    ).encode()


def test_cik_normalizes_leading_zeros_and_preserves_registrant():
    result = identify_issuer(sec(("0000320193", "320193")), ParseResult(SourceKind.HTML_FILING))
    assert result.identity.value == "320193"
    assert result.identity.name == "Apple Inc."


@pytest.mark.parametrize("value", ["0", "0000000000", "12x", "1.5", "１２３", "12345678901"])
def test_invalid_cik_is_not_guessed(value):
    with pytest.raises(ValueError):
        canonical_cik(value)


@pytest.mark.parametrize(
    "raw", [sec(("320193", "789019")), sec(names=("Apple", "Microsoft")), sec(("bad",))]
)
def test_conflicts_remain_pending(raw):
    result = identify_issuer(raw, ParseResult(SourceKind.HTML_FILING))
    assert result.identity is None and result.reason == "issuer_conflict"


def test_script_or_unrelated_namespace_cannot_bind_issuer():
    raw = (
        b'<html xmlns:fake="https://example.com"><script>'
        b'<ix:nonnumeric name="dei:EntityCentralIndexKey">320193</ix:nonnumeric></script>'
        b'<ix:nonnumeric name="fake:EntityCentralIndexKey">789019</ix:nonnumeric></html>'
    )
    assert identify_issuer(raw, ParseResult(SourceKind.HTML_FILING)).identity is None


def test_xbrl_identifier_namespace_must_be_real_instance_namespace():
    raw = (
        b'<html xmlns:x="https://example.com">'
        b'<x:identifier scheme="http://www.sec.gov/CIK">320193</x:identifier></html>'
    )
    assert identify_issuer(raw, ParseResult(SourceKind.HTML_FILING)).identity is None


def test_pdf_explicit_cik_can_match_existing_company_without_guessing_name():
    parsed = ParseResult(
        SourceKind.NATIVE_PDF, pages=[PageData(1, text="FORM 10-K\nCIK: 0000320193")]
    )
    result = identify_issuer(b"%PDF-", parsed)
    assert result.identity.value == "320193"
    assert result.identity.name is None


def test_pdf_identifier_in_body_or_beyond_issuer_pages_is_not_an_issuer():
    parsed = ParseResult(
        SourceKind.NATIVE_PDF,
        pages=[PageData(i, text="Annual report") for i in range(1, 6)]
        + [PageData(6, text="CIK: 320193")],
    )
    assert identify_issuer(b"%PDF-", parsed).identity is None


def test_a_share_code_and_exchange_are_required_together():
    parsed = ParseResult(
        SourceKind.NATIVE_PDF,
        pages=[
            PageData(
                1,
                text="证券代码：600519\n股票上市交易所：上海证券交易所\n公司中文名称：贵州茅台酒股份有限公司",
            )
        ],
    )
    result = identify_issuer(b"%PDF-", parsed)
    assert (result.identity.namespace, result.identity.value) == ("cn-sse", "600519")
    assert result.identity.name == "贵州茅台酒股份有限公司"


@pytest.mark.parametrize(
    "text",
    [
        "证券代码：600519",
        "公司中文名称：贵州茅台酒股份有限公司",
        "证券代码：600519 000001\n上市交易所：上海证券交易所\n证券代码：000001",
    ],
)
def test_pdf_name_or_ambiguous_code_does_not_bind(text):
    result = identify_issuer(
        b"%PDF-", ParseResult(SourceKind.NATIVE_PDF, pages=[PageData(1, text=text)])
    )
    assert result.identity is None


def catalog(rows=None):
    raw = json.dumps(
        rows or {"0": {"cik_str": 320193, "title": "APPLE INC.", "ticker": "AAPL"}}
    ).encode()
    return IssuerCatalog(raw, hashlib.sha256(raw).hexdigest())


def cover(name="Apple Inc.", ticker="AAPL"):
    return (
        f"FORM 10-K\nCommission File Number: 001-00000\n{name}\n"
        "(Exact name of registrant as specified in its charter)\n"
        f"Trading Symbol(s)\n{ticker}\nNasdaq\n"
        "Securities registered pursuant to Section 12(g)"
    )


@pytest.mark.parametrize("normalized", [False, True])
def test_pdf_formal_name_and_security_resolve_from_versioned_local_catalog(normalized):
    text = normalize_text(cover()) if normalized else cover()
    parsed = ParseResult(SourceKind.NATIVE_PDF, pages=[PageData(1, text=text)])
    result = identify_issuer(b"%PDF-", parsed, catalog=catalog())
    assert result.identity.value == "320193"
    assert result.reason == "catalog_name_and_security"
    assert any(e.kind == "catalog-sha256" for e in result.evidence)


def test_bound_annual_cover_after_proxy_is_found():
    parsed = ParseResult(
        SourceKind.NATIVE_PDF,
        pages=[PageData(1, text="Proxy statement"), PageData(88, text=cover())],
    )
    assert identify_issuer(b"%PDF-", parsed, catalog=catalog()).identity.value == "320193"


@pytest.mark.parametrize(
    "text", [cover(ticker="MSFT"), cover(name="Apple Holdings Inc."), "Peer Apple Inc. AAPL Nasdaq"]
)
def test_only_name_or_wrong_security_or_body_mentions_do_not_bind(text):
    parsed = ParseResult(SourceKind.NATIVE_PDF, pages=[PageData(1, text=text)])
    assert identify_issuer(b"%PDF-", parsed, catalog=catalog()).identity is None


def test_catalog_hash_and_ambiguous_mapping_are_rejected():
    with pytest.raises(ValueError, match="摘要"):
        IssuerCatalog(b"{}", "0" * 64)
    directory = catalog(
        {
            "0": {"cik_str": 1, "title": "Apple Inc.", "ticker": "AAPL"},
            "1": {"cik_str": 2, "title": "Apple Inc.", "ticker": "AAPL"},
        }
    )
    parsed = ParseResult(SourceKind.NATIVE_PDF, pages=[PageData(1, text=cover())])
    result = identify_issuer(b"%PDF-", parsed, catalog=directory)
    assert result.identity is None and result.reason == "issuer_conflict"
