"""贵州茅台真实第七页被列界切开的正文，及错误源格拒绝回归。"""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path

import pymupdf
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.p3_gold_contract import content_sha256
from scripts.p3_public_binding import original_region_cells

FIXTURE = Path(__file__).parent / "fixtures/p3/original-source-context-v1"


@pytest.fixture
def region():
    data = json.loads((FIXTURE / "maotai-region.json").read_bytes())
    raw = (FIXTURE / "maotai-page7.pdf").read_bytes()
    assert content_sha256(raw) == data["fixture_pdf_sha256"]
    with pymupdf.open(stream=raw, filetype="pdf") as pdf:
        yield pdf[0], data


def mapped(page, data):
    return original_region_cells(
        page, data["unit"]["locator"]["bbox"], data["unit"]["quote"], data["cells"]
    )


def test_real_maotai_whole_paragraph_maps_to_eight_original_cells(region) -> None:
    page, data = region
    result = mapped(page, data)
    assert len(result) == 8
    assert len({c["cell_id"] for c in result}) == 8
    assert {c["ordinal"] for c in result} == {18}
    assert {c["row_idx"] for c in result} == {63, 64, 66}
    # 第五个跨列字形仍有原格与原页佐证，不能因整个 word 跨列就当缺正文。
    assert "公司主要业务是茅台酒及系列" in result[0]["raw_text"]


def test_refuse_changed_punctuation_in_approved_original_quote(region) -> None:
    page, original = region
    data = deepcopy(original)
    data["unit"]["quote"] = data["unit"]["quote"].replace("。", "，")
    assert mapped(page, data) == []


def test_refuse_missing_original_cell(region) -> None:
    page, original = region
    data = deepcopy(original)
    first = mapped(page, data)[0]["cell_id"]
    data["cells"] = [c for c in data["cells"] if c["cell_id"] != first]
    assert mapped(page, data) == []


def test_refuse_changed_cell_text_even_if_original_page_matches(region) -> None:
    page, original = region
    data = deepcopy(original)
    first = mapped(page, data)[0]["cell_id"]
    next(c for c in data["cells"] if c["cell_id"] == first)["raw_text"] += "臆造"
    assert mapped(page, data) == []


def test_refuse_same_text_at_wrong_geometry(region) -> None:
    page, original = region
    data = deepcopy(original)
    first = mapped(page, data)[0]["cell_id"]
    next(c for c in data["cells"] if c["cell_id"] == first)["bbox"] = [0, 0, 1, 1]
    assert mapped(page, data) == []


def test_row_order_is_recovered_from_real_geometry(region) -> None:
    page, original = region
    data = deepcopy(original)
    data["cells"].reverse()
    assert [c["cell_id"] for c in mapped(page, data)] == [
        c["cell_id"] for c in mapped(page, original)
    ]
