"""v4已消费首跑的34条缺失直接回归；原格、主体与拒收边界不随修复漂移。"""

import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.extractor import extract_table, resolve_column_scopes
from app.facts.llm_extractor import SuggestionBatch, ground_suggestions
from app.facts.models import Scope
from app.ingest.models import Extractor
from app.ingest.normalize import detect_unit_declaration, detect_unit_scale, parse_number
from app.ingest.pdf_context import annotate_pdf_context

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_development_tables import restored_table  # noqa: E402
from scripts.p2_gold_contract import load_manifest  # noqa: E402

FIXTURE = ROOT / "backend/tests/fixtures/p2/v4-consumed-regressions-v1/tsingtao-2024.json"
MANIFEST, DIGEST = load_manifest(ROOT / "docs/reviews/p2-core-labels-v4/manifest.json")
FACTS = [f for f in MANIFEST.facts if f.document_id == "ashare-600600-2024"]


def tables():
    record = json.loads(FIXTURE.read_bytes())
    result = []
    for raw in record["tables"]:
        table = restored_table(raw["table"])
        annotate_pdf_context(table, record["original_pages"][str(table.page_no)])
        result.append(table)
    return result


def main_table():
    return next(t for t in tables() if t.extractor is Extractor.PDF_LINES and t.page_no == 85)


def suggestions(row, col, metric="cash_and_equivalents"):
    return SuggestionBatch.model_validate(
        {"suggestions": [{"metric_code": metric, "row": row, "col": col}]}
    )


@pytest.mark.parametrize("fact", FACTS, ids=lambda f: f.case_id)
def test_each_actual_v4_no_data_returns_frozen_value_identity_and_original_cell(fact):
    matches = []
    for table in tables():
        for candidate in extract_table(table, scope=Scope.CONSOLIDATED).candidates:
            if (
                candidate.metric_code == fact.metric_code
                and candidate.scope is Scope.CONSOLIDATED
                and candidate.period_end.isoformat() == fact.period_end
                and candidate.period_start is None
                and candidate.period_type.value == fact.period_type
                and candidate.unit == fact.unit
                and candidate.scale == fact.scale
                and candidate.currency == fact.currency
                and candidate.value == Decimal(fact.value)
                and candidate.is_complete()
            ):
                row, col = candidate.source_cell
                box = table.cell_bboxes[row, col]
                assert parse_number(table.grid[row][col]) == Decimal(fact.value)
                # lines/text两种抽表矩形可以不同，须指向同一个真实原页金额词元。
                words = json.loads(FIXTURE.read_bytes())["original_pages"][str(table.page_no)][
                    "words"
                ]
                original = [
                    word
                    for word in words
                    if parse_number(word[4]) == Decimal(fact.value)
                    and box.x0 <= (word[0] + word[2]) / 2 <= box.x1
                    and box.y0 <= (word[1] + word[3]) / 2 <= box.y1
                    and any(
                        source.page == table.page_no
                        and source.bbox[0] <= (word[0] + word[2]) / 2 <= source.bbox[2]
                        and source.bbox[1] <= (word[1] + word[3]) / 2 <= source.bbox[3]
                        for source in fact.sources
                    )
                ]
                assert len(original) == 1
                matches.append(candidate)
    assert matches, fact.case_id


def test_source_and_failed_gold_bytes_are_unchanged():
    assert len(FACTS) == 34
    assert DIGEST == "690723aa58f883209778fe16ed76273ea421e1d960de9ffc502f7bed69e84172"
    assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == (
        "375ca7b5c007ef4d3c7bd60b379cdcaaaff0f4f9af07494a865cedc68c1c64b2"
    )


