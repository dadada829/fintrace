"""离线盘点登记原件与逐表修复清单；不连接数据库或供应商。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from collections import Counter
from dataclasses import asdict
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.extractor import extract_facts
from app.facts.metric_dict import by_code
from app.facts.source_snapshot import freeze_source
from app.facts.xbrl import CONCEPT_MAP
from app.ingest.normalize import normalize_text, parse_number
from app.ingest.parser import _decode_html, parse_document
from app.rag.original_html import read_html_regions

DEFAULT_PLAN = ROOT / "docs/review/2026-10-28-other-table-inventory-evidence/plan.json"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def checked_bytes(path: str, sha256: str) -> bytes:
    target = (ROOT / path).resolve()
    if not target.is_relative_to(ROOT):
        raise ValueError("source_outside_workspace")
    data = target.read_bytes()
    if digest(data) != sha256:
        raise ValueError(f"source_hash_mismatch:{path}")
    return data


class NativeContexts(HTMLParser):
    """独立回读原件的context／unit定义，避免仅相信解析器附加的期间。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.contexts: dict[str, dict] = {}
        self.units: dict[str, list[str]] = {}
        self.context: dict | None = None
        self.unit: list[str] | None = None
        self.field: str | None = None
        self.buffer: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        local = tag.rsplit(":", 1)[-1]
        attributes = dict(attrs)
        if local == "context":
            self.context = {"dimensions": []}
            self.contexts[attributes["id"]] = self.context
        elif local == "unit":
            self.unit = []
            self.units[attributes["id"]] = self.unit
        elif (
            self.context is not None
            and local
            in {"identifier", "instant", "startdate", "enddate", "explicitmember", "typedmember"}
        ) or (self.unit is not None and local == "measure"):
            self.field = local
            self.buffer = []

    def handle_data(self, data: str) -> None:
        if self.field:
            self.buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        local = tag.rsplit(":", 1)[-1]
        if local == self.field:
            value = "".join(self.buffer).strip()
            if self.context is not None:
                if local in {"explicitmember", "typedmember"}:
                    self.context["dimensions"].append(value)
                else:
                    self.context[local] = value
            elif self.unit is not None and local == "measure":
                self.unit.append(value)
            self.field = None
        if local == "context":
            self.context = None
        elif local == "unit":
            self.unit = None


def source_bindings() -> dict[str, str]:
    files = [*sorted((ROOT / "backend/app").rglob("*.py")), Path(__file__)]
    return {path.relative_to(ROOT).as_posix(): digest(path.read_bytes()) for path in files}


def expand_reviews(groups: list[dict], ordinals: set[int]) -> dict[int, dict]:
    reviews: dict[int, dict] = {}
    for group in groups:
        for ordinal in group["ordinals"]:
            if ordinal in reviews:
                raise ValueError(f"duplicate_table_review:{ordinal}")
            reviews[ordinal] = {key: value for key, value in group.items() if key != "ordinals"}
    if set(reviews) != ordinals:
        raise ValueError(f"table_review_coverage_mismatch:{sorted(set(reviews) ^ ordinals)}")
    return reviews


def candidate_data(candidate: object) -> dict:
    return json.loads(json.dumps(asdict(candidate), ensure_ascii=False, default=str))


