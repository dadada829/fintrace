"""Exercise the offline checks for frozen HTTP timing receipts."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.adr0079_http_fast_score import (
    ArchiveBinding,
    Counters,
    PairReceipt,
    score_archive,
    verify_archive,
)
from scripts.p3_gold_contract import canonical_sha256


def _write(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")


@pytest.fixture
def archive(tmp_path):
    files = {"backend/app/example.py": "a" * 64}
    setup = {
        "warmup_pairs": 1,
        "measured_pairs": 4,
        "order": "reverse every two pairs",
        "development_reference_ms": 50,
        "seeds": [[2024, "original question"]],
    }
    binding = {
        "candidate_sha256": canonical_sha256(files),
        "setup_sha256": canonical_sha256(setup),
        "execution": "isolated_development_http",
    }
    manifest = {**binding, "files": files, "setup": setup}
    _write(tmp_path / "binding.json", manifest)
    pairs = []
    for index, added_ns in enumerate([400_000_000, 10_000_000, 50_000_001, -100_000_000, 0]):
        seq = index + 1
        row = {
            **binding,
            "seq": seq,
            "kind": "explicit" if index % 2 == 0 else "follow_up",
            "warmup": index == 0,
            "order": ["v1", "v2"] if index // 2 % 2 == 0 else ["v2", "v1"],
            "arms": {
                lane: {
                    "request_sha256": canonical_sha256([seq, lane]),
                    "response_sha256": "b" * 64,
                    "status": 200,
                    "latency_ns": 100_000_000 + (added_ns if lane == "v2" else 0),
                    "evidence_sha256": "c" * 64,
                }
                for lane in ("v1", "v2")
            },
            "same_answer": True,
            "added_ns": added_ns,
        }
        _write(tmp_path / f"pair-{seq:02}.json", row)
        pairs.append(PairReceipt.model_validate(row))
    counters = Counters(
        model_dispatches=0,
        model_ledger_rows=0,
        history_reads=0,
        published_episodes={"v1": 0, "v2": 6},
    )
    report = score_archive(ArchiveBinding.model_validate(manifest), pairs, counters)
    _write(tmp_path / "report.json", report)
    return tmp_path


def test_recomputes_paired_p95_excluding_warmup_and_applies_unrounded_limit(archive):
    result = verify_archive(archive)
    assert result["pairs"] == result["answers_equal"] == 4
    assert result["v1_p95_ms"] == 100 and result["v2_p95_ms"] == 150
    assert result["added_p95_ms"] == 50
    assert result["added_p95_ms_by_kind"] == {"explicit": 50, "follow_up": 10}
    assert not result["within_development_reference"]


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("setup_sha256", "f" * 64, "binding differs"),
        ("seq", 3, "sequence, kind, order or warmup"),
        ("added_ns", 0, "latency difference"),
        ("same_answer", False, "matching evidence"),
    ],
)
def test_rejects_mismatched_pair_fields(archive, field, value, error):
    path = archive / "pair-02.json"
    row = json.loads(path.read_text(encoding="utf-8"))
    _write(path, {**row, field: value})
    with pytest.raises(ValueError, match=error):
        verify_archive(archive)


def test_detects_edit_with_unchanged_latency_statistics(archive):
    path = archive / "pair-01.json"
    row = json.loads(path.read_text(encoding="utf-8"))
    row["arms"]["v2"]["response_sha256"] = "f" * 64
    _write(path, row)
    with pytest.raises(ValueError, match="saved report differs"):
        verify_archive(archive)


def test_rejects_incomplete_archive(archive):
    (archive / "pair-04.json").unlink()
    with pytest.raises(ValueError, match="pair files are missing"):
        verify_archive(archive)
