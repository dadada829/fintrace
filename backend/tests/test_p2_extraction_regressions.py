"""首次完整开发验收的真实主表失败直接进入回归，禁止修改 gold 分母。"""

from __future__ import annotations

import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.authority import AUTHORITY_RANK, table_authority
from app.facts.extractor import extract_table, resolve_column_scopes
from app.facts.llm_extractor import SuggestionBatch, ground_suggestions
from app.facts.models import Scope
from app.ingest.html_authority import section_authority
from app.ingest.normalize import detect_report_currency
from app.ingest.pdf_context import annotate_pdf_context
from app.ingest.pdf_numbers import repair_pdf_numeric_cells
from app.ingest.store import build_table_row

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_development_tables import restored_table  # noqa: E402
from scripts.p2_gold_contract import load_manifest  # noqa: E402

FIXTURES = ROOT / "backend/tests/fixtures/p2/development-tables-v1"
MANIFEST = load_manifest(ROOT / "docs/reviews/p2-development-v1/manifest.json")[0]
DOCUMENTS = [
    p.stem for p in FIXTURES.glob("*.json") if p.stem not in {"ledger", "authority-comparisons"}
]


def fixture(document):
    return json.loads((FIXTURES / f"{document}.json").read_bytes())


def tables_for(record):
    tables = []
    for raw in record["tables"]:
        table = restored_table(raw["table"])
        if table.page_no is not None:
            page = record["original_pages"][str(table.page_no)]
            repair_pdf_numeric_cells(table, page["words"])
            annotate_pdf_context(table, page["page_dict"])
        declaration = record.get("report_currency_original")
        if declaration and table.currency is None:
            table.currency = detect_report_currency(declaration["text"])
        tables.append((table, Scope(raw["scope"]) if raw["scope"] else None))
    return tables


@pytest.mark.parametrize("document", DOCUMENTS)
def test_real_primary_tables_keep_frozen_identities_and_pin_known_gold_contract_gap(document):
    record = fixture(document)
    tables = tables_for(record)
    candidates = [
        (candidate, table)
        for table, scope in tables
        for candidate in extract_table(table, scope=scope).candidates
    ]
    failed = []
    for fact in MANIFEST.facts:
        if fact.document_id != document:
            continue
        matches = []
        for candidate, table in candidates:
            if (
                candidate.metric_code != fact.metric_code
                or candidate.scope != fact.scope
                or candidate.period_type != fact.period_type
                or candidate.period_end.isoformat() != fact.period_end
                or (candidate.period_start.isoformat() if candidate.period_start else None)
                != fact.period_start
                or candidate.unit != fact.unit
                or candidate.scale != fact.scale
                or candidate.currency != fact.currency
                or candidate.value != Decimal(fact.value)
            ):
                continue
            for source in fact.sources:
                if candidate.source_cell != (source.row, source.col):
                    continue
                if source.page is None:
                    located = table.ordinal == source.table_ordinal
                else:
                    box = table.cell_bboxes.get(candidate.source_cell)
                    located = (
                        table.page_no == source.page
                        and box is not None
                        and all(
                            abs(a - b) <= 0.01
                            for a, b in zip(
                                (box.x0, box.y0, box.x1, box.y1), source.bbox, strict=True
                            )
                        )
                    )
                if located:
                    matches.append(candidate)
        if not matches:
            failed.append(fact.case_id)
    known_gold_gap = (
        {
            "ashare-600031-2024-total_revenue-2024",
            "ashare-600031-2024-total_revenue-2023",
        }
        if document == "ashare-600031-2024"
        else set()
    )
    # 原表“营业总收入”属于词典 total_operating_revenue；候审包误用了 total_revenue。
    # 保留真实标签问题，禁止更改生产指标含义来追分；完整业务评测仍评分全部冻结事实。
    assert set(failed) == known_gold_gap, f"原主表仍未返回冻结事实：{failed}"


def test_mixed_consolidated_and_parent_columns_ground_separately_for_both_channels():
    table, scope = tables_for(fixture("ashare-000333-2024"))[0]
    candidates = [
        c
        for c in extract_table(table, scope=scope).candidates
        if c.metric_code == "cash_and_equivalents"
    ]
    assert {(c.scope, c.period_end.year, c.value) for c in candidates} == {
        (Scope.CONSOLIDATED, 2024, Decimal("140410308")),
        (Scope.CONSOLIDATED, 2023, Decimal("81673846")),
        (Scope.PARENT, 2024, Decimal("18441820")),
        (Scope.PARENT, 2023, Decimal("30260602")),
    }
    suggestions = SuggestionBatch.model_validate(
        {"suggestions": [{"metric_code": "cash_and_equivalents", "row": 6, "col": 4}]}
    )
    extra, gaps = ground_suggestions(table, suggestions, scope=scope)
    assert len(extra) == 1 and extra[0].scope == Scope.PARENT and not gaps
    table.grid[2] = [""] * table.n_cols
    assert all(value is None for value in resolve_column_scopes(table, scope).values())


def test_report_currency_requires_financial_report_declaration_and_preserves_unknown():
    record = fixture("ashare-002594-2024")
    assert detect_report_currency(record["report_currency_original"]["text"]) == "CNY"
    assert detect_report_currency("人民币普通股，单位：万元") is None
    assert detect_report_currency("本公司记账本位币为人民币") is None


