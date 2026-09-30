#!/usr/bin/env python
"""在真实 HTML/PDF 孪生年报上验证事实层 PDF 行结构闸门。"""

from __future__ import annotations

import hashlib
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples"
sys.path.insert(0, str(BACKEND))

from app.facts.extractor import extract_facts, extract_table
from app.facts.models import Agreement, PeriodPrecision, Scope
from app.facts.validation import validate_candidate
from app.ingest.parser import parse_html_filing, parse_pdf

# These are one-based pages containing primary audited statements in the cached PDF
# twins. Keeping this explicit page set makes the table-level probe repeatable.
PROBE_PAGES = {
    "aapl-10k": {35, 39, 43},
    "baba-20f": {86, 87, 88, 89, 90},
    "jpm-10k": {337, 340, 341, 342},
    "msft-10k": {116, 117, 118, 119, 125, 129, 130},
    "tsla-10k": {66, 67, 68, 69, 70, 74},
}
MAJOR_KINDS = {"balance_sheet", "income_statement", "cash_flow"}


def _truth_facts(path: Path) -> list:
    """Use the HTML twin's audited statement facts as a row/value reference."""
    result = parse_html_filing(path.read_bytes(), filename=path.name)
    candidates, _gaps = extract_facts(result.tables, result.blocks)
    return [candidate for candidate in candidates if candidate.source_authority == "statement"]


def evaluate(
    stem: str, pages: set[int]
) -> tuple[Counter, Counter, int, int, int, set[tuple], set[tuple]]:
    html_path = SAMPLES / "html" / f"{stem}.htm"
    pdf_path = SAMPLES / "pdf" / f"{stem}.pdf"
    if not html_path.exists() or not pdf_path.exists():
        print(f"{stem}: SKIP twin missing html={html_path.exists()} pdf={pdf_path.exists()}")
        return Counter(), Counter(), 0, 0, 0, set(), set()

    html_facts = _truth_facts(html_path)
    pdf_result = parse_pdf(pdf_path.read_bytes(), filename=pdf_path.name, page_numbers=pages)
    guard_rejections: Counter[str] = Counter()
    table_counts: Counter[str] = Counter()
    accepted = 0
    coarse_year_matches = 0
    exact_period_matches = 0
    year_precision_blocked = 0
    matched_goldens: set[tuple] = set()
    matched_exact_goldens: set[tuple] = set()

    print(
        f"\n{stem}: PDF sha256={hashlib.sha256(pdf_path.read_bytes()).hexdigest()} "
        f"pages={sorted(pages)} parsed_tables={len(pdf_result.tables)}"
    )
    for table in pdf_result.tables:
        if table.statement_kind.value not in MAJOR_KINDS:
            continue
        key = "low_quality" if table.quality.is_low_quality else "quality_pass"
        table_counts[key] += 1
        extraction = extract_table(table, scope=Scope.CONSOLIDATED)
        pdf_gaps = [gap for gap in extraction.gaps if gap.reason.startswith("PDF ")]
        guard_rejections.update(gap.reason for gap in pdf_gaps)
        for candidate in extraction.candidates:
            accepted += 1
            same_metric_value_year = [
                fact
                for fact in html_facts
                if fact.metric_code == candidate.metric_code
                and fact.value == candidate.value
                and fact.period_end is not None
                and candidate.period_end is not None
                and fact.period_end.year == candidate.period_end.year
            ]
            if same_metric_value_year:
                coarse_year_matches += 1
                matched_goldens.add(
                    (
                        candidate.metric_code,
                        candidate.period_end.year,
                        str(candidate.value),
                    )
                )
            exact = [
                fact for fact in same_metric_value_year if fact.period_end == candidate.period_end
            ]
            if exact and candidate.period_precision is PeriodPrecision.EXACT:
                exact_period_matches += 1
                matched_exact_goldens.add(
                    (
                        candidate.metric_code,
                        candidate.period_end.isoformat(),
                        str(candidate.value),
                    )
                )
            if candidate.period_precision is PeriodPrecision.YEAR:
                validation = validate_candidate(candidate, [], entity_key=stem)
                if validation.agreement is Agreement.NO_DATA and "精确日期" in (
                    validation.reason or ""
                ):
                    year_precision_blocked += 1
                    # Extraction can recover the value, but year-only dates cannot
                    # enter exact-period validation as if 12-31 were source data.
                    year_validation = (
                        f" validation={validation.agreement} reason={validation.reason}"
                    )
                else:
                    year_validation = ""
            else:
                year_validation = ""
            print(
                f"  ACCEPT page={table.pages} table={table.ordinal} "
                f"shape={table.n_rows}x{table.n_cols} "
                f"quality={'low' if table.quality.is_low_quality else 'pass'} "
                f"kind={table.statement_kind.value} "
                f"format={table.extractor.value} metric={candidate.metric_code} "
                f"label={candidate.label!r} value={candidate.value} period={candidate.period_end} "
                f"precision={candidate.period_precision} cell={candidate.source_cell} "
                f"html_same_value_year={bool(same_metric_value_year)} "
                f"html_exact_period={bool(exact)}{year_validation}"
            )
        if pdf_gaps:
            print(
                f"  TABLE page={table.pages} shape={table.n_rows}x{table.n_cols} "
                f"quality={'low' if table.quality.is_low_quality else 'pass'} "
                f"accepted={len(extraction.candidates)} "
                f"rejected={dict(Counter(g.reason for g in pdf_gaps))}"
            )

    print(
        f"  summary tables={dict(table_counts)} accepted={accepted} "
        f"guard_rejections={dict(guard_rejections)} "
        f"html_same_value_year={coarse_year_matches} exact_period={exact_period_matches} "
        f"year_precision_no_data={year_precision_blocked}"
    )
    return (
        table_counts,
        guard_rejections,
        coarse_year_matches,
        exact_period_matches,
        year_precision_blocked,
        matched_goldens,
        matched_exact_goldens,
    )


