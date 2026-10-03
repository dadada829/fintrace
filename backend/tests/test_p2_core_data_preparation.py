"""真实核心报告冻结：消费历史、成员替换、来源字节和逐字制品防线。"""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_prepare_core_data import (  # noqa: E402 -- 真实数据准备 CLI 的冻结契约
    validate_binding,
    validate_members,
    write_json,
)

SELECTION = json.loads((ROOT / "backend/tests/fixtures/p2/p2-core-selection-v1.json").read_bytes())
ROSTER = json.loads((ROOT / "backend/tests/fixtures/p2/p2-core-roster-v1.json").read_bytes())
INVENTORY = json.loads((ROOT / "docs/reviews/p2-data-v1/inventory.json").read_bytes())
CONSUMED = json.loads((ROOT / "backend/tests/fixtures/p1/holdout-consumption-v1.json").read_bytes())


def test_actual_twenty_report_members_and_byte_frozen_output(tmp_path):
    validate_members(SELECTION, INVENTORY, CONSUMED)
    documents = validate_binding(ROSTER, SELECTION)
    assert len(documents) == 20
    assert {d.document_id for d in documents if d.split == "holdout"} == {
        "pg-2024",
        "pep-2024",
        "ashare-600887-2024",
        "ashare-601088-2024",
    }
    output = tmp_path / "roster.json"
    write_json(output, ROSTER)
    assert (
        output.read_bytes()
        == (ROOT / "backend/tests/fixtures/p2/p2-core-roster-v1.json").read_bytes()
    )
    with pytest.raises(FileExistsError):
        write_json(output, {})


def test_actual_consumed_aapl_cannot_be_reclassified_unseen():
    selection = deepcopy(SELECTION)
    aapl = next(d for d in selection["documents"] if d["document_id"] == "aapl-2025")
    aapl.update(split="holdout", previously_consumed=False, archive_path=None)
    with pytest.raises(ValueError, match="已使用主体"):
        validate_members(selection, INVENTORY, CONSUMED)


def test_new_holdout_consumption_flag_is_not_ignored():
    selection = deepcopy(SELECTION)
    pep = next(d for d in selection["documents"] if d["document_id"] == "pep-2024")
    pep["previously_consumed"] = True
    with pytest.raises(ValueError, match="已使用主体"):
        validate_members(selection, INVENTORY, CONSUMED)


@pytest.mark.parametrize("damage", ["duplicate_report", "missing_report"])
def test_report_denominator_cannot_be_replaced_by_duplicate_or_dropped(damage):
    selection = deepcopy(SELECTION)
    if damage == "duplicate_report":
        selection["documents"][-1] = deepcopy(selection["documents"][-2])
    else:
        selection["documents"].pop()
    with pytest.raises(ValueError, match=r"原报告重复|各10份"):
        validate_members(selection, INVENTORY, CONSUMED)


@pytest.mark.parametrize("damage", ["summary", "year", "url", "old_bytes_as_new", "candidate"])
def test_actual_roster_mutations_fail_binding(damage):
    roster = deepcopy(ROSTER)
    if damage == "summary":
        roster["counts"]["holdout"] += 1
    elif damage == "year":
        roster["documents"][0]["report_year"] -= 1
    elif damage == "url":
        roster["documents"][0]["artifact"]["source_url"] = roster["documents"][1]["artifact"][
            "source_url"
        ]
    elif damage == "old_bytes_as_new":
        roster["documents"][-1]["artifact"]["sha256"] = next(
            iter(SELECTION["archive_before_download"].values())
        )
    else:
        roster["production_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        validate_binding(roster, SELECTION)
