"""真实13G结构及控制语境的复放、日期、权限、主体与来源边界检查。"""

import gzip
import importlib.util
import json
import sys
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
spec = importlib.util.spec_from_file_location(
    "ownership_updates_build_tests", BASE / "build.py"
)
phase = importlib.util.module_from_spec(spec)
spec.loader.exec_module(phase)
ownership = phase.ownership


def receipts():
    return json.loads((BASE / "acquisition.json").read_bytes())


def records():
    return json.loads((BASE / "ownership-source-fields.json").read_bytes())


def test_cached_acquisition_replay_is_offline(monkeypatch):
    def reject_network(*args, **kwargs):
        raise AssertionError("缓存复放不得联网")

    monkeypatch.setattr(ownership.urllib.request, "build_opener", reject_network)
    ownership.main()


def test_fixed_queue_covers_ten_updates_and_four_pre_proxy_filings():
    sources = ownership.plan()
    xml = [r for r in sources if r["kind"] == "ownership_xml"]
    assert len(xml) == 14
    previous = json.loads(
        (ownership.EVENTS / "ownership-review-queue.json").read_bytes()
    )
    assert {r["accession"] for r in previous} <= {r["accession"] for r in xml}
    assert sum(r["kind"] == "8-K" for r in sources) == 3


def test_real_xml_reporters_and_paths_replay_without_summing():
    by_key = {r["key"]: r for r in receipts()}
    actual = [phase.parse(by_key[r["key"]]) for r in records()]
    assert actual == records()
    assert sum(len(r["reporters"]) for r in actual) == 29
    assert sum(len(r["all_leaf_witnesses"]) for r in actual) == 941
    assert all(not r["shared_or_nested_reporters_summed"] for r in actual)
    assert all(
        len({n["path"] for n in r["all_leaf_witnesses"]})
        == len(r["all_leaf_witnesses"])
        for r in actual
    )


def test_fractional_fmr_quantities_and_different_rights_are_preserved():
    row = next(r for r in records() if r["key"] == "okta-0000315066-26-002239")
    fmr, johnson = row["reporters"]
    assert fmr["aggregate_beneficially_owned"] == "19294277.37"
    assert fmr["sole_voting_power"] == "18594799.67"
    assert johnson["sole_voting_power"] == "0.00"
    assert johnson["sole_dispositive_power"] == "19294277.37"
    assert row["event_date"] == "2026-07-31" and row["filing_date"] == "2026-08-07"


def test_aqr_parent_and_subsidiary_do_not_double_count_same_shares():
    row = next(r for r in records() if r["key"] == "s-0001167557-26-000216")
    assert len(row["reporters"]) == 2
    assert {r["aggregate_beneficially_owned"] for r in row["reporters"]} == {"23327991"}
    assert {r["shared_voting_power"] for r in row["reporters"]} == {"23113577"}
    assert not row["economic_group_approved"]


def test_late_filed_historical_event_is_not_new_snapshot():
    row = next(r for r in records() if r["key"] == "s-0001167557-26-000098")
    assert row["event_date"] == "2026-03-31"
    assert row["event_date"] < ownership.STARTS["S"] < row["filing_date"]


def test_issuer_and_archive_filer_are_checked_separately():
    receipt = next(r for r in receipts() if r["key"] == "s-0001167557-26-000216")
    assert (
        receipt["entity_key"] == "1583708" and receipt["archive_filer_key"] == "1167557"
    )
    raw = phase.original(receipt)
    with pytest.raises(ValueError, match="固定发行人"):
        ownership.parse_xml(raw, "1943896")


@pytest.mark.parametrize("unsafe", [b"<!DOCTYPE x>", b'<!ENTITY x "unsafe">'])
def test_xml_dtd_and_entity_declarations_rejected(unsafe):
    with pytest.raises(ValueError, match="拒绝DTD"):
        ownership.parse_xml(unsafe, "1583708")


def test_unplanned_url_is_rejected_before_network():
    row = dict(receipts()[0], url="https://other.test/primary_doc.xml")
    with pytest.raises(ValueError, match="冻结采集计划"):
        ownership.fetch(row)


def test_changed_snapshot_start_is_rejected(monkeypatch):
    monkeypatch.setattr(ownership, "STARTS", dict(ownership.STARTS, S="2026-05-13"))
    with pytest.raises(ValueError, match="基准日"):
        ownership.plan()


def test_raw_archive_tamper_is_rejected(tmp_path, monkeypatch):
    receipt = next(r for r in receipts() if r["kind"] == "ownership_xml")
    raw = phase.original(receipt).replace(b"SentinelOne", b"ChangedName", 1)
    assert raw != phase.original(receipt)
    (tmp_path / (receipt["key"] + ".xml.gz")).write_bytes(gzip.compress(raw))
    monkeypatch.setattr(phase, "BASE", tmp_path)
    with pytest.raises(ValueError, match="摘要变化"):
        phase.original(receipt)


def test_parent_dataset_and_dependent_families_are_unchanged():
    before = json.loads(
        (ownership.EVENTS / "dataset-with-control-events.json").read_bytes()
    )
    after = json.loads((BASE / "dataset-with-ownership-updates.json").read_bytes())
    assert after["documents"][:72] == before["documents"]
    assert len(after["documents"]) == 89
    assert {r["family"] for r in after["documents"]} == {
        r["family"] for r in before["documents"]
    }
    assert all(r["roles"] == ["annotation"] for r in after["documents"][72:])


def test_protection_and_unresolved_exposure_do_not_regress():
    before = json.loads((ownership.EVENTS / "exposure-exclusions.json").read_bytes())
    after = json.loads((BASE / "exposure-exclusions.json").read_bytes())
    assert set(before["exposed_entity_keys"]) <= set(after["exposed_entity_keys"])
    assert after["prior_unresolved_and_historical_exposure"] == before
    assert set(after["protected_incidental_overlap"]) == {"1108524", "51143"}
    assert not after["scan_complete"] and not after["sealed_roster_modified"]


def test_source_queue_closure_is_not_group_or_runtime_approval():
    summary = json.loads((BASE / "summary.json").read_bytes())
    assert (
        summary["previous_ten_source_queue_closed"]
        and summary["pre_proxy_metadata_gap_closed"]
    )
    assert not summary["all_potential_control_events_exhausted"]
    assert all(
        summary[k] == 0
        for k in (
            "new_economic_groups",
            "new_runtime_profiles",
            "new_peer_admissions",
            "new_human_reviews",
            "database_writes",
            "model_calls",
        )
    )