def main() -> int:
    totals: Counter[str] = Counter()
    rejections: Counter[str] = Counter()
    year_matches = 0
    exact_matches = 0
    skipped = 0
    observed: dict[str, set[tuple]] = {}
    exact_observed: dict[str, set[tuple]] = {}
    year_precision_blocks: dict[str, int] = {}
    for stem, pages in PROBE_PAGES.items():
        (
            tables,
            blocked,
            coarse,
            exact,
            year_blocks,
            matches,
            exact_matches_for_sample,
        ) = evaluate(stem, pages)
        observed[stem] = matches
        exact_observed[stem] = exact_matches_for_sample
        year_precision_blocks[stem] = year_blocks
        if not tables and not blocked and coarse == 0 and exact == 0:
            skipped += 1
        totals.update(tables)
        rejections.update(blocked)
        year_matches += coarse
        exact_matches += exact

    baba_expected = {
        ("goodwill", 2025, "255501"),
        ("total_assets", 2025, "1804227"),
    }
    baba_matched = observed.get("baba-20f", set()) & baba_expected
    baba_ok = baba_matched == baba_expected
    print(f"BABA FY2025 statement label/value goldens: {len(baba_matched)}/2 matched")
    msft_expected = {
        ("total_assets", "2025-06-30", "619003"),
        ("total_assets", "2024-06-30", "512163"),
    }
    msft_matched = exact_observed.get("msft-10k", set()) & msft_expected
    msft_ok = msft_matched == msft_expected
    print(f"MSFT exact-period total_assets PDF goldens: {len(msft_matched)}/2 matched")
    baba_year_blocked = year_precision_blocks.get("baba-20f", 0)
    baba_year_ok = baba_year_blocked == 2
    print(f"BABA year-only candidates rejected by exact-period validation: {baba_year_blocked}/2")

    quality_rejections = sum(
        count for reason, count in rejections.items() if reason.startswith("PDF 质量闸门")
    )
    label_rejections = sum(
        count for reason, count in rejections.items() if reason.startswith("PDF 标签")
    )
    guard_ok = quality_rejections >= 20 and label_rejections >= 3
    print(
        f"PDF guard rejection floors: quality={quality_rejections} (>=20), "
        f"incomplete_label={label_rejections} (>=3)"
    )

    print(
        f"\nP2 pdf_guard totals: tables={dict(totals)} rejected={dict(rejections)} "
        f"HTML same-value/year rows={year_matches} exact-period rows={exact_matches} "
        f"skipped={skipped}"
    )
    # BABA's audited balance sheet is the known positive case: the intact PDF text
    # path should yield the same FY2025 labels/values while preserving YEAR precision.
    return (
        1
        if skipped
        or year_matches == 0
        or not baba_ok
        or not msft_ok
        or not baba_year_ok
        or not guard_ok
        else 0
    )


if __name__ == "__main__":
    raise SystemExit(main())
