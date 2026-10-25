"""真实来源上的绑定拒绝与 SEC 申报筛选回归，不连接数据库。"""

# 测试位于证据目录，沿用 backend/tests 的断言约定。
# ruff: noqa: S101

from __future__ import annotations

import importlib.util
import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pytest

BASE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("r10_comparability_verify", BASE / "verify.py")
verify = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verify)


@pytest.fixture
def actual_case():
    annual = next(
        s for s in json.loads((BASE / "sources.json").read_bytes()) if s["ticker"] == "OKTA"
    )
    sources = json.loads((BASE / "structured-sources.json").read_bytes())
    financial = next(
        c
        for c in json.loads((BASE / "financial-source-cells.json").read_bytes())
        if c["ticker"] == "OKTA"
    )
    raw = {
        s["source_id"]: json.loads(verify.read_source(s)) for s in sources if s["ticker"] == "OKTA"
    }
    return annual, sources, financial, raw


def run_structured(actual_case, data):
    annual, sources, financial, _ = actual_case
    with patch.object(
        verify, "read_source", side_effect=lambda s: verify.encoded(data[s["source_id"]])
    ):
        return verify.structured_case("OKTA", annual, sources, financial)


def test_offline_replay_matches_all_seven_frozen_outputs():
    with patch("socket.socket.connect", side_effect=AssertionError("测试禁止网络")):
        outputs = verify.build()
    assert len(outputs) == 7
    for name, raw in outputs.items():
        assert (BASE / name).read_bytes() == raw


@pytest.mark.parametrize("field,value", [("sha256", "0" * 64), ("bytes", 1)])
def test_original_byte_binding_rejects_drift(field, value):
    source = json.loads((BASE / "sources.json").read_bytes())[0]
    source[field] = value
    with pytest.raises(ValueError, match="原件字节或摘要漂移"):
        verify.read_source(source)


def test_protected_entity_rejected_before_source_path_is_opened(monkeypatch):
    source = json.loads((BASE / "sources.json").read_bytes())[0]
    source["local_path"] = "does-not-exist.pdf"
    monkeypatch.setitem(
        verify.read_source.__globals__, "protected_entities", lambda: {source["entity_key"]}
    )
    with pytest.raises(ValueError, match="禁止读取保护主体"):
        verify.read_source(source)


@pytest.mark.parametrize(
    "change", ["entity", "accession", "period", "currency", "conflict", "late_filing", "nonannual"]
)
def test_real_api_rejects_wrong_subject_period_or_filing(actual_case, change):
    raw = deepcopy(actual_case[3])
    data = raw["sec-companyfacts-1660134"]
    concept = data["facts"]["us-gaap"]["GrossProfit"]
    matching = [
        f
        for f in concept["units"]["USD"]
        if f.get("accn") == verify.ACCESSIONS["OKTA"]
        and f.get("start") == verify.PERIOD["start"]
        and f.get("end") == verify.PERIOD["end"]
    ]
    assert matching
    if change == "entity":
        data["cik"] = 1
    elif change == "currency":
        concept["units"]["EUR"] = concept["units"].pop("USD")
    elif change == "conflict":
        other = deepcopy(matching[0])
        other["val"] += 1
        concept["units"]["USD"].append(other)
    else:
        field, value = {
            "accession": ("accn", "wrong-filing"),
            "period": ("start", "2025-01-01"),
            "late_filing": ("filed", "2026-10-19"),
            "nonannual": ("form", "10-Q"),
        }[change]
        for fact in matching:
            fact[field] = value
    with pytest.raises(ValueError):
        run_structured(actual_case, raw)


def test_other_filing_and_frame_cannot_replace_frozen_exact_period(actual_case):
    original = run_structured(actual_case, actual_case[3])
    raw = deepcopy(actual_case[3])
    concept = raw["sec-companyfacts-1660134"]["facts"]["us-gaap"]["GrossProfit"]
    later = deepcopy(original["numeric_matches"][-1]["occurrences"][0])
    later.update(accn="later-filing", filed="2026-10-25", val=1, frame="CY2025")
    concept["units"]["USD"].insert(0, later)
    assert run_structured(actual_case, raw) == original


@pytest.mark.parametrize(
    "field,value",
    [
        ("review_status", "human_verified"),
        ("profile_review_receipt", {}),
        ("business_peers_admitted", 1),
    ],
)
def test_source_research_cannot_masquerade_as_business_admission(field, value):
    original_read = Path.read_bytes

    def modified_read(path):
        raw = original_read(path)
        if path == BASE / "mapping-input.json":
            value_map = json.loads(raw)
            value_map[field] = value
            return verify.encoded(value_map)
        return raw

    with (
        patch.object(Path, "read_bytes", modified_read),
        pytest.raises(ValueError, match="不能升级画像签收"),
    ):
        verify.build()


def test_native_probe_source_binding_is_not_a_decorative_field():
    original_read = Path.read_bytes

    def modified_read(path):
        raw = original_read(path)
        if path == BASE / "native-s.json":
            native = json.loads(raw)
            native["source_sha256"] = "0" * 64
            return verify.encoded(native)
        return raw

    with (
        patch.object(Path, "read_bytes", modified_read),
        pytest.raises(ValueError, match="探针的来源"),
    ):
        verify.build()