def check_reference(spec: dict, table: object, contexts: NativeContexts, regions: dict) -> dict:
    row, col = spec["row"], spec["col"]
    cell = (row, col)
    metric = by_code(spec["metric_code"])
    if metric is None or spec["concept"] not in CONCEPT_MAP.get(metric.code, ()):
        raise ValueError("reference_metric_semantics_mismatch")
    if (metric.period_type.value == "point_in_time") != (spec["period_start"] is None):
        raise ValueError("reference_metric_period_type_mismatch")
    value = parse_number(table.grid[row][col])
    if value != Decimal(spec["value"]):
        raise ValueError("reference_value_mismatch")
    if table.cell_concepts.get(cell) != spec["concept"]:
        raise ValueError("reference_concept_mismatch")
    if table.cell_dimensions.get(cell):
        raise ValueError("reference_has_dimensions")
    context_ref = table.cell_context_refs[cell]
    context = contexts.contexts[context_ref]
    expected_period = (spec["period_end"], spec["period_start"])
    native_period = (context.get("instant", context.get("enddate")), context.get("startdate"))
    if table.cell_periods.get(cell) != expected_period or native_period != expected_period:
        raise ValueError("reference_period_mismatch")
    if context["dimensions"] or context["identifier"].lstrip("0") != spec["entity_key"]:
        raise ValueError("reference_entity_or_scope_mismatch")
    if (
        table.unit != spec["unit"]
        or table.scale != spec["scale"]
        or table.cell_currencies.get(cell) != spec["currency"]
    ):
        raise ValueError("reference_unit_mismatch")
    unit_ref = table.cell_unit_refs[cell]
    if contexts.units[unit_ref] != ["iso4217:" + spec["currency"]]:
        raise ValueError("reference_native_unit_mismatch")
    quote = regions[(table.ordinal, row, col)]
    if parse_number(normalize_text(quote)) != value:
        raise ValueError("reference_original_quote_mismatch")
    return {
        **spec,
        "label": table.grid[row][table.label_column],
        "raw_quote": quote,
        "raw_quote_sha256": digest(quote.encode("utf-8")),
        "context_ref": context_ref,
        "native_context": context,
        "unit_ref": unit_ref,
        "dimensions": [],
        "scope": "consolidated",
        "period_type": "duration" if spec["period_start"] else "point_in_time",
        "expected_source_authority": "note",
        "parsed_source_authority": table.source_authority,
        "baseline_extracted_from_this_table": False,
    }


def inventory_document(spec: dict, roster: dict, archive: zipfile.ZipFile) -> dict:
    identity = roster[spec["document_id"]]
    if (
        identity["exposure"] != "seen"
        or identity["requested_split"] not in {"train", "dev"}
        or identity["source_sha256"] != spec["sha256"]
        or identity["entity_key"] != spec["entity_key"]
    ):
        raise ValueError("public_seen_source_binding_mismatch")
    data = checked_bytes(spec["path"], spec["sha256"])
    html, warnings = _decode_html(data)
    if warnings:
        raise ValueError("lossy_source_decode")
    native = NativeContexts()
    native.feed(html)
    native.close()
    parsed = parse_document(data, filename=spec["path"])
    _, snapshot_sha = freeze_source(parsed)
    candidates, gaps = extract_facts(parsed.tables, parsed.blocks)
    ordinals = {table.ordinal for table in parsed.tables}
    if len(ordinals) != len(parsed.tables):
        raise ValueError("duplicate_parsed_ordinal")
    reviews = expand_reviews(spec["review_groups"], ordinals)
    regions = {
        (region.table_ordinal, region.row_idx, region.col_idx): region.quote
        for region in read_html_regions(data, source_sha256=spec["sha256"])
        if region.table_ordinal is not None
    }
    references = []
    inventory = []
    for table in parsed.tables:
        review = reviews[table.ordinal]
        table_gaps = [asdict(gap) for gap in gaps if gap.table_ordinal == table.ordinal]
        inventory.append(
            {
                "ordinal": table.ordinal,
                "source_locator": {"format": "html", "table_ordinal": table.ordinal},
                "grid_sha256": digest(canonical(table.grid)),
                "statement_kind": table.statement_kind.value,
                "source_authority": table.source_authority,
                "title": table.title,
                "rows": table.n_rows,
                "cols": table.n_cols,
                "header_rows": table.header_rows,
                "head": table.grid[: max(table.header_rows, 4)],
                "labels": [row[table.label_column] for row in table.grid],
                "quality": table.quality.as_dict(),
                "baseline_candidates": sum(
                    c.source_table_ordinal == table.ordinal for c in candidates
                ),
                "baseline_gaps": table_gaps,
                **review,
            }
        )
        targets = [ref for ref in spec["references"] if ref["table_ordinal"] == table.ordinal]
        if targets and table.statement_kind.value != "other":
            raise ValueError("reference_not_other_table")
        if targets and any(c.source_table_ordinal == table.ordinal for c in candidates):
            raise ValueError("reference_table_already_extracted")
        for target in targets:
            reference = check_reference(
                {**target, "entity_key": spec["entity_key"]}, table, native, regions
            )
            matched = [
                candidate
                for candidate in candidates
                if candidate.metric_code == target["metric_code"]
                and str(candidate.period_end) == target["period_end"]
                and (str(candidate.period_start) if candidate.period_start else None)
                == target["period_start"]
                and candidate.value == Decimal(target["value"])
                and candidate.scope is not None
                and candidate.scope.value == "consolidated"
                and candidate.unit == target["unit"]
                and candidate.scale == target["scale"]
                and candidate.currency == target["currency"]
            ]
            reference["existing_same_value_candidate_sources"] = [
                {"table_ordinal": c.source_table_ordinal, "cell": c.source_cell} for c in matched
            ]
            references.append(reference)
    if len(references) != len(spec["references"]):
        raise ValueError("unresolved_reference_table")
    receipt_bytes = archive.read(f"ingestion/{spec['document_id']}-ingest.json")
    receipt = json.loads(receipt_bytes)
    if receipt["source_sha256"] != spec["sha256"]:
        raise ValueError("historical_receipt_source_mismatch")
    return {
        "document_id": spec["document_id"],
        "source_path": spec["path"],
        "source_sha256": spec["sha256"],
        "source_bytes": len(data),
        "dataset_identity": identity,
        "snapshot_sha256": snapshot_sha,
        "warnings": parsed.warnings,
        "table_count": len(inventory),
        "statement_kinds": dict(Counter(t.statement_kind.value for t in parsed.tables)),
        "review_categories": dict(Counter(r["category"] for r in reviews.values())),
        "baseline_candidates": [candidate_data(c) for c in candidates],
        "baseline_complete_candidates": sum(c.is_complete() for c in candidates),
        "baseline_extraction_gaps": len(gaps),
        "historical_persisted_receipt": {
            "archive_sha256": spec["historical_archive_sha256"],
            "member": f"ingestion/{spec['document_id']}-ingest.json",
            "member_sha256": digest(receipt_bytes),
            "doc_id": receipt["store"]["doc_id"],
            "entity_id": receipt["entity_id"],
            "facts_commit": receipt["facts_commit"],
            "extraction_gaps_written": receipt["extraction_gaps_written"],
            "status": "historical_snapshot_not_current_database_readback",
        },
        "tables": inventory,
        "references": references,
    }


