"""真实 pilot 的严格金标准、冻结审批与固定分母契约。"""

from __future__ import annotations

import hashlib
import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_gold_contract import (  # noqa: E402 -- 仓库脚本入口的契约也由 backend 测试约束
    Approval,
    Artifact,
    GoldManifest,
    at_least,
    load_manifest,
    metrics,
)

PILOT = ROOT / "backend/tests/fixtures/p2/p2-pilot-v1.json"


def payload() -> dict:
    return dict(json.loads(PILOT.read_bytes()))


def test_schema_is_byte_frozen():
    for model, name in ((GoldManifest, "p2-gold-v1"), (Approval, "p2-gold-approval-v1")):
        rendered = json.dumps(model.model_json_schema(), ensure_ascii=False, indent=2) + "\n"
        assert rendered.encode() == (ROOT / f"docs/evaluation/{name}.schema.json").read_bytes()


def test_real_pilot_roundtrip_and_explicit_incomplete_status():
    manifest, digest = load_manifest(PILOT)
    assert manifest.model_dump_json(indent=2).encode() + b"\n" == PILOT.read_bytes()
    assert digest == hashlib.sha256(PILOT.read_bytes()).hexdigest()
    assert {d.market for d in manifest.documents} == {"SEC", "A_SHARE"}
    assert all(d.previously_consumed and d.split == "development" for d in manifest.documents)
    assert "试运行集不能关闭 P2" in manifest.readiness(approved=True)


@pytest.mark.parametrize(
    "target,key,value",
    [
        ("root", "extra", "unexpected"),
        ("fact", "value", 619003),
        ("fact", "value", "NaN"),
        ("fact", "value", "Infinity"),
        ("fact", "scope", "unknown"),
        ("fact", "scale", True),
        ("fact", "period_end", "20250630"),
        ("fact", "period_start", "2025-01-01"),
        ("fact", "metric_code", "unknown"),
        ("fact", "period_type", "duration"),
        ("fact", "currency", ""),
        ("fact", "sources", []),
        ("fact", "availability", "source_unavailable"),
        ("document", "split", "holdout"),
        ("document", "report_type", "quarterly"),
    ],
)
def test_real_label_mutations_are_rejected(target, key, value):
    raw = payload()
    destination = (
        raw if target == "root" else raw["facts"][0] if target == "fact" else raw["documents"][0]
    )
    destination[key] = value
    with pytest.raises(ValueError):
        GoldManifest.model_validate(raw)


def test_pdf_labels_cannot_lose_page_or_bbox():
    raw = payload()
    next(f for f in raw["facts"] if f["document_id"] == "moutai-2024")["sources"][0]["bbox"] = None
    with pytest.raises(ValueError, match="PDF"):
        GoldManifest.model_validate(raw)


def test_duplicate_identity_cannot_inflate_denominator():
    raw = payload()
    other = deepcopy(raw["facts"][0])
    other["case_id"] = "another-id-same-fact"
    raw["facts"].append(other)
    with pytest.raises(ValueError, match="身份重复"):
        GoldManifest.model_validate(raw)


def test_same_report_cannot_be_counted_as_another_document():
    raw = payload()
    other = deepcopy(raw["documents"][0])
    other["document_id"] = "another-table-of-same-report"
    raw["documents"].append(other)
    with pytest.raises(ValueError, match="原报告"):
        GoldManifest.model_validate(raw)


def test_duplicate_json_keys_are_rejected(tmp_path):
    path = tmp_path / "duplicate.json"
    path.write_text('{"purpose":"core","purpose":"pilot"}')
    with pytest.raises(ValueError, match="字段重复"):
        load_manifest(path)


def test_one_original_report_cannot_be_split_by_format():
    raw = payload()
    other = deepcopy(raw["documents"][0])
    other["document_id"] = "same-annual-report-different-format"
    other["artifact"]["sha256"] = "0" * 64
    raw["documents"].append(other)
    with pytest.raises(ValueError, match="原报告"):
        GoldManifest.model_validate(raw)


def test_source_unavailable_is_prefrozen_and_has_no_truth_value():
    raw = payload()
    raw["facts"][0].update(
        availability="source_unavailable",
        value=None,
        unavailable_reason="冻结前原报告未提供该格",
        sources=[],
    )
    manifest = GoldManifest.model_validate(raw)
    assert manifest.facts[0].availability == "source_unavailable"
    assert any("不足400" in reason for reason in manifest.readiness(approved=True))


def test_fixed_denominator_is_byte_frozen_and_no_data_fails():
    actual = metrics(["match", "mismatch", "no_data", "unscored"])
    rendered = json.dumps(actual, ensure_ascii=False, indent=2) + "\n"
    assert (
        rendered.encode()
        == (ROOT / "backend/tests/fixtures/p2/p2-metrics-contract-v1.json").read_bytes()
    )
    assert not at_least(actual["end_to_end_exact"], "0.95")
    assert not at_least([0, 0], "0")
    with pytest.raises(ValueError):
        metrics(["skipped"])


def test_approval_binds_truth_values_and_precedes_run():
    manifest, digest = load_manifest(PILOT)
    confirmation = "2026-10-03T00:00:00+00:00"
    approval = Approval(
        manifest_sha256=digest,
        reviewer="测试审阅者",
        confirmed_at=confirmation,
        evidence="测试确认，非业务审批",
    )
    approval.verify(digest, frozen_at=manifest.frozen_at, started_at=confirmation)
    with pytest.raises(ValueError, match="hash"):
        approval.verify("0" * 64, frozen_at=manifest.frozen_at, started_at=confirmation)
    with pytest.raises(ValueError, match="审批须"):
        approval.verify(digest, frozen_at=manifest.frozen_at, started_at=manifest.frozen_at)


def test_artifact_hash_and_path_protect_input(tmp_path):
    source = tmp_path / "source.html"
    source.write_bytes(b"real bytes")
    artifact = Artifact(
        path=source.name,
        sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        source_url="https://example.test/source",
    )
    assert artifact.read(tmp_path) == b"real bytes"
    source.write_bytes(b"different bytes")
    with pytest.raises(ValueError, match="hash"):
        artifact.read(tmp_path)
    for path in ("../source.html", "C:/source.html", "a\\source.html", "/source.html"):
        with pytest.raises(ValueError, match="相对"):
            artifact.model_validate({**artifact.model_dump(), "path": path})
