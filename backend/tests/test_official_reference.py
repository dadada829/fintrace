"""实际冻结SEC响应验证输入绑定；只读本地原件，不联网或扩大Gold。"""

import copy
import hashlib
import json
from pathlib import Path

import pytest

from app.config.models import IngestSection
from app.facts.official_reference import OfficialReferenceManifest, restore_official_reference

EVIDENCE = (
    Path(__file__).resolve().parents[2]
    / "docs/review/2026-10-27-upload-facts-official-binding-evidence"
)


def manifest_payload():
    return json.loads((EVIDENCE / "official-reference-manifest.json").read_bytes())


def provider(payload=None, directory=EVIDENCE):
    data = json.dumps(payload or manifest_payload()).encode()
    return OfficialReferenceManifest(data, hashlib.sha256(data).hexdigest(), directory)


@pytest.mark.parametrize("index,count,investments,debt", [(0, 78, 2, 2), (1, 75, 0, 0)])
def test_real_reference_freezes_exact_accession(index, count, investments, debt):
    entry = manifest_payload()["entries"][index]
    frozen = provider().freeze(entry["source_file_sha256"])
    observations, accession, summary = restore_official_reference(
        json.loads(json.dumps(frozen)),
        source_file_sha256=entry["source_file_sha256"],
        entity_key=entry["cik"],
        namespace="sec-cik",
    )
    assert len(observations) == count
    investment_observations = [
        o
        for o in observations
        if o.metric_code
        in {
            "marketable_securities_total",
            "marketable_securities_current",
            "marketable_securities_noncurrent",
        }
    ]
    assert len(investment_observations) == investments
    debt_observations = [
        o
        for o in observations
        if o.metric_code in {"long_term_debt_total", "long_term_debt_current"}
    ]
    assert len(debt_observations) == debt
    assert len(observations) - investments - debt == (74 if index == 0 else 75)
    if index == 0:
        assert {
            (o.metric_code, o.value, o.period_end.isoformat()) for o in investment_observations
        } == {
            ("marketable_securities_current", 0, "2024-12-31"),
            ("marketable_securities_current", 0, "2025-12-31"),
        }
        assert {(o.metric_code, o.value, o.period_end.isoformat()) for o in debt_observations} == {
            ("long_term_debt_current", 4012000000, "2024-12-31"),
            ("long_term_debt_current", 2345000000, "2025-12-31"),
        }
    assert accession == entry["accession"]
    assert summary["response_sha256"] == entry["response_sha256"]
    assert {o.accession for o in observations} == {accession}


@pytest.mark.parametrize(
    "field,value",
    [
        ("response_sha256", "0" * 64),
        ("cik", "123"),
        ("accession", "0000093410-26-999999"),
        ("filed_at", "2026-02-25"),
        ("form", "10-Q"),
        ("response_file", "../other.json"),
    ],
)
def test_changed_binding_rejected(field, value):
    payload = manifest_payload()
    payload["entries"][0][field] = value
    with pytest.raises(ValueError):
        provider(payload).freeze(payload["entries"][0]["source_file_sha256"])


def test_manifest_hash_and_duplicate_original_rejected():
    with pytest.raises(ValueError, match="摘要"):
        OfficialReferenceManifest(b"{}", "0" * 64, EVIDENCE)
    payload = manifest_payload()
    payload["entries"].append(copy.deepcopy(payload["entries"][0]))
    with pytest.raises(ValueError, match="多个"):
        provider(payload)


@pytest.mark.parametrize(
    "field,value",
    [("source_file_sha256", "0" * 64), ("entity_key", "123"), ("namespace", "cn-sse")],
)
def test_confirmation_cannot_rebind_official_observations(field, value):
    entry = manifest_payload()["entries"][0]
    frozen = provider().freeze(entry["source_file_sha256"])
    args = {
        "source_file_sha256": entry["source_file_sha256"],
        "entity_key": entry["cik"],
        "namespace": "sec-cik",
    }
    args[field] = value
    with pytest.raises(ValueError):
        restore_official_reference(frozen, **args)


def test_unregistered_original_is_no_data_without_reading_response(tmp_path):
    frozen = provider(directory=tmp_path).freeze("0" * 64)
    assert frozen["state"] == "no_data"
    assert restore_official_reference(
        frozen, source_file_sha256="0" * 64, entity_key="93410", namespace="sec-cik"
    )[:2] == ([], None)


def test_resume_reads_frozen_input_after_cache_removed(tmp_path):
    entry = manifest_payload()["entries"][0]
    frozen = provider().freeze(entry["source_file_sha256"])
    restarted = provider(directory=tmp_path)
    assert restarted.digest == provider().digest
    observations, _, _ = restore_official_reference(
        frozen,
        source_file_sha256=entry["source_file_sha256"],
        entity_key=entry["cik"],
        namespace="sec-cik",
    )
    assert observations


@pytest.mark.parametrize(
    "kwargs",
    [
        {"official_reference_manifest_file": "manifest.json"},
        {"official_reference_manifest_sha256": "0" * 64},
    ],
)
def test_configuration_requires_path_and_digest(kwargs):
    with pytest.raises(ValueError, match="同时配置"):
        IngestSection(**kwargs)
