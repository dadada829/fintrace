"""真实政策事件的跨页连续性、财政年度及未来时态边界。"""

import copy
import json
import socket
from decimal import Decimal

import pytest
from scripts import p5_prepare_policy_events as events

from app.ingest.layout import html_blocks

CASES = json.loads((events.OUT / "cases.json").read_bytes())
CONTROLS = json.loads((events.OUT / "future-scope-controls.json").read_bytes())
SOURCES = {s["source_id"]: s for s in json.loads((events.OUT / "sources.json").read_bytes())}


@pytest.fixture(scope="module")
def amazon_blocks():
    source = SOURCES["amzn-2024"]
    return html_blocks((events.ROOT / source["local_path"]).read_bytes().decode("utf-8"))


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["display_id"])
def test_realized_effects_bind_exact_source_spans_and_units(case):
    assert case["assembled_text_sha256"] == events.sha(case["assembled_text"].encode())
    for fragment in case["source_fragments"]:
        assert events.sha(fragment["text"].encode()) == fragment["text_sha256"]
        assert fragment["source_anchor"]
    for effect in case["effects"]:
        assert case["assembled_text"][effect["start"] : effect["end"]] == effect["raw_value"]
        assert Decimal(effect["absolute_value"]) == Decimal(effect["raw_value"]) * effect["scale"]
        assert effect["measurement"] == "realized_current_period"
    assert not case["is_gold"] and case["rule_gold_label"] is None
    assert not case["runtime_input_admitted"] and case["runtime_gaps"]
    assert not case["independent_review"] and case["review_actor"] == "codex"


def test_real_net_loss_and_shared_eps_are_not_relabeled_as_other_metrics():
    microsoft, amazon_2022, amazon_2024 = CASES
    assert [e["role"] for e in amazon_2022["effects"]][1] == "net_loss_benefit"
    assert Decimal(amazon_2022["effects"][1]["absolute_value"]) == Decimal("2800000000")
    assert microsoft["effects"][2]["per_share_basis"] == "both"
    assert len(microsoft["effects"]) == 3  # 同一个 0.40 不能伪造为两个原文数字。
    assert [e["per_share_basis"] for e in amazon_2024["effects"]][-2:] == ["basic", "diluted"]


def test_real_cross_page_event_preserves_both_parts_and_records_metadata(amazon_blocks):
    case = CASES[2]
    assert [b["block_ordinal"] for b in case["source_fragments"]] == [545, 548]
    assert [b["text"] for b in case["explicitly_omitted_metadata"]] == ["41", "Table of Contents"]
    assert case["assembled_text"] == amazon_blocks[545].text + " " + amazon_blocks[548].text
    assert Decimal(case["effects"][0]["absolute_value"]) == Decimal("3200000000")
    assert Decimal(case["effects"][1]["absolute_value"]) == Decimal("2500000000")


@pytest.mark.parametrize("changed", ["missing_continuation", "unlogged_gap", "skip_financial_text"])
def test_cross_page_event_rejects_truncation_or_dropping_financial_text(amazon_blocks, changed):
    selection = copy.deepcopy(events.SELECTION[2])
    if changed == "missing_continuation":
        selection.update(orders=(545,), skip=())
    elif changed == "unlogged_gap":
        selection["skip"] = (546,)
    else:
        selection.update(orders=(543, 545, 548), skip=(544, 546, 547))
    with pytest.raises(ValueError):
        events.actual_case(SOURCES["amzn-2024"], amazon_blocks, selection, "bad")


@pytest.mark.parametrize("which", ["microsoft_calendar_year", "amazon_current_year"])
def test_effective_dates_cannot_be_moved_to_a_different_reporting_year(which, amazon_blocks):
    if which == "microsoft_calendar_year":
        selection = copy.deepcopy(events.SELECTION[0])
        source = SOURCES["msft-2023"]
        blocks = html_blocks((events.ROOT / source["local_path"]).read_bytes().decode("utf-8"))
        selection.update(start="2023-01-01", end="2023-12-31", effective="2023-01-01")
    else:
        selection = copy.deepcopy(events.SELECTION[2])
        blocks = amazon_blocks
        selection.update(start="2023-01-01", end="2023-12-31", effective="2023-01-01")
    with pytest.raises(ValueError):
        events.assembled_event(blocks, selection)


