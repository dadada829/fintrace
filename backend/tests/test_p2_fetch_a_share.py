"""A 股评测样本下载必须锁定 2024 年正式年报，而非摘要或修订件。"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.p2_fetch_a_share import (  # noqa: E402
    SEARCH_YEAR,
    TARGETS,
    _annual_disclosure_range,
    _download_verified_pdf,
    _pick_annual_report,
    _pick_quarterly_report,
)


def test_accuracy_cohort_has_ten_distinct_a_share_issuers() -> None:
    stocks = [stock for stock, _column, _company, _note in TARGETS]

    assert len(stocks) == 10
    assert len(set(stocks)) == 10
    assert SEARCH_YEAR == "2024"


def test_annual_report_year_searches_following_disclosure_calendar_year() -> None:
    assert _annual_disclosure_range("2023") == "2024-01-01~2024-12-31"
    assert _annual_disclosure_range("2024") == "2025-01-01~2025-12-31"


def test_pick_report_rejects_wrong_year_summary_restatement_and_other_issuer() -> None:
    announcements = [
        {
            "secCode": "000001",
            "announcementTitle": "平安银行2023年年度报告",
            "adjunctUrl": "2023.pdf",
        },
        {
            "secCode": "000001",
            "announcementTitle": "平安银行2024年年度报告摘要",
            "adjunctUrl": "summary.pdf",
        },
        {
            "secCode": "000001",
            "announcementTitle": "平安银行2024年年度报告（修订版）",
            "adjunctUrl": "restated.pdf",
        },
        {
            "secCode": "600519",
            "announcementTitle": "贵州茅台2024年年度报告",
            "adjunctUrl": "other-issuer.pdf",
        },
        {
            "secCode": "000001",
            "announcementTitle": "平安银行2024年年度报告",
            "adjunctUrl": "official.pdf",
        },
    ]

    picked = _pick_annual_report(announcements, "000001", report_year="2024")

    assert picked == {
        "title": "平安银行2024年年度报告",
        "url": "https://static.cninfo.com.cn/official.pdf",
    }


def test_pick_quarterly_report_requires_exact_year_quarter_and_official_issuer() -> None:
    announcements = [
        {
            "secCode": "000001",
            "announcementTitle": "平安银行2024年第三季度报告",
            "adjunctUrl": "q3.pdf",
        },
        {
            "secCode": "000001",
            "announcementTitle": "平安银行2023年第一季度报告",
            "adjunctUrl": "old-q1.pdf",
        },
        {
            "secCode": "000001",
            "announcementTitle": "平安银行2024年第一季度报告摘要",
            "adjunctUrl": "summary.pdf",
        },
        {
            "secCode": "600519",
            "announcementTitle": "贵州茅台2024年第一季度报告",
            "adjunctUrl": "other.pdf",
        },
        {
            "secCode": "000001",
            "announcementTitle": "平安银行2024年第一季度报告",
            "adjunctUrl": "official-q1.pdf",
        },
    ]

    picked = _pick_quarterly_report(announcements, "000001", report_year="2024", quarter=1)

    assert picked == {
        "title": "平安银行2024年第一季度报告",
        "url": "https://static.cninfo.com.cn/official-q1.pdf",
    }


class _MockResponse:
    def __init__(self, chunks: list[bytes], error: Exception | None = None) -> None:
        self.chunks = chunks
        self.error = error

    def __enter__(self) -> _MockResponse:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def raise_for_status(self) -> None:
        return None

    def iter_bytes(self):
        yield from self.chunks
        if self.error is not None:
            raise self.error


class _MockClient:
    def __init__(self, response: _MockResponse) -> None:
        self.response = response

    def __enter__(self) -> _MockClient:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def stream(self, method: str, url: str) -> _MockResponse:
        assert method == "GET"
        assert url == "https://example.test/report.pdf"
        return self.response


def test_download_verified_pdf_publishes_valid_file_and_digest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    payload = b"%PDF-1.7\nbody\n%%EOF\n"
    response = _MockResponse([payload[:10], payload[10:]])
    monkeypatch.setattr(
        "scripts.p2_fetch_a_share.httpx.Client", lambda **_kwargs: _MockClient(response)
    )
    destination = tmp_path / "report.pdf"

    size, digest = _download_verified_pdf("https://example.test/report.pdf", destination)

    assert size == len(payload)
    assert digest == hashlib.sha256(payload).hexdigest()
    assert destination.read_bytes() == payload
    assert list(tmp_path.glob(".*.part")) == []


@pytest.mark.parametrize(
    ("chunks", "error", "message"),
    [
        ([b"<html>not a PDF</html>"], None, "不是 PDF"),
        ([b"%PDF-1.7\ntruncated"], None, "缺少结束标记"),
        ([b"%PDF-1.7\npartial"], httpx.ReadError("stream interrupted"), "stream interrupted"),
    ],
)
def test_failed_download_keeps_existing_pdf_and_cleans_temp_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    chunks: list[bytes],
    error: Exception | None,
    message: str,
) -> None:
    response = _MockResponse(chunks, error)
    monkeypatch.setattr(
        "scripts.p2_fetch_a_share.httpx.Client", lambda **_kwargs: _MockClient(response)
    )
    destination = tmp_path / "report.pdf"
    destination.write_bytes(b"previous-valid-pdf")

    with pytest.raises((RuntimeError, httpx.ReadError), match=message):
        _download_verified_pdf("https://example.test/report.pdf", destination)

    assert destination.read_bytes() == b"previous-valid-pdf"
    assert list(tmp_path.glob(".*.part")) == []
