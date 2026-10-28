"""原件回放、控制范围反例、日期与旧批准边界。"""

# ruff: noqa: S101
import copy
import importlib.util
import socket
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("tested_p5_control_review", BASE / "build.py")
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


@pytest.fixture(scope="module")
def data():
    return review.sources()


@pytest.fixture(scope="module")
def result():
    return review.build()


def test_complete_replay_without_network(monkeypatch):
    def reject(*args, **kwargs):
        raise AssertionError("缓存复放禁止联网")

    monkeypatch.setattr(socket.socket, "connect", reject)
    outputs = review.build()
    for filename, value in outputs.items():
        assert value == review.load(BASE / filename)


def test_real_sec_wrapped_charters_are_complete():
    for key in (
        "s-referenced-charter",
        "rbrk-referenced-charter",
        "okta-referenced-charter-attempt002",
    ):
        raw = review.gzip.decompress((BASE / f"{key}.htm.gz").read_bytes())
        assert raw.lstrip().lower().startswith(b"<document>")
        assert review.acquire.complete_html(raw)
        assert not review.acquire.complete_html(raw[: raw.lower().rfind(b"</html>")])


def test_first_failures_and_followup_are_not_overwritten(result):
    summary = result["summary.json"]
    assert summary["network_attempts"] == 7
    assert summary["failed_first_attempts_preserved"] == 3
    assert summary["explicit_followup_acquisitions"] == 1
    assert summary["new_complete_originals"] == 6
    first = review.load(BASE / "okta-referenced-charter-receipt.json")
    assert not first["complete_original"] and not first["raw_body_preserved"]
    assert first["sha256"] is None


def test_source_hash_tamper_refused():
    receipt = review.load(review.PREVIOUS / "okta-acquisition.json")
    with pytest.raises(ValueError, match="摘要变化"):
        review.source(
            {**receipt, "sha256": "0" * 64}, review.PREVIOUS / "okta-def14a.htm.gz", "bad"
        )


def test_cutoff_is_not_extended():
    receipt = review.load(review.PREVIOUS / "okta-acquisition.json")
    with pytest.raises(ValueError, match="晚于固定截止日"):
        review.source(
            {**receipt, "filing_date": "2026-10-19"}, review.PREVIOUS / "okta-def14a.htm.gz", "bad"
        )


def test_wrong_issuer_and_missing_quote_refused(data):
    definition = review.load(BASE / "definitions.json")[0]
    with pytest.raises(ValueError, match="发行人不匹配"):
        review.witness(data, {**definition, "ticker": "CRWD"})
    with pytest.raises(ValueError, match="原文"):
        review.witness(data, {**definition, "exact": "this_source_text_does_not_exist"})


def test_every_proposition_roundtrips_exact_source(data, result):
    for claim in result["control-relations.json"]:
        source = data[claim["source_key"]]
        assert source["text"][claim["start"] : claim["end"]] == claim["exact"]
        assert source["source_sha256"] == claim["source_sha256"]
        assert review.sha(claim["exact"].encode()) == claim["quote_sha256"]
        assert claim["applicable_from"] is None
        assert not claim["valid_until_cutoff_proved"]


def test_unknown_control_and_runtime_profile_remain_unknown(result):
    for dossier in result["profile-review-dossiers.json"]:
        assert dossier["economic_group"] is None
        assert dossier["runtime_profile"] is None and dossier["profile_receipt"] is None
        assert not dossier["human_control_review"] and not dossier["peer_admitted"]
        assert dossier["complete_profile_available_on"] is None


def test_previous_business_cost_reviews_retained(result):
    parent = {d["ticker"]: d for d in review.load(review.PREVIOUS / "profile-dossiers.json")}
    for row in result["profile-review-dossiers.json"]:
        assert (
            row["existing_business_cost_reviews"]
            == parent[row["ticker"]]["business_cost_proposition_reviews"]
        )
    assert result["summary.json"]["new_human_reviews"] == 0


def test_issued_shares_not_mixed_with_future_rights(result):
    values = result["quantity-diagnostics.json"]
    assert values["s_issued_founder_class_b_components"] == 4308310
    assert values["s_unexercised_options_class_b"] == 3406920
    assert values["rbrk_issued_sinha_class_b"] == 11234839
    assert values["rbrk_unexercised_options_class_b"] == 2833305
    assert values["actual_ultimate_voting_percent"] is None


def test_okta_quantity_and_charter_execution_gaps_remain(result):
    assert result["quantity-diagnostics.json"]["okta_unresolved_source_difference"] == 6000
    okta = next(row for row in result["profile-review-dossiers.json"] if row["ticker"] == "OKTA")
    assert "referenced_2017_charter_effective_date_blank" in okta["remaining"]
    assert "6000_share_table_footnote_discrepancy" in okta["remaining"]


def test_ownership_xml_replay_keeps_nested_rows_and_decimal_strings(result):
    timeline = result["ownership-timeline.json"]
    assert len(timeline) == 14
    assert sum(len(row["reporters"]) for row in timeline) == 29
    assert all(not row["shared_or_nested_reporters_summed"] for row in timeline)
    fmr = [
        p
        for row in timeline
        if row["ticker"] == "OKTA"
        for p in row["reporters"]
        if p["aggregate_beneficially_owned"] == "19294277.37"
    ]
    assert fmr


def test_parent_source_ledger_and_exclusions_preserved(result):
    parent = review.load(review.OWNERSHIP / "dataset-with-ownership-updates.json")
    successor = result["dataset-with-control-review.json"]
    assert successor["documents"][:89] == parent["documents"]
    assert len(successor["documents"]) == 95
    excluded = set(result["exposure-exclusions.json"]["exposed_entity_keys"])
    assert (
        set(review.load(review.OWNERSHIP / "exposure-exclusions.json")["exposed_entity_keys"])
        <= excluded
    )
    assert {"1108524", "51143"} <= excluded
    assert not result["exposure-exclusions.json"]["sealed_roster_modified"]


def test_out_of_plan_url_refused_before_network(monkeypatch):
    def reject(*args, **kwargs):
        raise AssertionError("不应尝试网络请求")

    monkeypatch.setattr(socket.socket, "connect", reject)
    row = copy.deepcopy(review.load(BASE / "source-plan.json")[0])
    row["url"] = "https://example.invalid/not-authorized.htm"
    with pytest.raises(ValueError, match="登记来源计划"):
        review.acquire.fetch(row)


def test_source_dates_do_not_become_full_profile_availability(result):
    for row in result["profile-review-dossiers.json"]:
        assert row["max_selected_control_source_filing_date"] <= "2026-10-18"
        assert row["complete_profile_available_on"] is None