@pytest.mark.parametrize("control", CONTROLS, ids=lambda c: c["display_id"])
def test_real_future_scopes_do_not_become_full_year_negative_gold(control):
    b = control["source_fragment"]
    assert events.sha(b["text"].encode()) == b["text_sha256"]
    assert b["text"][control["scope_start"] : control["scope_end"]] == control["scoped_text"]
    assert control["effective_reference"]["year"] > control["reporting_year"]
    assert control["current_adoption_supported_by_this_scope"] is False
    assert control["whole_period_rule_label"] is None
    assert control["rule_gold_label"] is None and not control["is_gold"]


def test_mixed_paragraph_keeps_actual_charge_outside_future_scope():
    mixed = CONTROLS[5]
    assert "$ 920 million" in mixed["source_fragment"]["text"]
    assert "$ 920 million" not in mixed["scoped_text"]
    assert "In 2024, we also determined" in mixed["source_fragment"]["text"][mixed["scope_end"] :]
    assert mixed["whole_period_rule_label"] is None
    earlier = CONTROLS[3]
    assert "January 2022" in earlier["source_fragment"]["text"]
    assert "January 2022" not in earlier["scoped_text"]


def test_forecast_and_realized_effects_are_kept_distinct():
    forecast = CONTROLS[3]
    assert "$ 3.1 billion" in forecast["scoped_text"]
    assert CASES[2]["effects"][0]["raw_value"] == "3.2"
    assert CASES[2]["period"]["end"] == "2024-12-31"
    assert forecast["reporting_year"] == 2023


def test_frozen_event_packet_replays_without_network_or_consuming_more_sources(monkeypatch):
    monkeypatch.setattr(
        socket.socket, "connect", lambda *args, **kwargs: pytest.fail("unexpected TCP")
    )
    actual = events.build_payloads()
    assert all((events.OUT / name).read_bytes() == raw for name, raw in actual.items())
    summary = json.loads(actual["summary.json"])
    assert summary["new_sources"] == 0
    assert (summary["consumed_local_files"], summary["consumed_local_report_families"]) == (33, 32)
    assert summary["supplemental_candidate_cases"] == 7
    assert summary["actual_financial_effect_occurrences"] == 11
    assert summary["independent_gold_cases"] == 52 and summary["independent_gold_added"] == 0
    assert (
        summary["original_packet_reviewed_cases"] + summary["original_packet_unreviewed_cases"]
        == 192
    )


def test_changed_public_source_bytes_are_rejected_before_parsing(monkeypatch):
    real = events.verified_bytes
    monkeypatch.setattr(events, "verified_bytes", lambda source: real(source) + b" ")
    with pytest.raises(ValueError, match="原件与冻结登记不符"):
        events.build_payloads()


def test_candidates_and_future_scopes_cannot_close_gold_or_threshold_gaps():
    actual = events.label_readiness()
    assert actual["independent_gold_cases"] == 52
    assert actual["rules_meeting_label_quota"] == 0
    r12 = next(r for r in actual["rules"] if r["rule_code"] == "R12")
    assert (r12["positive"], r12["negative"]) == (2, 0)
    assert (r12["positive_quota_gap"], r12["negative_quota_gap"]) == (3, 5)
    assert (actual["positive_quota_gap"], actual["negative_quota_gap"]) == (51, 34)
    assert not actual["threshold_selected"]
    assert all(
        value is None
        for p in actual["current_target_policies"]
        for value in p["thresholds"].values()
    )


def test_supplemental_reports_do_not_double_count_existing_entity_period_events():
    dependencies = json.loads(events.build_payloads()["event-dependencies.json"])
    assert [d["linked_original_case_ids"] for d in dependencies] == [
        ["dev:msft-2025:R12:duration:2023-06-30"],
        [],
        ["dev:amzn-2025:R12:duration:2024-12-31"],
    ]
    assert len({d["event_dependency_key"] for d in dependencies}) == 3
    assert not any(
        d["additional_independent_label_if_original_event_is_reviewed"] for d in dependencies
    )
