"""真实控制事件原件复放及拒绝越界/篡改；不模拟人工画像批准。"""

import gzip
import importlib.util
import json
import sys
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
spec = importlib.util.spec_from_file_location(
    "control_event_build_tests", BASE / "build.py"
)
phase = importlib.util.module_from_spec(spec)
spec.loader.exec_module(phase)
collect = phase.collect


def test_offline_acquisition_replay_never_opens_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("缓存复放意外联网")

    monkeypatch.setattr(collect.urllib.request, "build_opener", forbidden)
    collect.main()


def test_real_schedule_spelling_does_not_hide_ten_ownership_updates():
    records = collect.metadata()
    assert {r["ticker"]: len(r["ownership_filings"]) for r in records} == {
        "S": 2,
        "RBRK": 6,
        "CRWD": 0,
        "OKTA": 2,
    }
    assert all(
        f["form"].startswith("SCHEDULE 13G")
        for r in records
        for f in r["ownership_filings"]
    )
    assert all(
        r["recent_first_date"] <= r["proxy_date"] <= r["cutoff"] for r in records
    )
    assert all(
        r["proxy_date"] <= f["filingDate"] <= r["cutoff"]
        for r in records
        for f in r["filing_rows"]
    )


def test_real_metadata_tamper_rejected(tmp_path, monkeypatch):
    path = BASE / "s-submissions.json.gz"
    raw = gzip.decompress(path.read_bytes()).replace(b"SentinelOne", b"ChangedName", 1)
    assert raw != gzip.decompress(path.read_bytes())
    (tmp_path / path.name).write_bytes(gzip.compress(raw))
    monkeypatch.setattr(collect, "BASE", tmp_path)
    with pytest.raises(ValueError, match="历史元数据摘要变化"):
        collect.metadata()


def test_formal_charter_and_current_shares_are_distinct_sources():
    sources = phase.sources()
    charter = sources["crwd-effective-charter"]["text"]
    meeting = sources["crwd-2026-06-22"]["text"]
    assert (
        "Each holder of shares of Class B Common Stock will be entitled to ten votes"
        in charter
    )
    assert "one vote per share" in meeting
    assert "became effective immediately upon its filing" in meeting
    assert "if and to the extent otherwise applicable" in charter
    assert (
        sources["crwd-effective-charter"]["receipt"]["sha256"]
        != sources["crwd-2026-06-22"]["receipt"]["sha256"]
    )


def test_every_proposition_replays_at_original_offsets():
    sources = phase.sources()
    props = phase.propositions(sources)
    assert props == collect.load("control-event-propositions.json")
    for prop in props:
        text = sources[prop["source_key"]]["text"]
        for witness in prop["witnesses"]:
            assert text[witness["start"] : witness["end"]] == witness["exact"]
        assert not prop["human_reviewed"] and not prop["group_approved"]


def test_fabricated_source_claim_is_rejected():
    source = phase.sources()["s-2026-10-16"]
    with pytest.raises(ValueError, match="无法定位"):
        phase.witness(source, "all convertible notes already carry voting rights")


@pytest.mark.parametrize(
    "filename",
    ["../other.htm", "https://other.test/file.htm", "xsl/file.htm", "file.xml"],
)
def test_filing_url_refuses_unapproved_filename(filename):
    with pytest.raises(ValueError, match="越界"):
        collect.filing_url("CRWD", "0001104659-26-076376", filename)


def test_different_filing_agent_accession_is_valid_for_fixed_issuer():
    assert (
        collect.filing_url("CRWD", "0001104659-26-076376", "tm2618192d1_ex3-1.htm")
        == collect.load("exhibit-acquisition.json")["receipt"]["url"]
    )


def test_future_filing_is_rejected_before_request():
    with pytest.raises(ValueError, match="冻结日之后"):
        collect.fetch(
            "forbidden-future",
            "CRWD",
            "https://www.sec.gov/Archives/edgar/data/1535527/000110465926076376/tm2618192d1_ex3-1.htm",
            "0001104659-26-076376",
            "2026-10-19",
            "EX-3.1",
        )


def test_receipt_tampering_is_rejected(tmp_path, monkeypatch):
    for name in (
        "event-acquisition.json",
        "governance-acquisition.json",
        "exhibit-acquisition.json",
    ):
        (tmp_path / name).write_bytes((BASE / name).read_bytes())
    records = json.loads((tmp_path / "event-acquisition.json").read_bytes())
    records[0]["sha256"] = "0" * 64
    (tmp_path / "event-acquisition.json").write_text(
        json.dumps(records), encoding="utf-8"
    )
    for source in BASE.glob("*.htm.gz"):
        (tmp_path / source.name).write_bytes(source.read_bytes())
    monkeypatch.setattr(phase, "BASE", tmp_path)
    monkeypatch.setattr(collect, "BASE", tmp_path)
    with pytest.raises(ValueError, match="摘要变化"):
        phase.sources()


def test_parent_documents_preserved_and_annotations_not_new_peers():
    before = json.loads(
        (collect.PREVIOUS / "dataset-with-control-proxies.json").read_bytes()
    )
    after = collect.load("dataset-with-control-events.json")
    assert after["documents"][: len(before["documents"])] == before["documents"]
    assert len(after["documents"]) == 72
    additions = after["documents"][len(before["documents"]) :]
    assert all(d["roles"] == ["annotation"] and d["split"] == "dev" for d in additions)
    assert {d["family"] for d in after["documents"]} == {
        d["family"] for d in before["documents"]
    }


def test_prior_exclusions_and_unresolved_exposures_retained():
    parent = json.loads((collect.PREVIOUS / "exposure-exclusions.json").read_bytes())
    current = collect.load("exposure-exclusions.json")
    assert set(parent["exposed_entity_keys"]) <= set(current["exposed_entity_keys"])
    assert set(current["protected_incidental_overlap"]) == {"1108524", "51143"}
    assert current["prior_unresolved_and_historical_exposure"] == parent
    assert not current["scan_complete"] and not current["sealed_roster_modified"]


def test_source_read_does_not_create_group_clearance_or_review():
    summary = collect.load("summary.json")
    assert summary["section_5_01_metadata_rows"] == 0
    assert not summary["absence_is_control_clearance"]
    assert all(
        summary[key] == 0
        for key in (
            "new_economic_groups",
            "new_runtime_profiles",
            "new_peer_admissions",
            "new_human_reviews",
            "database_writes",
            "model_calls",
        )
    )
    assert (
        summary["pending_ownership_originals"]
        == len(collect.load("ownership-review-queue.json"))
        == 10
    )
