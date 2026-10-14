"""补充校准负例只选择固定公开原件，不能读取私有来源或重复题目。"""

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_prepare_calibration_negatives import control_for, select_sources
from scripts.p3_public_corpus import inventory
from scripts.p3_public_negatives import PROPOSALS


def test_fixed_12_controls_use_distinct_public_sources_outside_previous_negative_documents():
    sources, _ = inventory()
    selected = select_sources(sources)
    controls = [control_for(s) for s in selected]
    previous = json.loads(PROPOSALS.read_bytes())["proposals"]
    old_documents = {d for p in previous for d in p["control"]["document_ids"]}
    old_queries = {p["control"]["query"] for p in previous}
    assert len(controls) == 12
    assert sum(c.split == "train" for c in controls) == 11
    assert sum(c.split == "dev" for c in controls) == 1
    assert len({c.query for c in controls}) == 12
    assert all(c.expected_sufficiency == "insufficient" for c in controls)
    assert all(not set(c.document_ids) & old_documents for c in controls)
    assert all(c.query not in old_queries for c in controls)


@pytest.mark.parametrize("fault", ["private", "wrong_split", "future_year", "duplicate_hash"])
def test_source_scope_is_rejected_before_original_bytes_are_read(fault):
    sources, _ = inventory()
    selected = select_sources(sources)
    target = selected[0]
    changes = {
        "private": {"split": "holdout", "exposure": "unseen"},
        "wrong_split": {"split": "dev"},
        "duplicate_hash": {"source_sha256": selected[1].document.source_sha256},
    }
    changed = (
        replace(target, year=2028)
        if fault == "future_year"
        else replace(target, document=target.document.model_copy(update=changes[fault]))
    )
    rows = [
        changed if s.document.document_id == target.document.document_id else s for s in sources
    ]
    with pytest.raises(ValueError, match=r"public_scope_invalid|sources_not_independent"):
        select_sources(rows)


def test_duplicate_registered_source_is_rejected():
    sources, _ = inventory()
    with pytest.raises(ValueError, match="duplicate_source"):
        select_sources([*sources, sources[0]])
