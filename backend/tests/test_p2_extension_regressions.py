"""已消费扩展的真实拼格、日期精度与人工旧网格身份失败回归。"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

from app.facts.extractor import extract_table
from app.facts.llm_extractor import SuggestionBatch, ground_suggestions
from app.facts.models import Scope
from app.ingest.continuations import _append
from app.ingest.periods import detect_period_columns

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_development_tables import restored_table  # noqa: E402
from scripts.p2_pdf_acceptance_probe import original_review_grid  # noqa: E402

FIXTURES = ROOT / "backend/tests/fixtures/p2/extension-regressions-v1"


def record(name):
    return json.loads((FIXTURES / name).read_bytes())


def test_quarterly_multiple_original_amounts_cannot_be_joined_by_either_channel():
    case = record("quarterly-multiple-amounts.json")
    table = restored_table(case["table"])
    assert table.grid[20][4] == "133 211"
    assert [w[4] for w in case["original_words_in_source_bbox"]] == ["133", "211"]
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    assert not any(c.source_cell == (20, 4) for c in result.candidates)
    assert any("多个独立数字片段" in g.reason and g.row == 20 for g in result.gaps)
    # 同行其他精确期间的原格继续可用，不因为某一格粘列丢掉整行。
    assert any(c.source_cell == (20, 2) for c in result.candidates)
    batch = SuggestionBatch.model_validate(
        {"suggestions": [{"metric_code": "other_income", "row": 20, "col": 4}]}
    )
    candidates, gaps = ground_suggestions(table, batch, scope=Scope.CONSOLIDATED)
    assert not candidates and len(gaps) == 1
    assert "多个独立数字片段" in gaps[0].reason


@pytest.mark.parametrize("ordinal", [0, 3])
def test_original_hk_statement_date_supplies_exact_month_and_day_to_year_positions(ordinal):
    case = record("hk-explicit-statement-date.json")
    table = restored_table(next(t for t in case["tables"] if t["ordinal"] == ordinal))
    periods = detect_period_columns(table)
    assert {p.period_end.isoformat() for p in periods.values()} == {"2024-12-31", "2023-12-31"}
    assert all(p.precision == "exact" for p in periods.values())
    if ordinal == 0:
        assert {p.period_start.isoformat() for p in periods.values()} == {
            "2024-01-01",
            "2023-01-01",
        }


@pytest.mark.parametrize("problem", ["year_only", "contradictory", "invalid"])
def test_hk_date_inheritance_requires_one_valid_complete_statement_declaration(problem):
    case = record("hk-explicit-statement-date.json")
    table = restored_table(case["tables"][0])
    if problem == "year_only":
        table.grid[2][0] = "For the year ended 2024"
    elif problem == "invalid":
        table.grid[2][0] = "For the year ended 31 February 2024"
    else:
        table.grid[1][0] = "For the year ended 30 June 2023"
    periods = detect_period_columns(table)
    assert periods and all(p.precision == "year" for p in periods.values())


def test_original_pdf_review_grid_is_reproduced_without_reverting_production_repair():
    case = record("pdf-reviewed-negative-repair.json")
    table = restored_table(case["current"][0]["table"])
    assert original_review_grid(table) == case["case"]["grid"]
    assert table.grid[47][6] == "(565)"
    assert original_review_grid(table)[47][6] == "(565"
    table.grid[47][6] = "565"
    with pytest.raises(ValueError, match="修复记录与当前生产网格不一致"):
        original_review_grid(table)


def test_extension_regression_source_bytes_remain_frozen():
    for entry in record("ledger.json"):
        assert (
            hashlib.sha256((FIXTURES / entry["file"]).read_bytes()).hexdigest() == entry["sha256"]
        )


def test_original_continuation_repair_proofs_follow_logical_cell_coordinates():
    case = record("pdf-continuation-negative-proof.json")
    assert len(case["pairs"]) == 1
    pair = case["pairs"][0]
    left, right = restored_table(pair["left"]), restored_table(pair["right"])
    _append(left, right, {int(col): target for col, target in pair["mapping"].items()})
    assert original_review_grid(left) == case["case"]["grid"]
    assert [(p["row"], p["col"]) for p in left.numeric_cell_repairs] == [(78, 6), (81, 6)]
    assert left.grid[78][6] == "(19,154)" and left.raw_overrides[78, 6] == "(19,154"
    assert left.row_pages[78] == [40]
    assert left.row_origins[78]["row"] == 10
    assert left.row_origins[78]["columns"]["6"] == 3
    assert (
        left.numeric_cell_repairs[0]["original_word_bbox"]
        == right.numeric_cell_repairs[0]["original_word_bbox"]
    )
    left.numeric_cell_repairs[0]["row"] = 0
    assert right.numeric_cell_repairs[0]["row"] == 10
