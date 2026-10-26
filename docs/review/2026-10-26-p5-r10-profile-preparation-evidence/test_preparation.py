"""实际 SEC 元数据筛选、缓存复用及画像准备拒绝越权。"""

# 固定目录先进入路径；assert 仅用于测试。
# ruff: noqa: S101

import copy
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dossiers import build, validate
from collect_metadata import BASE, ROOT, fetch, guard, load, select_rows

from app.diligence.inputs import ReportingProfile


def actual_metadata():
    receipt = load(BASE / "metadata-s.json")
    return load(ROOT / receipt["local_path"])


def annual_index(payload):
    recent = payload["filings"]["recent"]
    return next(
        i
        for i, form in enumerate(recent["form"])
        if form == "10-K" and recent["reportDate"][i] == "2026-01-31"
    )


def test_actual_dataset_roster_guard_and_cached_fetch_do_not_use_network():
    with patch("urllib.request.build_opener", side_effect=AssertionError("不应重新请求")):
        guard()
        assert fetch("S")["status"] == 200
        assert fetch("RBRK")["status"] == 200


def test_real_filing_dates_proxy_dates_and_ownership_dates_are_not_conflated():
    values = load(BASE / "filing-metadata.json")
    assert (
        values["S"]["annual"]["filing_date"]
        == values["RBRK"]["annual"]["filing_date"]
        == "2026-03-19"
    )
    assert (
        values["CRWD"]["annual"]["filing_date"]
        == values["OKTA"]["annual"]["filing_date"]
        == "2026-03-05"
    )
    assert values["CRWD"]["proxy_candidates"][0]["filing_date"] == "2026-05-05"
    assert values["CRWD"]["proxy_candidates"][0]["report_date"] == "2026-06-17"
    assert all(
        len(v["proxy_candidates"]) == 1 and not v["proxy_body_opened"] for v in values.values()
    )


def test_metadata_wrong_issuer_is_rejected():
    with pytest.raises(ValueError, match="主体"):
        select_rows(actual_metadata(), "1943896")


@pytest.mark.parametrize(
    "field,value", [("form", "10-Q"), ("reportDate", "2025-01-31"), ("filingDate", "2026-10-19")]
)
def test_wrong_form_period_or_after_cutoff_cannot_supply_annual_date(field, value):
    payload = actual_metadata()
    index = annual_index(payload)
    payload["filings"]["recent"][field][index] = value
    with pytest.raises(ValueError, match="未唯一匹配"):
        select_rows(payload, "1583708")


def test_unsafe_primary_file_path_is_rejected():
    payload = actual_metadata()
    index = annual_index(payload)
    payload["filings"]["recent"]["primaryDocument"][index] = "../other.htm"
    with pytest.raises(ValueError, match="文件路径"):
        select_rows(payload, "1583708")


def test_duplicate_annual_accessions_cannot_choose_favorable_one():
    payload = actual_metadata()
    index = annual_index(payload)
    for values in payload["filings"]["recent"].values():
        values.append(values[index])
    with pytest.raises(ValueError, match="未唯一匹配"):
        select_rows(payload, "1583708")


def test_four_dossiers_have_real_source_bindings_but_no_runtime_profile():
    values = build()
    assert values == load(BASE / "profile-dossiers.json")
    assert {v["ticker"] for v in values} == {"S", "OKTA", "CRWD", "RBRK"}
    for value in values:
        assert (
            value["technical_size_assignment_complete"]
            and value["current_annual_numeric_input_complete"]
        )
        assert value["runtime_profile"] is value["profile_receipt"] is None
        assert value["blocking_reasons"] and not value["business_peer_admitted"]
        with pytest.raises(ValueError):
            ReportingProfile.model_validate(value["candidate_profile_fields"])


@pytest.mark.parametrize(
    "field,value",
    [
        ("runtime_profile", {}),
        ("profile_receipt", {}),
        ("economic_group_verified", True),
        ("business_peer_admitted", True),
        ("new_human_profile_approval", True),
    ],
)
def test_policy_adoption_cannot_silently_upgrade_company_approval(field, value):
    draft = copy.deepcopy(load(BASE / "profile-dossiers.json")[0])
    draft[field] = value
    with pytest.raises(ValueError, match="完整画像"):
        validate(draft)


def test_rubrik_common_saas_deferral_and_sentinelone_quantification_gap_remain():
    values = {v["ticker"]: v for v in build()}
    assert "common_saas_profile_deferred_by_adopted_policy" in values["RBRK"]["blocking_reasons"]
    assert "current_year_service_inventory_impact_unbounded" in values["S"]["blocking_reasons"]