def test_explicit_local_yuan_declaration_overrides_the_earlier_thousand_unit():
    record = json.loads(FIXTURE.read_bytes())
    assert all(t["table"]["scale"] == 1000 for t in record["tables"])
    assert detect_unit_scale("人民币元") == ("元", 1)
    assert detect_unit_declaration("人民币元") == ("元", 1, "declaration")
    assert detect_unit_scale("人民币千元") == ("千", 1000)
    assert detect_unit_declaration("本公司记账本位币为人民币") == (None, None, "none")
    assert all(t.unit == "元" and t.scale == 1 and t.unit_source == "table" for t in tables())
    assert json.loads(FIXTURE.read_bytes())["original_sha256"] == (
        "30587da5c430903d58bf32d0d554f587987f227f960c45bc0b16daf6a2f2f83d"
    )


def test_offset_scope_headers_ground_both_channels_at_the_amount_cell():
    table = main_table()
    assert resolve_column_scopes(table, Scope.CONSOLIDATED)[6] is Scope.CONSOLIDATED
    assert resolve_column_scopes(table, Scope.CONSOLIDATED)[12] is Scope.PARENT
    for col, scope, value in (
        (6, Scope.CONSOLIDATED, "17978772896"),
        (12, Scope.PARENT, "4441690675"),
    ):
        candidates, gaps = ground_suggestions(table, suggestions(3, col), scope=Scope.CONSOLIDATED)
        assert not gaps and len(candidates) == 1
        assert candidates[0].scope is scope and candidates[0].value == Decimal(value)
        assert candidates[0].source_cell == (3, col)


def test_missing_scope_geometry_does_not_guess_from_adjacent_column():
    table = main_table()
    table.cell_bboxes.pop((1, 7))
    assert resolve_column_scopes(table, Scope.CONSOLIDATED)[6] is None
    candidates, gaps = ground_suggestions(table, suggestions(3, 6), scope=Scope.CONSOLIDATED)
    assert not candidates and gaps


def test_ambiguous_scope_geometry_does_not_fall_back_to_nearest_column_index():
    table = main_table()
    edge = table.cell_bboxes[1, 7].x1
    table.numeric_column_edges[6] = edge - 10
    table.numeric_column_edges[9] = edge + 10
    assert resolve_column_scopes(table, Scope.CONSOLIDATED)[6] is None


def test_conflicting_scope_headers_leave_the_value_column_unresolved():
    table = main_table()
    table.grid[2][6] = "母公司"
    assert resolve_column_scopes(table, Scope.CONSOLIDATED)[6] is None
    candidates, gaps = ground_suggestions(table, suggestions(3, 6), scope=Scope.CONSOLIDATED)
    assert not candidates and gaps


def test_body_scope_words_cannot_replace_missing_headers():
    table = main_table()
    table.grid[1] = [""] * table.n_cols
    table.grid[7][6] = "合并"
    assert all(s is None for s in resolve_column_scopes(table, Scope.CONSOLIDATED).values())


def test_parent_borrowing_never_fills_dashed_consolidated_cells():
    table = next(t for t in tables() if t.extractor is Extractor.PDF_LINES and t.page_no == 86)
    candidates = extract_table(table, scope=Scope.CONSOLIDATED).candidates
    borrowing = [c for c in candidates if c.metric_code == "short_term_borrowings"]
    assert borrowing and all(c.scope is Scope.PARENT for c in borrowing)
    assert borrowing[0].value == Decimal("600620000")
    candidates, gaps = ground_suggestions(
        table, suggestions(3, 6, "short_term_borrowings"), scope=Scope.CONSOLIDATED
    )
    assert not candidates and gaps


@pytest.mark.parametrize("row,metric", [(5, "accounts_receivable_net"), (9, "inventories")])
def test_compound_note_references_are_allowed_but_note_prose_is_rejected(row, metric):
    table = main_table()
    candidates, gaps = ground_suggestions(
        table, suggestions(row, 6, metric), scope=Scope.CONSOLIDATED
    )
    assert len(candidates) == 1 and not gaps
    table.grid[row][3] += ",未经核对金额"
    candidates, gaps = ground_suggestions(
        table, suggestions(row, 6, metric), scope=Scope.CONSOLIDATED
    )
    assert not candidates and gaps
    assert not any(
        c.metric_code == metric
        for c in extract_table(table, scope=Scope.CONSOLIDATED).candidates
        if c.source_cell[0] == row
    )
