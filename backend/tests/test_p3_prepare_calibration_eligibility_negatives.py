"""新增文本负例固定公开范围、主题与原批准隔离的回归。"""

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_prepare_calibration_eligibility_negatives import (
    PREVIOUS_SUPPLEMENT,
    control_for,
    select_sources,
)
from scripts.p3_public_corpus import inventory
from scripts.p3_public_negatives import PROPOSALS


def test_six_text_controls_have_fixed_splits_and_do_not_reuse_approved_questions():
    sources, _ = inventory()
    selected = select_sources(sources)
    controls = [control_for(s) for s in selected]
    previous = json.loads(PROPOSALS.read_bytes())["proposals"]
    previous += json.loads(
        (PREVIOUS_SUPPLEMENT / "controls-and-original-contexts.json").read_bytes()
    )
    old_queries = {r["control"]["query"] for r in previous}
    assert len(controls) == len({c.query for c in controls}) == 6
    assert sum(c.split == "train" for c in controls) == 3
    assert sum(c.split == "dev" for c in controls) == 3
    assert all(c.category == "no_evidence" for c in controls)
    assert all(c.expected_sufficiency == "insufficient" for c in controls)
    assert all(c.query not in old_queries for c in controls)


@pytest.mark.parametrize("fault", ["private", "wrong_split", "future_year", "duplicate_hash"])
def test_invalid_source_is_rejected_before_original_read(fault):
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
    with pytest.raises(ValueError, match=r"public_scope_invalid|sources_not_distinct"):
        select_sources(rows)


def test_duplicate_source_registration_is_rejected():
    sources, _ = inventory()
    with pytest.raises(ValueError, match="duplicate_source"):
        select_sources([*sources, sources[0]])
