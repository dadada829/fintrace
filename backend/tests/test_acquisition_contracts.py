"""Report identity and bounded metadata discovery, using real captured development responses."""

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from app.acquisition.cninfo import CninfoDiscovery
from app.acquisition.contracts import (
    AcquisitionRequest,
    SourcePolicy,
    annual_title,
    select_candidate,
)

FIXTURES = Path(__file__).parent / "fixtures/acquisition"


def request(code="600519", namespace="cn-sse", as_of=None):
    return AcquisitionRequest(
        request_id=uuid.uuid4(),
        issuer={"namespace": namespace, "value": code},
        fiscal_year=2024,
        as_of=as_of,
    )


def test_cutoff_is_frozen_and_must_have_timezone():
    accepted = datetime(2026, 11, 8, tzinfo=UTC)
    assert request().freeze(accepted).as_of == accepted
    with pytest.raises(ValidationError):
        request(as_of=datetime(2026, 11, 8))


@pytest.mark.parametrize(
    "title, expected",
    [
        ("贵州茅台2024年年度报告", (2024, "annual_full", "zh")),
        ("2024 年年度报告（修订版）", (2024, "annual_full", "zh")),
        ("2024年年度报告摘要", (2024, "other", "zh")),
        ("关于2024年年度报告更正公告", (2024, "other", "zh")),
        ("2024年年度报告（英文版）", (2024, "annual_full", "other")),
        ("2024年度审计报告", (None, "other", "zh")),
    ],
)
def test_report_title_boundaries(title, expected):
    assert annual_title(title) == expected


async def discover(tmp_path, code, namespace, *, limit=12, as_of=None):
    calls = []

    def handler(req):
        kind = "issuer" if "topSearch" in str(req.url) else "announcements"
        calls.append(kind)
        body = json.loads((FIXTURES / f"{kind}-{code}-v1.json").read_text(encoding="utf-8"))
        return httpx.Response(200, json=body)

    intent = request(code, namespace, as_of).freeze(datetime(2026, 11, 8, tzinfo=UTC))
    policy = SourcePolicy(qualification_reference="development-capture-v1", max_pages=limit)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        source = CninfoDiscovery(policy, tmp_path, client)
        issuer = await source.resolve(intent)
        result = await source.search(intent, issuer)
    return intent, issuer, result, calls


@pytest.mark.parametrize(
    "code, namespace, candidate",
    [
        ("600519", "cn-sse", "1222993920"),
        ("000001", "cn-szse", "1222806505"),
        ("835185", "cn-bse", "1223104318"),
    ],
)
async def test_captured_three_market_metadata_selects_full_2024(
    tmp_path, code, namespace, candidate
):
    intent, issuer, result, calls = await discover(tmp_path, code, namespace)
    chosen = select_candidate(intent, result)
    assert result.coverage_complete and result.pages == 1
    assert chosen.status == "selected" and chosen.candidate.candidate_id == candidate
    assert issuer.issuer.value == code and calls == ["issuer", "announcements"]
    assert result.http_requests == 2
    assert all((tmp_path / ref).is_file() for ref in result.evidence_refs)


async def test_date_only_disclosure_needs_confirmation_during_same_day(tmp_path):
    intent, _, result, _ = await discover(
        tmp_path, "600519", "cn-sse", as_of=datetime.fromisoformat("2025-04-03T12:00:00+08:00")
    )
    assert select_candidate(intent, result).status == "awaiting_confirmation"
    assert (
        select_candidate(intent, result.model_copy(update={"coverage_complete": False})).status
        == "coverage_incomplete"
    )


async def test_multiple_full_versions_require_revision_evidence(tmp_path):
    intent, _, result, _ = await discover(tmp_path, "600519", "cn-sse")
    original = select_candidate(intent, result).candidate
    revised = original.model_copy(
        update={"candidate_id": "synthetic-revision", "revision_kind": "revised"}
    )
    varied = result.model_copy(update={"candidates": (*result.candidates, revised)})
    assert select_candidate(intent, varied).status == "awaiting_confirmation"


@pytest.mark.parametrize("mode", ["captured_numeric", "wrong_legacy_exchange", "ambiguous"])
async def test_numeric_official_org_id_is_opaque_and_still_requires_unique_record(tmp_path, mode):
    rows = json.loads((FIXTURES / "issuer-603195-v1.json").read_bytes())
    if mode == "wrong_legacy_exchange":
        rows[0]["orgId"] = "gssz0603195"
    elif mode == "ambiguous":
        rows.append({**rows[0], "orgId": "9900000000"})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=rows))
    ) as client:
        source = CninfoDiscovery(
            SourcePolicy(qualification_reference="captured-numeric-org"), tmp_path, client
        )
        intent = request("603195").freeze(datetime(2026, 11, 8, tzinfo=UTC))
        if mode == "captured_numeric":
            issuer = await source.resolve(intent)
            assert issuer.org_id == "9900037723" and issuer.name == "公牛集团"
        else:
            with pytest.raises(ValueError, match="无法唯一定位"):
                await source.resolve(intent)


@pytest.mark.parametrize("case", ["actual", "not_a_share", "wrong_code", "ambiguous", "bad_org"])
async def test_real_a_h_directory_requires_exact_unique_a_share_entry(tmp_path, case):
    rows = json.loads((FIXTURES / "issuer-603993-v1.json").read_bytes())
    if case == "not_a_share":
        rows[0]["category"] = "港股"
    elif case == "wrong_code":
        rows[0]["code"] = "003993"
    elif case == "ambiguous":
        rows.append({**rows[0], "orgId": "gshk0000000"})
    elif case == "bad_org":
        rows[0]["orgId"] = "gshk"
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=rows))
    ) as client:
        source = CninfoDiscovery(
            SourcePolicy(qualification_reference="real-a-h-directory"), tmp_path, client
        )
        intent = request("603993").freeze(datetime(2026, 11, 17, tzinfo=UTC))
        if case == "actual":
            result = await source.resolve(intent)
            assert result.org_id == "gshk0003993" and result.issuer.value == "603993"
        else:
            with pytest.raises(ValueError, match="无法唯一定位"):
                await source.resolve(intent)
