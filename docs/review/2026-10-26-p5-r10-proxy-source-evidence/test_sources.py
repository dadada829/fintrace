"""冻结真实失败、拒绝来源替换及缓存重放；不发送网络请求。"""
# ruff: noqa: S101

import copy
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect import BASE, PREP, ROSTER, checked_url, collect, document_text, guard, load
from issuer_source import collect_issuer


def test_actual_issuer_failure_is_separate_and_not_retried():
    with patch("urllib.request.build_opener", side_effect=AssertionError("不能重试")):
        receipt = collect_issuer()
    assert receipt["status"] == 403
    assert receipt["attempts"] == 1
    assert not receipt["validated_complete_original"]
    assert not receipt["sec_byte_equivalence_verified"]
    assert receipt["landing_url"] == "https://ir.crowdstrike.com/annual-meeting/"


def test_actual_four_failures_are_frozen_without_network():
    metadata = load(PREP / "filing-metadata.json")
    with patch("urllib.request.build_opener", side_effect=AssertionError("不能重试")):
        guard()
        receipts = [collect(ticker, metadata[ticker]["proxy_candidates"][0]) for ticker in ROSTER]
    assert receipts == load(BASE / "acquisition.json")
    assert len(receipts) == 4
    assert all(
        r["status"] == 403 and r["attempts"] == 1 and r["automatic_retries"] == 0 for r in receipts
    )
    assert all(
        not r["validated_complete_original"]
        and not r["content_exposed"]
        and not r["profile_approved"]
        and not r["runtime_ingested"]
        for r in receipts
    )
    assert all("sha256" not in r and "local_path" not in r for r in receipts)


@pytest.mark.parametrize(
    "field,value",
    [
        ("url", "https://example.com/proxy.htm"),
        ("primary_document", "../proxy.htm"),
        ("accession", "../0001583708-26-000031"),
        ("form", "10-K"),
    ],
)
def test_tampered_source_is_rejected(field, value):
    filing = copy.deepcopy(load(PREP / "filing-metadata.json")["S"]["proxy_candidates"][0])
    filing[field] = value
    with pytest.raises(ValueError):
        checked_url("S", filing)


def test_receipt_cannot_be_rebound_to_changed_date():
    filing = copy.deepcopy(load(PREP / "filing-metadata.json")["S"]["proxy_candidates"][0])
    filing["filing_date"] = "2026-05-14"
    with (
        patch("urllib.request.build_opener", side_effect=AssertionError("不能重试")),
        pytest.raises(ValueError, match="缓存收据"),
    ):
        collect("S", filing)


def test_html_text_does_not_include_scripts_or_styles():
    assert (
        document_text(
            b'<meta charset="utf-8"><p>SCHEDULE 14A</p><script>fake owner</script>'
            b"<style>fake votes</style><p>SentinelOne &amp; Inc.</p>"
        )
        == "SCHEDULE 14A SentinelOne & Inc."
    )
