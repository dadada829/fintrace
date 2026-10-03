"""真实 PDF 字形交叠的审计回归：只认唯一原格词，不拼接邻行金额。"""

import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_validate_legacy_labels import cell_text, number  # noqa: E402

CASES = json.loads(
    (ROOT / "backend/tests/fixtures/p2/pdf-cell-word-regression-v1.json").read_bytes()
)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["metric"])
def test_real_cell_word_excludes_glyph_overlap_from_neighbor_row(case):
    text = cell_text(case["words"], case["bbox"])
    assert text == case["expected_word"]
    assert number(text) == Decimal(case["expected_word"].replace(",", ""))


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["metric"])
def test_actual_multirow_clip_cannot_be_joined_into_a_fake_amount(case):
    with pytest.raises(ValueError, match="不是唯一有限金额"):
        number(case["textbox_intersection_text"])


def test_actual_ambiguous_multiline_region_is_rejected():
    case = CASES[1]
    box = case["bbox"]
    expanded = [box[0], box[1] - 1, box[2], box[3] + 18]
    with pytest.raises(ValueError, match="多个词"):
        cell_text(case["words"], expanded)
