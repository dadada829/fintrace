"""真实发行人详情页的日期／原件绑定；变体只作故障注入。"""

# ruff: noqa: S101 -- 本文件为独立pytest证据用例，断言由pytest执行。

import gzip
from pathlib import Path

import pytest
from scripts.p5_primary_publication_followup import PAGES, Page, publication

BASE = Path(__file__).resolve().parent


def load(ticker):
    raw = gzip.decompress((BASE / f"{ticker.lower()}-issuer-page.html.gz").read_bytes()).decode()
    page = Page()
    page.feed(raw)
    return raw, page


@pytest.mark.parametrize("ticker", ["S", "RBRK"])
def test_real_dated_details_bind_their_actual_pdf(ticker):
    _, page = load(ticker)
    url = next(r["pdf"] for r in page.records.values() if r.get("form") == "10-K")
    assert publication(page, PAGES[ticker], url) == "2026-03-19"


def test_current_annual_gallery_does_not_invent_a_date():
    _, page = load("OKTA")
    assert (
        publication(
            page,
            PAGES["OKTA"],
            "https://s205.q4cdn.com/566291348/files/doc_financials/2026/ar/Okta-Proxy-Statement-and-Annual-Report-2026.pdf",
        )
        is None
    )


def test_same_date_different_pdf_is_not_the_selected_original():
    _, page = load("S")
    assert publication(page, PAGES["S"], "https://example.invalid/another.pdf") is None


def test_footer_date_cannot_replace_the_specific_filing_date():
    raw, page = load("S")
    url = next(r["pdf"] for r in page.records.values() if r.get("form") == "10-K")
    modified = Page()
    modified.feed(raw.replace("03/19/2026", "03/20/2026") + "<footer>03/19/2026</footer>")
    assert publication(modified, PAGES["S"], url) is None


def test_conflicting_filing_dates_rejected():
    _, page = load("S")
    row = next(r for r in page.records.values() if r.get("form") == "10-K")
    page.records["fault-injection"] = row | {"date": "03/20/2026"}
    with pytest.raises(ValueError, match="冲突"):
        publication(page, PAGES["S"], row["pdf"])
