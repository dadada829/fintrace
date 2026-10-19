"""真实审计报告的意见范围、图片、报告边界及未见隔离。"""

import copy
import json
import socket
from unittest.mock import patch

import pytest
from scripts import p5_prepare_positive_audits as audits

from app.diligence.datasets import DatasetManifest


@pytest.fixture(scope="module")
def payloads():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("unexpected TCP")):
        return audits.build_payloads()


def test_frozen_preparation_replays_with_five_gc_and_one_qualified_opinion(payloads):
    assert all((audits.OUT / name).read_bytes() == raw for name, raw in payloads.items())
    cases = json.loads(payloads["cases.json"])
    assert [c["display_id"] for c in cases] == [f"P{i}" for i in range(1, 7)]
    assert [c["financial_statement_opinion"] for c in cases] == ["unmodified"] * 5 + ["qualified"]
    assert all(c["proposed_rule_label"] for c in cases)
    assert sum(c["going_concern_emphasis"] for c in cases) == 5
    assert all(
        c["rule_gold_label"] is None and c["independent_review_actor"] is None for c in cases
    )
    summary = json.loads(payloads["summary.json"])
    assert (
        summary["consumed_local_files"],
        summary["consumed_annual_filing_files"],
        summary["consumed_local_report_families"],
    ) == (41, 39, 38)
    assert summary["supplemental_candidate_cases"] == 15
    assert summary["independent_gold_cases"] == 52 and summary["independent_gold_added"] == 0


def test_reports_keep_all_blocks_tables_signatures_and_current_periods(payloads):
    cases = json.loads(payloads["cases.json"])
    for case in cases[:5]:
        scope = case["report_scope"]
        assert [b["block_ordinal"] for b in scope["blocks"]] == list(
            range(scope["start"], scope["end_exclusive"])
        )
        assert any("/s/" in b["text"] for b in scope["blocks"])
        assert scope["following_block"]["block_ordinal"] == scope["end_exclusive"]
    # AGBA 的收件人及 SunPower 的 CAM 都用表格排版，不得因文本为空而丢掉。
    assert any(b.get("table_grid") for b in cases[3]["report_scope"]["blocks"])
    assert any(b.get("table_grid") for b in cases[4]["report_scope"]["blocks"])


def test_icfr_adverse_and_prior_auditor_are_not_current_financial_adverse(payloads):
    b = json.loads(payloads["audit-boundaries.json"])
    spwr = b["sunpower_financial_and_icfr"]
    assert "adverse opinion" in spwr["icfr_adverse_cross_reference"]["text"]
    assert not spwr["financial_statement_adverse_label_allowed"]
    with pytest.raises(ValueError, match="不能以内控"):
        audits.classify_financial_opinion(
            spwr["financial_opinion"]["text"], "", scope="internal_control"
        )
    muln = b["mullen_prior_auditor"]
    assert "September 30, 2022" in muln["prior_period_opinion"]["text"]
    assert "September 30, 2023" in muln["current_period_opinion"]["text"]
    assert not muln["prior_report_counts_as_additional_current_case"]


def test_lottery_missing_html_text_is_not_an_unmodified_opinion(payloads):
    case = json.loads(payloads["cases.json"])[5]
    assert case["evidence_kind"] == "embedded_audit_images"
    assert len(case["image_assets"]) == 2
    assert case["financial_statement_opinion"] == "qualified"
    assert case["visual_transcription"]["actor"] == "codex"
    assert not case["visual_transcription"]["independent_verification"]
    assert case["visual_transcription"]["signed_date"] == "2023-06-15"
    assert case["visual_transcription"]["image_sha256"] == [
        a["source_sha256"] for a in case["image_assets"]
    ]


