#!/usr/bin/env python
"""Run three A-share annual PDFs through parse, storage, fact commit, and readback.

All database writes are made inside one transaction and rolled back. The 162-row
golden fixture covers exact PDF coordinates and cached Sina reference values.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLE_ROOT = BACKEND / "var" / "samples" / "a-share"
GOLDEN_PATH = BACKEND / "tests" / "fixtures" / "p2" / "a-share-annual-goldens.json"
sys.path.insert(0, str(BACKEND))

from p1_pdf_storage_contract import check_sources_and_replay

from app.chunking.tables import ChunkType
from app.config.settings import EnvSettings
from app.db.models.chunks import Chunk
from app.db.models.facts import Entity, Fact, FactGap, MetricDict
from app.db.models.ingest import Block, Document, Page, Table, TableCell
from app.db.session import (
    dispose_engine,
    get_session_factory,
    init_engine,
)
from app.facts.committer import (
    commit_facts,
    record_extraction_gaps,
    seed_metric_dict,
)
from app.facts.extractor import extract_facts
from app.facts.metric_dict import by_code
from app.facts.models import (
    Agreement,
    FactCandidate,
    PeriodPrecision,
    Scope,
)
from app.facts.query import query_facts
from app.facts.validation import OfficialObservation, validate_candidate
from app.ingest.header import header_path_levels
from app.ingest.models import ParseResult, TableData
from app.ingest.normalize import classify_cell, parse_number
from app.ingest.parser import parse_pdf
from app.ingest.store import StoreOutcome, store_document

SAMPLES = {
    "000001": "000001-annual.pdf",
    "600519": "600519-annual.pdf",
    "601318": "601318-annual.pdf",
}
SINA_TICKERS = {"000001": "sz000001", "600519": "sh600519", "601318": "sh601318"}
COUNTED_MODELS = {
    "documents": Document,
    "pages": Page,
    "blocks": Block,
    "tables": Table,
    "table_cells": TableCell,
    "chunks": Chunk,
    "entities": Entity,
    "facts": Fact,
    "fact_gaps": FactGap,
    "metric_dict": MetricDict,
}


def _golden_source_key(ticker: str, golden: dict[str, Any]) -> tuple[Any, ...]:
    return (
        ticker,
        golden["metric"],
        golden["table"],
        tuple(golden["cell"]),
        golden["period_start"],
        golden["period_end"],
        golden["scope"],
    )


def _fact_identity(ticker: str, golden: dict[str, Any]) -> tuple[Any, ...]:
    return (
        ticker,
        golden["metric"],
        golden["period_end"],
        golden["period_start"],
        golden["scope"],
    )


def _expected_source_pages(table: TableData) -> dict[str, Any] | None:
    """Build the row-to-page/bbox map directly from parsed PDF table metadata."""
    row_pages = table.row_pages
    if not row_pages and table.pages and table.grid:
        row_pages = [[table.pages[0]] for _ in table.grid]
    rows: dict[str, dict[str, Any]] = {}
    for row_idx, pages in enumerate(row_pages):
        if not pages:
            continue
        bboxes = (
            table.row_bboxes[row_idx]
            if row_idx < len(table.row_bboxes)
            else [None] * len(table.grid[row_idx])
        )
        rows[str(row_idx)] = {
            "pages": list(dict.fromkeys(pages)),
            "bboxes": [bbox.as_list() if bbox is not None else None for bbox in bboxes],
            **({"origin": table.row_origins[row_idx]} if row_idx < len(table.row_origins) else {}),
        }
    return {"rows": rows} if rows else None


async def _persisted_counts(session: AsyncSession) -> dict[str, int]:
    """Count every table this rollback probe is allowed to touch."""
    return {
        name: await session.scalar(select(func.count()).select_from(model)) or 0
        for name, model in COUNTED_MODELS.items()
    }


def _load_samples() -> tuple[dict[str, dict[str, Any]], dict[tuple[Any, ...], FactCandidate]]:
    """Parse PDFs before opening the DB transaction and bind all fixture rows to cells."""
    goldens = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    if len(goldens) != 162:
        raise ValueError(f"expected 162 A-share golden rows, got {len(goldens)}")

    samples: dict[str, dict[str, Any]] = {}
    candidate_by_source: dict[tuple[Any, ...], FactCandidate] = {}
    agreement_counts: Counter[str] = Counter()
    nonzero_reference_deltas = 0
    max_absolute_reference_delta = Decimal(0)
    for ticker, filename in SAMPLES.items():
        path = SAMPLE_ROOT / filename
        data = path.read_bytes()
        result = parse_pdf(data, filename=filename, ocr_enabled=True)
        candidates, gaps = extract_facts(result.tables, result.blocks)
        sample_goldens = [golden for golden in goldens if golden["ticker"] == ticker]
        candidate_matches = 0

        for golden in sample_goldens:
            period_end = date.fromisoformat(golden["period_end"])
            period_start = (
                date.fromisoformat(golden["period_start"]) if golden["period_start"] else None
            )
            source_cell = tuple(golden["cell"])
            matches = [
                candidate
                for candidate in candidates
                if candidate.metric_code == golden["metric"]
                and candidate.source_table_ordinal == golden["table"]
                and candidate.source_cell == source_cell
                and candidate.period_end == period_end
                and candidate.period_start == period_start
                and candidate.scope == Scope(golden["scope"])
            ]
            if len(matches) != 1:
                raise AssertionError(
                    f"{ticker} {golden['metric']} {period_end} {source_cell}: "
                    f"expected one parser candidate, found {len(matches)}"
                )
            candidate = matches[0]
            expected = Decimal(golden["pdf_value_cny"])
            reference = Decimal(golden["sina_value_cny"])
            if candidate.value is None or candidate.scale is None:
                raise AssertionError(f"{ticker} {golden['metric']} has incomplete value/scale")
            if candidate.value * candidate.scale != expected:
                raise AssertionError(
                    f"{ticker} {golden['metric']} {period_end}: "
                    f"candidate={candidate.value}*{candidate.scale} != PDF={expected}"
                )
            if candidate.period_precision is not PeriodPrecision.EXACT:
                raise AssertionError(f"{ticker} {golden['metric']} {period_end}: not exact period")
            if candidate.currency != golden["currency"] or not candidate.is_complete():
                raise AssertionError(
                    f"{ticker} {golden['metric']} {period_end}: incomplete caliber"
                )
            metric = by_code(golden["metric"])
            if metric is None:
                raise AssertionError(f"unknown metric in fixture: {golden['metric']}")
            observation = OfficialObservation(
                metric_code=golden["metric"],
                value=reference,
                currency=golden["currency"],
                period_end=period_end,
                period_start=period_start,
                scope=Scope(golden["scope"]),
                period_type=metric.period_type,
                entity_key=SINA_TICKERS[ticker],
                source_url="cached-sina-fixture",
                concept="sina-annual-golden",
            )
            # Sina's JSON cache serializes some float-origin values with tiny text
            # deltas; apply the same production tolerance as the golden regression.
            validation = validate_candidate(
                candidate, [observation], entity_key=SINA_TICKERS[ticker]
            )
            agreement_counts[validation.agreement.value] += 1
            if validation.agreement is not Agreement.MATCH:
                raise AssertionError(
                    f"{ticker} {golden['metric']} {period_end}: "
                    f"PDF/Sina validation={validation.agreement}, reason={validation.reason}"
                )
            delta = abs(validation.difference or Decimal(0))
            nonzero_reference_deltas += int(delta > 0)
            max_absolute_reference_delta = max(max_absolute_reference_delta, delta)
            candidate_by_source[_golden_source_key(ticker, golden)] = candidate
            candidate_matches += 1

        samples[ticker] = {
            "filename": filename,
            "data": data,
            "result": result,
            "candidates": candidates,
            "gaps": gaps,
            "goldens": sample_goldens,
            "sha256": hashlib.sha256(data).hexdigest(),
        }
        merged_tables = sum(len(set(table.pages)) > 1 for table in result.tables)
        merged_rows = sum(
            len(set(pages)) > 1 for table in result.tables for pages in table.row_pages
        )
        cells = sum(table.n_rows * table.n_cols for table in result.tables)
        print(
            f"PARSED {ticker}: sha256={samples[ticker]['sha256']} pages={len(result.pages)} "
            f"tables={len(result.tables)} cells={cells} candidates={len(candidates)} "
            f"gaps={len(gaps)} multi_page_tables={merged_tables} "
            f"multi_page_rows={merged_rows} goldens={candidate_matches}/{len(sample_goldens)}"
        )

    if len(candidate_by_source) != len(goldens):
        raise AssertionError(f"golden binding count {len(candidate_by_source)} != {len(goldens)}")
    print(
        f"INDEPENDENT SOURCE CHECK: {dict(agreement_counts)}; "
        f"nonzero serialized deltas={nonzero_reference_deltas}; "
        f"max absolute delta={max_absolute_reference_delta} CNY"
    )
    return samples, candidate_by_source


async def _readback_table_cells(
    session: AsyncSession,
    samples: dict[str, dict[str, Any]],
    doc_ids: dict[str, Any],
    failures: list[str],
) -> tuple[dict[tuple[str, int, int, int], Any], dict[tuple[str, int], Any]]:
    """Compare persisted matrices, including all numeric values and PDF coordinates."""
    ids = list(doc_ids.values())
    stored_tables = (
        (await session.execute(select(Table).where(Table.doc_id.in_(ids)).order_by(Table.ordinal)))
        .scalars()
        .all()
    )
    ticker_by_doc = {doc_id: ticker for ticker, doc_id in doc_ids.items()}
    table_by_key: dict[tuple[str, int], Table] = {}
    tabledata_by_key: dict[tuple[str, int], TableData] = {}
    for ticker, sample in samples.items():
        parsed: ParseResult = sample["result"]
        tabledata_by_key.update({(ticker, table.ordinal): table for table in parsed.tables})

    for stored in stored_tables:
        ticker = ticker_by_doc[stored.doc_id]
        key = (ticker, stored.ordinal)
        expected = tabledata_by_key.get(key)
        if expected is None:
            failures.append(f"{ticker} unexpected stored table ordinal={stored.ordinal}")
            continue
        table_by_key[key] = stored
        if (stored.n_rows, stored.n_cols) != (expected.n_rows, expected.n_cols):
            failures.append(
                f"{ticker} table {stored.ordinal} shape="
                f"{stored.n_rows}x{stored.n_cols} expected={expected.n_rows}x{expected.n_cols}"
            )
        if stored.spans_pages != expected.pages:
            failures.append(f"{ticker} table {stored.ordinal} spans_pages changed")
        if stored.source_pages != _expected_source_pages(expected):
            failures.append(f"{ticker} table {stored.ordinal} row page/bbox map changed")

    for ticker, sample in samples.items():
        expected_ordinals = {table.ordinal for table in sample["result"].tables}
        stored_ordinals = {ordinal for name, ordinal in table_by_key if name == ticker}
        if stored_ordinals != expected_ordinals:
            failures.append(
                f"{ticker} stored table count {len(stored_ordinals)} "
                f"!= parsed count {len(expected_ordinals)}"
            )

    table_ids = [table.table_id for table in stored_tables]
    cell_rows = (
        (
            await session.execute(
                select(
                    TableCell.table_id,
                    TableCell.row_idx,
                    TableCell.col_idx,
                    TableCell.cell_id,
                    TableCell.row_span,
                    TableCell.col_span,
                    TableCell.header_path,
                    TableCell.raw_text,
                    TableCell.norm_text,
                    TableCell.value_num,
                    TableCell.value_type,
                    TableCell.is_header,
                    TableCell.bbox,
                    TableCell.page_no,
                ).where(TableCell.table_id.in_(table_ids))
            )
        )
        .mappings()
        .all()
    )
    actual_cells: dict[tuple[Any, int, int], Any] = {
        (row["table_id"], row["row_idx"], row["col_idx"]): row for row in cell_rows
    }
    golden_cell_ids: dict[tuple[str, int, int, int], Any] = {}
    compared_cells = 0
    numeric_cells = 0

    for (ticker, ordinal), parsed_table in tabledata_by_key.items():
        stored_table = table_by_key.get((ticker, ordinal))
        if stored_table is None:
            continue
        levels = header_path_levels(parsed_table)
        for (
            row_idx,
            col_idx,
            text,
            row_span,
            col_span,
            bbox,
        ) in parsed_table.iter_cells():
            cell = actual_cells.get((stored_table.table_id, row_idx, col_idx))
            if cell is None:
                failures.append(f"{ticker} table {ordinal} missing cell ({row_idx},{col_idx})")
                continue
            expected_numeric = parse_number(text) if text is not None else None
            expected_bbox = bbox.as_list() if bbox is not None else None
            expected_page = (
                parsed_table.row_pages[row_idx][0]
                if row_idx < len(parsed_table.row_pages) and parsed_table.row_pages[row_idx]
                else parsed_table.page_no
            )
            expected = (
                parsed_table.raw_text_at(row_idx, col_idx),
                text,
                expected_numeric,
                row_span,
                col_span,
                levels.get(col_idx),
                classify_cell(text),
                row_idx < parsed_table.header_rows,
                expected_bbox,
                expected_page,
            )
            actual = (
                cell["raw_text"],
                cell["norm_text"],
                cell["value_num"],
                cell["row_span"],
                cell["col_span"],
                cell["header_path"],
                cell["value_type"],
                cell["is_header"],
                cell["bbox"],
                cell["page_no"],
            )
            if actual != expected and len(failures) < 30:
                failures.append(
                    f"{ticker} table {ordinal} cell ({row_idx},{col_idx}) "
                    f"roundtrip mismatch expected={expected!r} actual={actual!r}"
                )
            compared_cells += 1
            numeric_cells += int(expected_numeric is not None)
            golden_cell_ids[(ticker, ordinal, row_idx, col_idx)] = cell["cell_id"]

    expected_cells = sum(
        table.n_rows * table.n_cols
        for sample in samples.values()
        for table in sample["result"].tables
    )
    if compared_cells != expected_cells or len(cell_rows) != expected_cells:
        failures.append(
            f"table_cells compared={compared_cells}, read={len(cell_rows)}, "
            f"expected={expected_cells}"
        )
    print(
        f"TABLE/CELL READBACK: tables={len(table_by_key)}, cells={compared_cells}/"
        f"{expected_cells}, numeric_cells={numeric_cells}, "
        f"matrix/source metadata mismatches={len(failures)}"
    )
    return golden_cell_ids, table_by_key


async def _validate_facts(
    session: AsyncSession,
    samples: dict[str, dict[str, Any]],
    doc_ids: dict[str, Any],
    candidate_by_source: dict[tuple[Any, ...], FactCandidate],
    golden_cell_ids: dict[tuple[str, int, int, int], Any],
    table_by_key: dict[tuple[str, int], Table],
    failures: list[str],
) -> tuple[int, int]:
    """Query each unique golden identity and validate its cell and row chunk."""
    all_goldens = [golden for sample in samples.values() for golden in sample["goldens"]]
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for golden in all_goldens:
        groups[_fact_identity(golden["ticker"], golden)].append(golden)

    chunks = (
        await session.execute(
            select(Chunk.chunk_id, Chunk.table_id, Chunk.chunk_type, Chunk.row_idx).where(
                Chunk.doc_id.in_(list(doc_ids.values()))
            )
        )
    ).all()
    row_chunk_by_source = {
        (table_id, row_idx): chunk_id
        for chunk_id, table_id, chunk_type, row_idx in chunks
        if chunk_type is ChunkType.ROW and table_id is not None and row_idx is not None
    }

    checked = 0
    duplicate_groups = 0
    for identity, goldens in groups.items():
        ticker, metric_code, period_end_raw, period_start_raw, scope_raw = identity
        metric = by_code(metric_code)
        if metric is None:
            failures.append(f"unknown metric in fixture: {metric_code}")
            continue
        expected_values = {Decimal(golden["pdf_value_cny"]) for golden in goldens}
        # Sina float-origin text can differ in the last decimal places; each row's
        # source agreement was already checked with validate_candidate in _load_samples.
        if len(expected_values) != 1:
            failures.append(f"{identity}: duplicate PDF golden rows disagree on value")
            continue
        if len(goldens) > 1:
            duplicate_groups += 1

        end = date.fromisoformat(period_end_raw)
        start = date.fromisoformat(period_start_raw) if period_start_raw else None
        entity_id = (
            await session.execute(
                select(Entity.entity_id).where(Entity.name == f"p2-a-share-{ticker}")
            )
        ).scalar_one_or_none()
        if entity_id is None:
            failures.append(f"missing entity for {ticker}")
            continue
        views = await query_facts(
            session,
            entity_id=entity_id,
            metric_code=metric_code,
            period_end=end,
            period_start=start,
            period_type=metric.period_type.value,
            scope=scope_raw,
            currency="CNY",
        )
        if len(views) != 1:
            failures.append(f"{identity}: query_facts returned {len(views)} rows")
            continue

        view = views[0]
        expected_value = next(iter(expected_values))
        allowed_sources = {
            (golden["table"], golden["cell"][0], golden["cell"][1]) for golden in goldens
        }
        source = (view.source.table_ordinal, view.source.row, view.source.col)
        selected_goldens = [
            golden
            for golden in goldens
            if (
                golden["table"],
                golden["cell"][0],
                golden["cell"][1],
            )
            == source
        ]
        if not selected_goldens:
            failures.append(f"{identity}: query selected non-golden source {source}")
            continue
        selected_candidate = candidate_by_source[_golden_source_key(ticker, selected_goldens[0])]
        table_row = table_by_key.get((ticker, view.source.table_ordinal))
        expected_cell_id = golden_cell_ids.get(
            (ticker, view.source.table_ordinal, view.source.row, view.source.col)
        )
        expected_chunk_id = (
            row_chunk_by_source.get((table_row.table_id, view.source.row)) if table_row else None
        )
        ok = (
            view.scaled_value == expected_value
            and view.value == selected_candidate.value
            and view.scale == selected_candidate.scale
            and view.unit == selected_candidate.unit
            and view.scope == scope_raw
            and view.period_end == end
            and view.period_start == start
            and view.period_type == metric.period_type.value
            and view.period_precision == PeriodPrecision.EXACT.value
            and view.currency == "CNY"
            and view.source_authority == "statement"
            and view.source_format.startswith("pdf_")
            and source in allowed_sources
            and view.source.cell_id is not None
            and view.source.cell_id == expected_cell_id
            and view.source.chunk_id is not None
            and view.source.chunk_id == expected_chunk_id
        )
        checked += 1
        if not ok:
            failures.append(
                f"{identity}: value={view.scaled_value} source={source} "
                f"authority={view.source_authority} cell={view.source.cell_id} "
                f"chunk={view.source.chunk_id}; expected={expected_value} "
                f"source in {sorted(allowed_sources)} cell={expected_cell_id} "
                f"chunk={expected_chunk_id}"
            )

    print(
        f"FACT READBACK: {checked}/{len(groups)} unique golden identities; "
        f"fixture_rows={len(all_goldens)}, duplicate_identity_groups={duplicate_groups}"
    )
    return checked, duplicate_groups


async def main() -> int:
    # Parse and bind goldens before opening a transaction so slow PDF work holds no DB lock.
    samples, candidate_by_source = _load_samples()
    settings = EnvSettings()
    init_engine(settings.database_url)
    factory = get_session_factory()
    failures: list[str] = []
    try:
        async with factory() as session:
            baseline = await _persisted_counts(session)
            print(f"BASELINE: {baseline}")
            seeded = await seed_metric_dict(session)
            print(f"METRICS SEEDED: {seeded}")

            doc_ids: dict[str, Any] = {}
            store_reports: dict[str, StoreOutcome] = {}
            total = Counter()
            for ticker, sample in samples.items():
                result: ParseResult = sample["result"]
                outcome = await store_document(
                    session,
                    data=sample["data"],
                    result=result,
                    filename=sample["filename"],
                )
                doc_ids[ticker] = outcome.doc_id
                store_reports[ticker] = outcome
                entity_name = f"p2-a-share-{ticker}"
                entity = (
                    await session.execute(select(Entity).where(Entity.name == entity_name))
                ).scalar_one_or_none()
                if entity is None:
                    entity = Entity(name=entity_name, ticker=ticker, market="CN")
                    session.add(entity)
                    await session.flush()

                fact_report = await commit_facts(
                    session,
                    entity_id=entity.entity_id,
                    document_id=outcome.doc_id,
                    candidates=sample["candidates"],
                )
                gap_rows = await record_extraction_gaps(
                    session,
                    entity_id=entity.entity_id,
                    document_id=outcome.doc_id,
                    gaps=sample["gaps"],
                )
                total["tables"] += len(result.tables)
                total["cells"] += sum(table.n_rows * table.n_cols for table in result.tables)
                total["candidates"] += len(sample["candidates"])
                total["facts_written"] += fact_report.written
                total["conflicts"] += fact_report.rejected_conflicts
                total["duplicates"] += fact_report.duplicates
                total["committer_gaps"] += fact_report.gaps
                total["unresolved"] += fact_report.unresolved_cells
                total["extraction_gaps"] += gap_rows
                print(
                    f"INGESTED {ticker}: created={outcome.created} "
                    f"pages={outcome.n_pages or len(result.pages)} "
                    f"tables={len(result.tables)} cells="
                    f"{sum(table.n_rows * table.n_cols for table in result.tables)} "
                    f"chunks={outcome.n_chunks} {fact_report.summary()} "
                    f"extraction_gaps={gap_rows}"
                )

            await session.flush()
            golden_cell_ids, table_by_key = await _readback_table_cells(
                session, samples, doc_ids, failures
            )
            await check_sources_and_replay(session, samples, doc_ids, golden_cell_ids, table_by_key)
            checked, duplicate_groups = await _validate_facts(
                session,
                samples,
                doc_ids,
                candidate_by_source,
                golden_cell_ids,
                table_by_key,
                failures,
            )
            expected_unique_identities = len(
                {_fact_identity(g["ticker"], g) for s in samples.values() for g in s["goldens"]}
            )
            if checked != expected_unique_identities:
                failures.append(
                    f"fact query count {checked} != fixture unique identities "
                    f"{expected_unique_identities}"
                )
            if duplicate_groups != 2:
                failures.append(f"expected 2 same-value duplicate groups, found {duplicate_groups}")
            if total["unresolved"]:
                failures.append(f"committer left {total['unresolved']} unresolved source cells")

            # Snapshot the diagnostics before rollback, then prove every affected table is clean.
            print(f"FACT PIPELINE TOTALS: {dict(total)}")
            gaps_before_rollback = await session.scalar(select(func.count()).select_from(FactGap))
            await session.rollback()
            after = await _persisted_counts(session)
            rollback_ok = after == baseline
            print(f"FACT_GAPS IN TRANSACTION: {gaps_before_rollback}")
            print(f"AFTER ROLLBACK: {after}")
            print(f"ROLLBACK BASELINE MATCH: {rollback_ok}")
            if not rollback_ok:
                failures.append("database row counts changed after rollback")

        if failures:
            for failure in failures[:50]:
                print(f"FAIL: {failure}")
            print(f"P2 A-share PDF database e2e: FAIL ({len(failures)} failures)")
            return 1
        print("P2 A-share PDF database e2e: PASS")
        return 0
    finally:
        await dispose_engine()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
