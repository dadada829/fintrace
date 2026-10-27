"""真实代理原件绑定、上下文边界及不越权准入的离线检查。"""

# ruff: noqa: S101, E402
import copy
import json
import sys
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import acquire
import build
import exposure


def test_four_complete_sources_and_historical_failures_preserved():
    records = build.sources()
    assert set(records) == {"OKTA", "CRWD", "S", "RBRK"}
    for ticker, source in records.items():
        row = source["receipt"]
        assert row["status"] == 200 and row["attempts"] == 1 and row["automatic_retries"] == 0
        historical = (
            build.ROOT
            / f"docs/review/2026-10-26-p5-r10-proxy-source-evidence/{ticker.lower()}-receipt.json"
        )
        assert build.sha(historical.read_bytes()) == row["prior_receipt_sha256"]
        assert json.loads(historical.read_bytes())["status"] == 403


def test_cached_acquisition_never_reissues_network(monkeypatch):
    def denied(*args, **kwargs):
        pytest.fail("冻结收据命中不能再次联网")

    monkeypatch.setattr(acquire.urllib.request, "build_opener", denied)
    exists = Path.exists
    monkeypatch.setattr(
        Path,
        "exists",
        lambda path: False if path.name.endswith("-def14a-contact-ua.htm") else exists(path),
    )
    before = (BASE / "acquisition.json").read_bytes()
    acquire.main()
    assert (BASE / "acquisition.json").read_bytes() == before


def test_every_derived_result_replays_exactly():
    for name, value in build.build().items():
        assert json.loads((BASE / name).read_bytes()) == value, name


@pytest.mark.parametrize(
    "ticker,as_of,record_date,filing_date",
    [
        ("OKTA", "2026-04-01", "2026-04-22", "2026-05-07"),
        ("CRWD", "2026-04-03", "2026-04-24", "2026-05-05"),
        ("S", "2026-04-30", "2026-04-30", "2026-05-13"),
        ("RBRK", "2026-03-31", "2026-04-07", "2026-04-15"),
    ],
)
def test_ownership_record_and_filing_dates_remain_distinct(ticker, as_of, record_date, filing_date):
    row = json.loads((BASE / "source-records.json").read_bytes())[ticker]
    assert (row["ownership_table_as_of"], row["meeting_record_date"], row["filing_date"]) == (
        as_of,
        record_date,
        filing_date,
    )


def test_quantity_inconsistency_is_recorded_not_repaired_or_used_as_vote():
    data = json.loads((BASE / "quantity-and-scope-diagnostics.json").read_bytes())
    assert data["okta_class_a_note_sum"] - data["okta_class_a_table"] == 6000
    assert data["okta_class_b_sum"] == sum(data["okta_class_b_parts"]) == 6512134
    assert data["calculated_actual_ultimate_voting_percent"] is None


def test_future_options_are_not_current_outstanding_shares():
    data = json.loads((BASE / "quantity-and-scope-diagnostics.json").read_bytes())
    assert data["s_beneficial_including_options"] > data["s_outstanding_class_b"]
    assert data["s_future_options"] == 3406920


def test_proposed_charter_clause_remains_inside_appendix():
    data = json.loads((BASE / "quantity-and-scope-diagnostics.json").read_bytes())
    assert data["crwd_no_reliance_clause"]["start"] > data["crwd_appendix_start"]
    source = build.sources()["CRWD"]
    assert (
        source["text"].find("no shares of our Class B common stock were outstanding")
        < data["crwd_appendix_start"]
    )


def test_new_proxy_documents_do_not_create_new_families_or_gold():
    data = json.loads((BASE / "dataset-with-control-proxies.json").read_bytes())
    parent = json.loads(
        (
            build.ROOT
            / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/dataset-with-r12-timing.json"
        ).read_bytes()
    )
    assert data["documents"][:60] == parent["documents"]
    assert len(data["documents"]) == 64 and len({d["family"] for d in data["documents"]}) == 48
    assert all(d["split"] == "dev" and d["roles"] == ["annotation"] for d in data["documents"][60:])


def test_business_reviews_and_all_runtime_gates_are_preserved():
    old = json.loads(
        (
            build.ROOT
            / "docs/review/2026-10-26-p5-r10-business-review-evidence/profile-dossiers.json"
        ).read_bytes()
    )
    new = json.loads((BASE / "profile-dossiers.json").read_bytes())
    for before, after in zip(old, new, strict=True):
        assert before["candidate_profile_fields"] == after["candidate_profile_fields"]
        for key in (
            "runtime_profile",
            "profile_receipt",
            "economic_group_verified",
            "business_peer_admitted",
            "new_human_profile_approval",
        ):
            assert after[key] == before[key] and not after[key]
        assert (
            after["blocking_reasons"][: len(before["blocking_reasons"])]
            == before["blocking_reasons"]
        )
        assert (
            not after["remaining_proxy_body_work"]
            and after["supplemental_proxy_source"]["proxy_component_availability_bound"]
        )
        assert (
            after["supplemental_proxy_source"]["original_annual_PDF_byte_equivalence_claimed"]
            is False
        )


def test_wrong_original_hash_is_rejected(monkeypatch):
    original = build.load

    def changed(path):
        data = original(path)
        if path.name == "acquisition.json":
            data = copy.deepcopy(data)
            data[0]["sha256"] = "0" * 64
        return data

    monkeypatch.setattr(build, "load", changed)
    with pytest.raises(ValueError, match="摘要"):
        build.sources()


def test_wrong_filing_date_is_rejected(monkeypatch):
    original = build.load

    def changed(path):
        data = original(path)
        if path.name == "acquisition.json":
            data = copy.deepcopy(data)
            data[0]["filing_date"] = "2026-10-27"
        return data

    monkeypatch.setattr(build, "load", changed)
    with pytest.raises(ValueError, match="日期"):
        build.sources()


def test_incidental_exclusions_replay_and_never_restore_old_overlap():
    excluded, summary = exposure.build()
    assert excluded == json.loads((BASE / "exposure-exclusions.json").read_bytes())
    assert summary == json.loads((BASE / "exposure-summary.json").read_bytes())
    assert {"1108524", "51143"} <= set(excluded["protected_incidental_overlap"])
    assert not excluded["proxy_reference_scan_complete"] and not excluded["sealed_roster_modified"]
    assert summary["new_incidental_full_bodies_opened"] == 0