@pytest.mark.parametrize("changed", ["entity", "host", "scheme", "path", "hash"])
def test_registered_source_mutations_are_rejected(changed):
    spec = json.loads((audits.OUT / "sources.json").read_bytes())[0]
    if changed == "entity":
        spec["entity_key"] = "51143"
    elif changed == "host":
        spec["source_url"] = spec["source_url"].replace("www.sec.gov", "example.com")
    elif changed == "scheme":
        spec["source_url"] = spec["source_url"].replace("https://", "http://")
    elif changed == "path":
        spec["local_path"] = "backend/var/unregistered-audit.html"
    else:
        spec["source_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        audits.read_source(spec, audits.protected_entities())


def test_protected_entity_is_rejected_before_any_source_body_is_read(monkeypatch):
    monkeypatch.setattr(audits, "protected_entities", lambda: {"1805521"})
    monkeypatch.setattr(audits, "read_source", lambda *a, **k: pytest.fail("body read"))
    with pytest.raises(ValueError, match="保护主体重叠"):
        audits.build_payloads()


def test_images_cannot_be_relabelled_as_independent_holdout_reports(payloads):
    dataset = json.loads(payloads["dataset-with-audits.json"])
    image = next(
        d for d in dataset["documents"] if d["public_source_url"].endswith("audit_001.jpg")
    )
    assert image["roles"] == ["annotation"] and image["split"] == "dev"
    image.update(split="holdout", roles=["report_holdout"], content_exposed=False)
    with pytest.raises(ValueError):
        DatasetManifest.model_validate(dataset)


def test_web_exposure_does_not_inflate_local_file_counts_or_touch_protected_subjects(payloads):
    e = json.loads(payloads["exposure-exclusions.json"])
    assert not e["protected_subject_overlap"]
    assert e["new_web_records"] == 66 and e["index_metadata_only_records"] == 12
    assert set(audits.ENTITIES.values()) <= set(e["exposed_entity_keys"])
    assert e["unresolved_entity_dependencies"]  # 不能把未解明身份的网页自动安排为未见。
    assert (e["new_annual_files"], e["new_embedded_image_assets"]) == (6, 2)


def test_existing_registered_files_need_no_network_to_refetch(monkeypatch):
    monkeypatch.setattr(socket.socket, "connect", lambda *a, **k: pytest.fail("unexpected TCP"))
    assert audits.fetch_registered_sources() == 0


@pytest.mark.parametrize("changed", ["actor", "claim_independent", "image"])
def test_visual_transcription_cannot_borrow_independent_identity_or_other_images(
    changed, monkeypatch
):
    real_loads = json.loads

    def changed_loads(raw, *args, **kwargs):
        value = real_loads(raw, *args, **kwargs)
        if isinstance(value, dict) and value.get("kind") == "assistant_visual_transcription":
            value = copy.deepcopy(value)
            if changed == "actor":
                value["actor"] = "user"
            elif changed == "claim_independent":
                value["independent_verification"] = True
            else:
                value["image_sha256"][0] = "0" * 64
        return value

    monkeypatch.setattr(audits.json, "loads", changed_loads)
    with pytest.raises(ValueError, match="图片转录不等于独立复核"):
        audits.build_payloads()


@pytest.mark.parametrize("end", [1192, 1195])
def test_report_cannot_stop_before_signature_or_signature_date(end):
    from app.ingest.html_tables import extract_tables
    from app.ingest.layout import html_blocks

    source = json.loads((audits.OUT / "sources.json").read_bytes())[0]
    html = audits.read_source(source, audits.protected_entities()).decode("utf-8")
    blocks = html_blocks(html)
    tables = {t.ordinal: t for t in extract_tables(html, min_rows=0, min_cols=0)}
    with pytest.raises(ValueError, match="未覆盖签名"):
        audits.report_scope(blocks, tables, 1182, end, signed_literal="May 28, 2024")


def test_prior_auditor_cannot_be_moved_into_current_year_candidate(monkeypatch):
    profiles = list(audits.PROFILES)
    # 第二份报告针对 2022，即使完整保留其签名也不能作为 FY2023 的意见。
    profiles[2] = ("muln-2023", 1416, 1457, 1421, 1423, "September 30, 2023", "January 13, 2023")
    monkeypatch.setattr(audits, "PROFILES", profiles)
    with pytest.raises(ValueError, match=r"本候选期间|完整签署日期"):
        audits.build_payloads()
