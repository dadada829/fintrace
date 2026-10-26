"""实际控制上下文的日期、主体指向及未批准状态防错。"""

# 固定目录先进入路径；assert 仅用于本测试。
# ruff: noqa: S101

import copy
import socket
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import BASE, PRIVATE, SOURCE_LIST, build, load, source_bytes, validate_status


def test_four_actual_originals_fourteen_claims_and_eleven_rendered_pages():
    with patch.object(socket.socket, "connect", side_effect=ValueError("禁止网络")):
        records = build()
    assert records == load(BASE / "source-records.json")
    assert len(records) == 14
    assert {r["ticker"] for r in records if r["kind"] == "consolidation"} == {
        "S",
        "RBRK",
        "OKTA",
        "CRWD",
    }
    assert len({(r["ticker"], b["page_no"]) for r in records for b in r["blocks"]}) == 11
    assert sum(len(r["blocks"]) for r in records) == 15


@pytest.mark.parametrize(
    "field,value",
    [
        ("economic_group", "SEC-example"),
        ("ultimate_control_verified", True),
        ("human_verified", True),
        ("profile_receipt_issued", True),
    ],
)
def test_source_context_cannot_be_promoted_into_group_or_human_approval(field, value):
    record = copy.deepcopy(load(BASE / "source-records.json")[0])
    record[field] = value
    with pytest.raises(ValueError, match="最终控制"):
        validate_status(record)


def test_protected_subject_is_rejected_before_opening_original():
    source = load(SOURCE_LIST)[0]
    with (
        patch.object(Path, "read_bytes", side_effect=AssertionError("不能读正文")),
        pytest.raises(ValueError, match="保护主体"),
    ):
        source_bytes(source, {source["entity_key"]}, {"documents": []})


def test_unregistered_body_is_rejected_before_opening_original():
    source = load(SOURCE_LIST)[0]
    with (
        patch.object(Path, "read_bytes", side_effect=AssertionError("不能读正文")),
        pytest.raises(ValueError, match="曝光"),
    ):
        source_bytes(source, set(), {"documents": []})


def test_okta_proxy_date_does_not_replace_fiscal_year_date():
    records = load(BASE / "source-records.json")
    annual = next(r for r in records if r["ticker"] == "OKTA" and r["kind"] == "voting_context")
    proxy = next(r for r in records if r["kind"] == "proxy_date")
    assert annual["as_of"] == "2026-01-31"
    assert proxy["as_of"] == "2026-04-01"
    assert annual["source_sha256"] == proxy["source_sha256"]
    assert annual["economic_group"] is proxy["economic_group"] is None


def test_investor_footnote_control_subject_is_not_assigned_to_issuer():
    record = next(
        r for r in load(BASE / "source-records.json") if r["kind"] == "investor_control_context"
    )
    assert record["anchor"] == "with respect to FMR LLC"
    assert record["economic_group"] is None and not record["ultimate_control_verified"]


def test_crowdstrike_conversion_and_record_holders_are_different_claims():
    records = load(BASE / "source-records.json")
    conversion = next(r for r in records if r["kind"] == "conversion_context")
    holders = next(r for r in records if r["kind"] == "record_holder_context")
    assert conversion["ticker"] == holders["ticker"] == "CRWD"
    assert conversion["as_of"] == "2024-12-11" and holders["as_of"] == "2026-01-31"
    assert not conversion["profile_receipt_issued"] and not holders["ultimate_control_verified"]


def test_full_blocks_remain_private_and_public_anchors_are_short():
    records = load(BASE / "source-records.json")
    assert (PRIVATE / "full-source-blocks.json").is_file()
    assert all("raw_text" not in b for r in records for b in r["blocks"])
    for ticker in {r["ticker"] for r in records}:
        assert sum(len(r["anchor"].split()) for r in records if r["ticker"] == ticker) <= 25