def build_inventory(plan_path: Path) -> dict[str, object]:
    plan = read_json(plan_path)
    roster_data = checked_bytes(plan["roster_path"], plan["roster_sha256"])
    roster = {row["document_id"]: row for row in json.loads(roster_data)["documents"]}
    checked_bytes(plan["historical_archive"], plan["historical_archive_sha256"])
    bindings_before = source_bindings()
    with zipfile.ZipFile(ROOT / plan["historical_archive"]) as archive:
        documents = [
            inventory_document(
                {**spec, "historical_archive_sha256": plan["historical_archive_sha256"]},
                roster,
                archive,
            )
            for spec in plan["documents"]
        ]
    if source_bindings() != bindings_before:
        raise ValueError("source_changed_during_inventory")
    return {
        "schema_version": "other-table-inventory-v1",
        "baseline_commit": plan["baseline_commit"],
        "plan_sha256": digest(plan_path.read_bytes()),
        "source_bindings": bindings_before,
        "documents": documents,
        "summary": {
            "documents": len(documents),
            "tables": sum(doc["table_count"] for doc in documents),
            "other_tables": sum(doc["statement_kinds"].get("other", 0) for doc in documents),
            "reviewed_tables": sum(len(doc["tables"]) for doc in documents),
            "reference_cells": sum(len(doc["references"]) for doc in documents),
            "references_with_existing_same_value_candidate": sum(
                bool(ref["existing_same_value_candidate_sources"])
                for doc in documents
                for ref in doc["references"]
            ),
            "baseline_candidates": sum(len(doc["baseline_candidates"]) for doc in documents),
            "baseline_complete_candidates": sum(
                doc["baseline_complete_candidates"] for doc in documents
            ),
            "baseline_extraction_gaps": sum(doc["baseline_extraction_gaps"] for doc in documents),
            "database_calls": 0,
            "model_calls": 0,
            "persisted_repair_facts": 0,
            "status": "offline_baseline_and_first_batch_scope_frozen",
            "freeze_release": plan["freeze_release"],
            "product_implementation_started": False,
            "live_database_baseline_read": False,
            "generalization_executed": False,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true", help="只读对照已归档结果，不覆盖")
    args = parser.parse_args()
    result = build_inventory(args.plan)
    data = canonical(result) + b"\n"
    if args.verify:
        if args.output.read_bytes() != data:
            raise ValueError("frozen_inventory_mismatch")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as stream:
            stream.write(data)
    print(json.dumps(result["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
