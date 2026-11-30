"""Bind M3a original-file anchors to independently materialized PostgreSQL Facts."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app import __version__
from app.rag.calibration import corpus_digest
from app.rag.hydration import LOCATOR_VERSION
from scripts.answer_m3_calibration import isolated_engine

FACTS_FOR_DOCUMENT = text("""
    SELECT f.fact_id, f.entity_id, f.metric_code, f.scope, f.period_type,
           f.period_start, f.period_end, f.currency, f.value_num, f.scale,
           f.xbrl_agreement, f.period_precision, f.superseded_by, t.ordinal AS table_ordinal,
           t.statement_kind, c.row_idx, c.col_idx, c.cell_id,
           jsonb_extract_path(t.extract_quality, 'inline_source_evidence', 'cells',
                              concat(c.row_idx, ',', c.col_idx)) AS inline_bindings
      FROM facts f
      JOIN table_cells c ON c.cell_id = f.source_cell_id
      JOIN tables t ON t.table_id = c.table_id
     WHERE t.doc_id = CAST(:doc_id AS uuid)
""")


def sha(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def read(path: Path) -> dict:
    return json.loads(path.read_bytes())


def matches_dimensions(row: dict, reference: dict) -> bool:
    if row["period_start"] is None or row["xbrl_agreement"] == "mismatch":
        return False
    return (
        row["period_type"] == "duration"
        and row["period_precision"] == "exact"
        and row["period_start"].isoformat() == reference["period_start"]
        and row["period_end"].isoformat() == reference["period_end"]
        and row["value_num"] * row["scale"] == Decimal(reference["exact_value"])
        and all(row[k] == reference[k] for k in ("metric_code", "scope", "currency", "scale"))
    )


def matches_anchor(row: dict, reference: dict) -> bool:
    return any(
        attrs.get("id") == reference["ix_fact_id"]
        and attrs.get("contextref") == reference["context_ref"]
        and attrs.get("name", "").casefold() == reference["ix_concept"].casefold()
        for attrs in (dict(binding["attributes"]) for binding in row["inline_bindings"] or [])
    )


def bind_case(case: dict, documents: dict, facts: dict, rules: dict) -> dict:
    ids = {key: documents[key] for key in case["source_keys"]}
    inputs = case.get("numeric", {}).get("inputs", {})
    if case["template"] == "r06":
        rule = rules[case["id"]]
        inputs = rule.get("input_references") or {
            role: rule[role] for role in ("quarterly_sales", "published_cash_flow_rows")
        }
        if "period_review" in case:
            inputs = {
                **inputs,
                "yoy_prior_sales": [case["period_review"]["prior_sales"]],
            }
    matches = {}
    excluded = {}
    for role, references in inputs.items():
        matches[role] = []
        excluded[role] = []
        for reference in references:
            key = reference["source_key"]
            if ids[key]["document_hash"] != reference["source_sha256"]:
                raise ValueError(f"reference does not match its admitted document: {key}")
            for row in facts[key]:
                if not matches_anchor(row, reference):
                    continue
                binding = {
                    **{k: v for k, v in row.items() if k != "inline_bindings"},
                    "doc_id": ids[key]["doc_id"],
                    "ix_fact_id": reference["ix_fact_id"],
                    "exact_value": reference["exact_value"],
                }
                if matches_dimensions(row, reference):
                    matches[role].append(binding)
                else:
                    excluded[role].append(binding)
    return {
        "documents": {d["doc_id"]: d for d in ids.values()},
        "current_doc_id": ids[case["source_keys"][0]]["doc_id"],
        "inputs": matches,
        "anchor_matches_with_wrong_identity": {k: v for k, v in excluded.items() if v},
        "unbound_roles": [
            role for role, references in inputs.items() if references and not matches[role]
        ],
    }


async def bind(args: argparse.Namespace) -> dict:
    gold = read(args.gold)
    if gold["r06_references_sha256"] != sha(args.r06_reference):
        raise ValueError("R06 reference does not match the Gold")
    admission = read(args.admission)
    rules = {row["id"]: row for row in read(args.r06_reference)["cases"]}
    async with (
        isolated_engine(args.resources, read_only=True) as engine,
        async_sessionmaker(engine)() as session,
    ):
        if await session.scalar(text("SELECT current_database()")) != admission["database"]:
            raise ValueError("resources do not point to the registered expanded database")
        corpus = await corpus_digest(session)
        docs = {}
        facts = {}
        for row in admission["documents"]:
            key, doc_id = row["source_key"], row["doc_id"]
            actual = (
                await session.execute(
                    text(
                        "SELECT file_hash, version FROM documents WHERE doc_id = CAST(:id AS uuid)"
                    ),
                    {"id": doc_id},
                )
            ).one()
            if (actual.file_hash, actual.version) != (
                row["sha256"],
                row["document_version"],
            ):
                raise ValueError(f"database document diverges from admission: {key}")
            docs[key] = {
                "doc_id": doc_id,
                "document_hash": actual.file_hash,
                "source_version": actual.version,
                "parser_version": __version__,
                "locator_version": LOCATOR_VERSION,
            }
            facts[key] = (
                (await session.execute(FACTS_FOR_DOCUMENT, {"doc_id": doc_id})).mappings().all()
            )
    cases = {case["id"]: bind_case(case, docs, facts, rules) for case in gold["cases"]}
    return {
        "gold_sha256": sha(args.gold),
        "admission_sha256": sha(args.admission),
        "database": admission["database"],
        "corpus_sha256": corpus,
        "cases": cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("resources", "admission", "gold", "r06-reference", "output"):
        parser.add_argument(f"--{option}", type=Path, required=True)
    args = parser.parse_args()
    result = asyncio.run(bind(args))
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, default=str)
        output.write("\n")
    for case_id, binding in result["cases"].items():
        print(case_id, {role: len(rows) for role, rows in binding["inputs"].items()})


if __name__ == "__main__":
    main()
