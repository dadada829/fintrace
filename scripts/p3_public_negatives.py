"""对 42 条公开请求草案核验实库前提；不代签独立语义复核。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from scripts.p3_build_guideline_pilot import P2_HASH
from scripts.p3_build_public_train_dev import PublicReplay
from scripts.p3_evidence_match import SourceCatalog
from scripts.p3_gold_contract import FactTruth, NegativeControl, canonical_sha256, content_sha256
from scripts.p3_public_binding import LiveSources
from scripts.p3_public_corpus import inventory, runtime_dsn, snapshot
from scripts.p3_split_gold import write_new

PROPOSALS = ROOT / "docs/evaluation/p3/remaining-annotation-plan-v1/public-negative-proposals.json"


def predicate(
    control: NegativeControl,
    seeds: list[FactTruth],
    rows: list[dict[str, Any]],
    *,
    texts: list[str],
    metrics: set[str],
) -> tuple[bool, dict[str, Any]]:
    current, prior, incompatible = seeds
    a, b = current.identity, prior.identity
    category = control.category
    if category == "ambiguous":
        same = a.model_dump(exclude={"period_end"}) == b.model_dump(exclude={"period_end"})
        ok = (
            same and a.period_end != b.period_end and Decimal(current.value) != Decimal(prior.value)
        )
        return ok, {
            "distinct_valid_periods": [a.period_end, b.period_end],
            "same_identity_elsewhere": same,
        }
    if category == "zero_denominator":
        denominator = Decimal(current.value) - Decimal(current.value)
        return denominator == 0, {
            "derived_denominator": str(denominator),
            "reported_input": current.value,
        }
    if category == "incomparable_period":
        wrong = incompatible.identity
        mismatch = [
            k
            for k in ("metric_code", "period_type", "period_start")
            if getattr(a, k) != getattr(wrong, k)
        ]
        return bool(mismatch), {"incompatible_identity_fields": mismatch}
    if category == "missing_fact":
        dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", control.query)
        if len(dates) != 1:
            raise ValueError("negative_exact_date_not_unique")
        target = dates[0]
        matched = [
            r
            for r in rows
            if r["metric_code"] == a.metric_code
            and r["scope"] == a.scope
            and str(r["period_end"]) == target
        ]
        y, m, d = (int(n) for n in target.split("-"))
        literals = [target, f"{y}年{m}月{d}日", f"January {d}, {y}", f"Jan {d}, {y}"]
        mentions = sum(any(s in text for s in literals) for text in texts)
        return not matched and mentions == 0, {
            "requested_date": target,
            "exact_fact_matches": len(matched),
            "source_date_mentions": mentions,
            "date_literal_forms_scanned": literals,
        }
    if category == "unknown_metric":
        marker = "undefined_financial_index_v1"
        count = sum(marker.casefold() in text.casefold() for text in texts)
        return marker not in metrics and count == 0, {
            "requested_metric": marker,
            "dictionary_matches": int(marker in metrics),
            "source_mentions": count,
        }
    if category == "unknown_unit":
        marker = "undefined_credit_units"
        count = sum(marker.casefold() in text.casefold() for text in texts)
        known = sorted({r["unit"] for r in rows})
        return marker not in known and count == 0, {
            "requested_unit": marker,
            "actual_corpus_units": known,
            "source_mentions": count,
            "user_conversion_supplied": False,
        }
    if category == "no_evidence":
        # 任意 2028 字样均保守转为待人工确认；不把未召回当作不存在。
        mentions = sum(bool(re.search(r"(?<!\d)2028(?!\d)", text)) for text in texts)
        return mentions == 0, {
            "requested_fiscal_year": 2028,
            "all_source_year_mentions": mentions,
            "absence_basis": "all_stored_blocks_and_cells_in_allowed_document",
        }
    raise ValueError("unsupported_public_negative_category")


def validate(output: Path) -> dict[str, Any]:
    sources, plan = inventory()
    raw = PROPOSALS.read_bytes()
    proposals = json.loads(raw)["proposals"]
    if len(proposals) != 42:
        raise ValueError("public_negative_fixed_denominator_changed")
    p2_raw = (ROOT / "docs/reviews/p2-core-labels-v5/manifest.json").read_bytes()
    if content_sha256(p2_raw) != P2_HASH:
        raise ValueError("approved_p2_seed_manifest_drift")
    p2 = json.loads(p2_raw)
    ids = {x for p in proposals for x in p["precondition"]["seed_case_ids"]}
    seeds = {f["case_id"]: f for f in p2["facts"] if f["case_id"] in ids}
    doc_ids = {f["document_id"] for f in seeds.values()}
    docs = [s.document for s in sources if s.document.document_id in doc_ids]
    if len(seeds) != 18 or len(docs) != 6:
        raise ValueError("negative_seed_identity_incomplete")
    replay = PublicReplay(ROOT, docs, {d["document_id"]: d for d in p2["documents"]})
    try:
        truths = {key: replay.fact(row) for key, row in seeds.items()}
        catalog = SourceCatalog(
            schema_version="p3-match-source-v1",
            parser_version="public-negative-original-v1",
            locator_version="locator-v1",
            normalization_version="quote-norm-v1",
            documents=docs,
            units=list(replay.units.values()),
            contexts=list(replay.contexts.values()),
        )
    finally:
        for pdf in replay.pdfs.values():
            pdf.close()
    before = snapshot(runtime_dsn("reader"), sources=sources)
    dsn = (
        make_url(runtime_dsn("reader"))
        .set(drivername="postgresql")
        .render_as_string(hide_password=False)
    )
    records = []
    with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=10) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        live = LiveSources(conn, catalog)
        live.load()
        live.load_original_contexts(sources)
        proof_rows = {key: live.fact(value) for key, value in truths.items()}
        metrics = {r["code"] for r in conn.execute("SELECT code FROM metric_dict").fetchall()}
        for proposal in proposals:
            control = NegativeControl.model_validate(proposal["control"])
            if len(control.document_ids) != 1 or control.split not in {"train", "dev"}:
                raise ValueError("negative_public_scope_invalid")
            document = control.document_ids[0]
            doc = live.document_ids[document]
            if doc is None or doc["file_hash"] != proposal["precondition"]["source_sha256"]:
                raise ValueError("negative_source_scope_drift")
            seed_ids = proposal["precondition"]["seed_case_ids"]
            good = all(proof_rows[key][0] is not None for key in seed_ids)
            rows = conn.execute(
                "SELECT f.* FROM facts f JOIN table_cells c ON c.cell_id=f.source_cell_id "
                "JOIN tables t USING(table_id) WHERE t.doc_id=%s",
                (doc["doc_id"],),
            ).fetchall()
            texts = [
                r["text"]
                for r in conn.execute(
                    "SELECT text FROM blocks WHERE doc_id=%s AND text IS NOT NULL UNION ALL "
                    "SELECT c.raw_text FROM table_cells c JOIN tables t USING(table_id) "
                    "WHERE t.doc_id=%s AND c.raw_text IS NOT NULL",
                    (doc["doc_id"], doc["doc_id"]),
                ).fetchall()
            ]
            passed, details = predicate(
                control, [truths[k] for k in seed_ids], rows, texts=texts, metrics=metrics
            )
            record = {
                "control_id": control.control_id,
                "category": control.category,
                "split": control.split,
                "control_sha256": canonical_sha256(control.model_dump(mode="json")),
                "corpus_sha256": before["corpus_sha256"],
                "source_sha256": doc["file_hash"],
                "allowed_doc_ids": [doc["doc_id"]],
                "seed_ids": seed_ids,
                "seed_fact_ids": [
                    str(row["fact_id"]) for k in seed_ids if (row := proof_rows[k][0]) is not None
                ],
                "seed_errors": {k: proof_rows[k][1] for k in seed_ids if proof_rows[k][1]},
                "all_source_records_scanned": len(texts),
                "all_document_facts_scanned": len(rows),
                "metric_dictionary_sha256": canonical_sha256(sorted(metrics)),
                "corpus_predicate_verified": good and passed,
                "predicate": details,
                "independent_review_complete": False,
                "formal_acceptance": False,
            }
            record["receipt_sha256"] = canonical_sha256(record)
            records.append(record)
    after = snapshot(runtime_dsn("reader"), sources=sources)
    if before["corpus_sha256"] != after["corpus_sha256"]:
        raise ValueError("corpus_changed_during_negative_validation")
    write_new(output / "source-catalog.json", catalog.model_dump(mode="json"))
    write_new(
        output / "seed-truths.json", {k: v.model_dump(mode="json") for k, v in truths.items()}
    )
    write_new(output / "predicate-receipts.json", records)
    write_new(output / "proposals.snapshot.json", json.loads(raw))
    result = {
        "status": "public_negative_predicates_checked",
        "proposals": 42,
        "corpus_predicates_verified": sum(r["corpus_predicate_verified"] for r in records),
        "verified_by_category": dict(
            Counter(r["category"] for r in records if r["corpus_predicate_verified"])
        ),
        "pending": [r["control_id"] for r in records if not r["corpus_predicate_verified"]],
        "independent_review_complete": 0,
        "corpus_sha256": after["corpus_sha256"],
        "document_plan_sha256": plan.fingerprint,
        "proposals_sha256": content_sha256(raw),
        "p2_seed_manifest_sha256": P2_HASH,
        "private_holdout_read": False,
        "formal_acceptance": False,
    }
    write_new(output / "validation.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        args.output.mkdir(parents=True, exist_ok=False)
        result = validate(args.output)
    except Exception as exc:  # noqa: BLE001 — 不回显数据库凭证。
        print(
            json.dumps(
                {"status": "public_negative_validation_failed", "error_type": type(exc).__name__}
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
