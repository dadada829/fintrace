"""真实五题复核包的摘要、范围与负责人结论拒绝回归。"""

import json
import shutil
import sys
from pathlib import Path
from typing import cast

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.p3_public_negatives import PROPOSALS, ROOT, load_semantic_review

PACKET = ROOT / "docs/review/2026-10-11-p3-five-negative-semantic-evidence"


@pytest.fixture
def packet(tmp_path: Path) -> Path:
    for name in ("review-request.json", "review-receipt.json", "evidence.json", "review.md"):
        shutil.copyfile(PACKET / name, tmp_path / name)
    return tmp_path


def proposals() -> list[dict]:
    return cast(list[dict], json.loads(PROPOSALS.read_bytes())["proposals"])


def change_receipt(packet: Path, key: str, value: object) -> None:
    path = packet / "review-receipt.json"
    data = json.loads(path.read_bytes())
    data[key] = value
    path.write_text(json.dumps(data), encoding="utf-8")


def test_actual_five_controls_bind_owner_and_36_original_year_records(packet: Path) -> None:
    reviewed = load_semantic_review(packet, proposals())
    assert len(reviewed) == 5
    assert sum(r["year_mention_records"] for r in reviewed.values()) == 36
    assert all(r["review_receipt_sha256"] for r in reviewed.values())
    assert load_semantic_review(None, proposals()) == {}


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("status", "pending"),
        ("reviewer_role", "engineer"),
        ("package_sha256", "0" * 64),
        ("proposals_sha256", "0" * 64),
        ("actual_user_response", ""),
    ],
)
def test_refuse_unsigned_or_wrong_review_scope(packet: Path, key: str, value: object) -> None:
    change_receipt(packet, key, value)
    with pytest.raises(ValueError, match="not_authorized_or_bound"):
        load_semantic_review(packet, proposals())


def test_refuse_modified_original_evidence(packet: Path) -> None:
    path = packet / "evidence.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="file_drift"):
        load_semantic_review(packet, proposals())


def test_refuse_missing_fifth_conclusion(packet: Path) -> None:
    receipt = json.loads((packet / "review-receipt.json").read_bytes())
    receipt["conclusions"].pop("proposal-dev-no_evidence-2")
    change_receipt(packet, "conclusions", receipt["conclusions"])
    with pytest.raises(ValueError, match="five_controls_incomplete"):
        load_semantic_review(packet, proposals())


def test_refuse_changed_question_or_original_source(packet: Path) -> None:
    for field in ("query", "source_sha256"):
        rows = proposals()
        row = next(p for p in rows if p["control"]["control_id"] == "proposal-train-no_evidence-1")
        row["control" if field == "query" else "precondition"][field] = "changed"
        with pytest.raises(ValueError, match="control_or_original_source_drift"):
            load_semantic_review(packet, rows)