def test_walmart_current_maturities_do_not_compete_with_noncurrent_long_term_debt():
    table, scope = next((t, s) for t, s in tables_for(fixture("wmt-2025")) if t.ordinal == 51)
    assert "due within one year" in table.grid[28][0].lower()
    candidates = [
        c for c in extract_table(table, scope=scope).candidates if c.metric_code == "long_term_debt"
    ]
    assert {(c.period_end.year, c.value, c.source_cell) for c in candidates} == {
        (2025, Decimal("33401"), (33, 6)),
        (2024, Decimal("36132"), (33, 12)),
    }


def test_sany_original_operating_total_and_sales_have_distinct_existing_metric_identities():
    record = fixture("ashare-600031-2024")
    table, scope = next((t, s) for t, s in tables_for(record) if t.ordinal == 3)
    candidates = extract_table(table, scope=scope).candidates
    current = {c.metric_code: c for c in candidates if c.period_end.year == 2024}
    gold = next(f for f in MANIFEST.facts if f.case_id == "ashare-600031-2024-total_revenue-2024")
    assert current["total_operating_revenue"].value == Decimal(gold.value)
    assert current["total_operating_revenue"].source_cell == (
        gold.sources[0].row,
        gold.sources[0].col,
    )
    assert current["total_revenue"].value == Decimal("77773391")
    assert current["total_revenue"].value != Decimal(gold.value)


def test_negative_cell_repair_requires_unique_complete_original_word_and_records_proof():
    record = fixture("ashare-600036-2024")
    table = restored_table(record["tables"][1]["table"])
    cell = (14, 2)
    original = table.grid[cell[0]][cell[1]]
    box = table.cell_bboxes[cell]
    repair_pdf_numeric_cells(table, [])
    assert table.grid[cell[0]][cell[1]] == original
    words = record["original_pages"][str(table.page_no)]["words"]
    repair_pdf_numeric_cells(table, words)
    assert table.grid[cell[0]][cell[1]] == "(162,994)"
    assert table.raw_text_at(*cell) == original and table.cell_bboxes[cell] == box
    assert table.numeric_cell_repairs
    import uuid

    stored = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())
    assert stored["extract_quality"]["numeric_cell_repairs"] == table.numeric_cell_repairs
    table = restored_table(record["tables"][1]["table"])
    repair_pdf_numeric_cells(table, words + words)
    assert table.grid[cell[0]][cell[1]] == original


def test_real_regression_input_bytes_remain_frozen():
    for record in json.loads((FIXTURES / "ledger.json").read_bytes()):
        assert (
            hashlib.sha256((FIXTURES / record["file"]).read_bytes()).hexdigest() == record["sha256"]
        )


def test_actual_summary_and_note_winners_no_longer_outrank_primary_statements():
    captured = json.loads((FIXTURES / "authority-comparisons.json").read_bytes())
    failed = []
    for case in captured["cases"]:
        primary = next(
            r["table"]
            for r in fixture(case["document_id"])["tables"]
            if r["table"]["ordinal"] == case["primary_ordinal"]
        )
        other = captured["other_tables"][case["other_key"]]
        if (
            AUTHORITY_RANK[table_authority(restored_table(primary))]
            <= AUTHORITY_RANK[table_authority(restored_table(other))]
        ):
            failed.append((case["case_id"], case["other_key"]))
    assert not failed, failed


def test_real_management_section_heading_and_body_references_have_different_authority():
    captured = json.loads((FIXTURES / "authority-comparisons.json").read_bytes())
    actual_heading = captured["section_contexts"]["meta-2024:9"]
    assert section_authority(actual_heading) == "mda"
    assert (
        section_authority(
            'See Note 13 in Part II, Item 8, "Financial Statements and Supplementary Data"'
        )
        is None
    )
    assert section_authority("Item 8. Financial Statements and Supplementary Data") == "unknown"


def test_ragged_grid_coordinate_is_skipped_not_an_index_error():
    """`cell_bboxes` 的坐标来自版面识别，与 `grid` 的行/列数不保证一致。

    跨页合并与隐藏排版空列都会造成错位。越界坐标跳过即可——这本就是"恢复不了"
    的一种，不该让整个摄取任务 IndexError 崩掉。
    """
    from app.ingest.models import BBox, TableData

    table = TableData(
        grid=[["Total assets", "(100"], ["Total liabilities", "(200"]],
        cell_bboxes={
            (0, 1): BBox(0, 0, 10, 10),
            (99, 1): BBox(0, 0, 10, 10),  # 行越界
            (1, 99): BBox(0, 0, 10, 10),  # 列越界（该行只有 2 列）
        },
    )
    before = [row[:] for row in table.grid]
    # 空 words：没有任何可恢复的完整负数词元，但也不许崩
    repair_pdf_numeric_cells(table, [])
    assert table.grid == before
    assert table.raw_overrides == {}


def test_negative_ragged_grid_coordinate_is_skipped_not_written_elsewhere():
    """负坐标会绕到表格末尾，放过它等于把别处的数值写进最后一行。

    `table.grid[row][col] = complete` 在 `row=-1` 时是合法写操作——一次静默的
    数据污染，比 IndexError 难发现得多。
    """
    from app.ingest.models import BBox, TableData

    table = TableData(
        grid=[["Total assets", "(100"], ["Total liabilities", "(200"]],
        cell_bboxes={
            (0, 1): BBox(0, 0, 10, 10),
            (-1, 1): BBox(0, 0, 10, 10),  # 负行：Python 会当成最后一行
            (1, -1): BBox(0, 0, 10, 10),  # 负列
        },
    )
    before = [row[:] for row in table.grid]
    repair_pdf_numeric_cells(table, [])
    assert table.grid == before
    assert table.raw_overrides == {}
