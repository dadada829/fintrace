"""Adobe 实际三题来源更正：审批绑定、原文锚点及其余 157 题不变。"""

from __future__ import annotations

import gzip
import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.rag.original_html import OriginalHtmlRegion

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import p3_public_source_corrections as corrections  # noqa: E402
from scripts.p3_evidence_match import SourceCatalog  # noqa: E402
from scripts.p3_gold_contract import GoldManifest  # noqa: E402
from scripts.p3_public_binding import LiveSources  # noqa: E402
from scripts.p3_public_corpus import PublicSource  # noqa: E402

PACKET = ROOT / "docs/review/2026-10-11-p3-adobe-source-corrections-evidence"
BASE = ROOT / "docs/evaluation/p3/public-train-dev-160-draft-v1"


def actual_inputs(tmp_path, monkeypatch):
    directory = tmp_path / "reviewed"
    shutil.copytree(PACKET, directory)
    raw = (BASE / "gold.json").read_bytes()
    gold = GoldManifest.model_validate_json(raw)
    catalog = SourceCatalog.model_validate_json((BASE / "sources.json").read_bytes())
    original = ROOT / "backend/tests/fixtures/p3/complete-source-v1/adbe-2024-original.html.gz"
    path = tmp_path / "adbe-2024.html"
    path.write_bytes(gzip.decompress(original.read_bytes()))
    source = PublicSource(
        document=next(d for d in catalog.documents if d.document_id == "adbe-2024"),
        path=path,
        year=2024,
    )
    return gold, catalog, raw, directory, [source]


def change(directory, name, **values):
    data = json.loads((directory / name).read_bytes())
    data.update(values)
    (directory / name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def test_actual_approved_three_corrections_preserve_queries_numeric_truth_and_denominator(
    tmp_path, monkeypatch
):
    inputs = actual_inputs(tmp_path, monkeypatch)
    gold, catalog, receipt = corrections.apply_source_corrections(*inputs)
    original = inputs[0]
    changed = set(receipt["question_ids"])
    assert receipt["questions_changed"] == 3
    assert receipt["new_original_units"] == 2
    assert len(gold.cases) == len(original.cases) == 160
    assert len(catalog.units) == len(inputs[1].units) + 2
    for old, new in zip(original.cases, gold.cases, strict=True):
        assert new.query == old.query and new.answer_slots == old.answer_slots
        assert len(new.evidence_groups) == len(old.evidence_groups)
        if old.gold_id not in changed:
            assert new == old
    narrative = [c for c in gold.cases if c.gold_id in changed]
    assert any(
        "Adobe Experience Platform" in g.alternatives[0].quote
        for c in narrative
        for g in c.evidence_groups
        if g.space == "narrative"
    )


@pytest.mark.parametrize("fault", ["status", "digest", "owner", "response", "question_ids"])
def test_review_receipt_rejects_missing_or_wrong_independent_approval(tmp_path, monkeypatch, fault):
    inputs = actual_inputs(tmp_path, monkeypatch)
    field, value = {
        "status": ("status", "draft"),
        "digest": ("packet_sha256", "0" * 64),
        "owner": ("reviewer_role", "engineer"),
        "response": ("actual_owner_response", "自动核对通过"),
        "question_ids": ("question_ids", []),
    }[fault]
    change(inputs[3], "review-receipt.json", **{field: value})
    with pytest.raises(ValueError, match="independent_review_missing"):
        corrections.apply_source_corrections(*inputs)


def test_changed_reviewed_package_is_refused(tmp_path, monkeypatch):
    inputs = actual_inputs(tmp_path, monkeypatch)
    with (inputs[3] / "review.md").open("a", encoding="utf-8") as stream:
        stream.write("changed")
    with pytest.raises(ValueError, match="review_packet_drift"):
        corrections.apply_source_corrections(*inputs)


@pytest.mark.parametrize("fault", ["quote", "anchor"])
def test_correct_approval_cannot_substitute_wrong_original_text(tmp_path, monkeypatch, fault):
    inputs = actual_inputs(tmp_path, monkeypatch)
    packet = json.loads((PACKET / "corrections.json").read_bytes())
    new = packet["corrections"][0]["new_source"]
    region = OriginalHtmlRegion(
        new["quote"] + (" changed" if fault == "quote" else ""),
        source_anchor=new["locator"]["source_anchor"] + ("wrong" if fault == "anchor" else ""),
    )
    monkeypatch.setattr(corrections, "read_html_regions", lambda raw, source_sha256: (region,))
    with pytest.raises(ValueError, match="original_quote_or_anchor_mismatch"):
        corrections.apply_source_corrections(*inputs)


@pytest.mark.parametrize("fault", [None, "changed_live_text", "missing_chunk"])
def test_original_dom_and_live_canonical_block_are_both_replayed(tmp_path, monkeypatch, fault):
    inputs = actual_inputs(tmp_path, monkeypatch)
    _, catalog, _ = corrections.apply_source_corrections(*inputs)
    packet = json.loads((PACKET / "corrections.json").read_bytes())
    anchors = {r["new_source"]["locator"]["source_anchor"] for r in packet["corrections"]}
    subset = SourceCatalog.model_validate(
        {
            **catalog.model_dump(mode="json"),
            "units": [
                u.model_dump(mode="json")
                for u in catalog.units
                if u.locator.source_anchor in anchors
            ],
            "contexts": [],
        }
    )
    data = json.loads(
        (
            ROOT / "backend/tests/fixtures/p3/complete-source-v1/adbe-live-block-binding.json"
        ).read_bytes()
    )

    class Connection:
        def execute(self, statement, parameters=None):
            if statement.startswith("SELECT doc_id"):
                rows = data["documents"]
            elif statement.startswith("SELECT block_id"):
                rows = [b for b in data["blocks"] if b["source_anchor"] == parameters[1]]
                if fault == "changed_live_text":
                    rows = [{**b, "text": "unrelated original text"} for b in rows]
            else:
                rows = next(
                    b["chunks"] for b in data["blocks"] if b["order_index"] == parameters[1]
                )
                if fault == "missing_chunk":
                    rows = []
            return SimpleNamespace(fetchall=lambda: rows)

    live = LiveSources(Connection(), subset)
    live.load()  # 两个实际节点的原文无 . 后插入空格；入库规范化块含该空格。
    assert not live.units
    live.load_original_html_blocks({"adbe-2024": inputs[4][0]})
    if fault:
        assert not live.units
    else:
        assert len(live.units) == 2 and not live.missing
        assert all(v["canonical_block_replay_exact"] for v in live.units.values())
        assert all(
            v["mapping_kind"] == "original_html_context_for_live_block" for v in live.units.values()
        )


def test_actual_source_bytes_tampering_is_refused(tmp_path, monkeypatch):
    inputs = actual_inputs(tmp_path, monkeypatch)
    inputs[4][0].path.write_bytes(b"wrong original")
    with pytest.raises(ValueError, match="source_bytes_drift"):
        corrections.apply_source_corrections(*inputs)
