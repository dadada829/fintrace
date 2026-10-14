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
from scripts.p3_public_negative_reviews import (
    combine_reviews,
    load_remaining_review,
    verify_current_review,
)
from scripts.p3_split_gold import write_new

PROPOSALS = ROOT / "docs/evaluation/p3/remaining-annotation-plan-v1/public-negative-proposals.json"


def load_semantic_review(directory: Path | None, proposals: list[dict[str, Any]]) -> dict[str, Any]:
    """负责人结论绑定原问句、冻结原件与完整复核包，不从工程扫描自签。"""
    if directory is None:
        return {}
    request = json.loads((directory / "review-request.json").read_bytes())
    receipt = json.loads((directory / "review-receipt.json").read_bytes())
    for name, digest in request["files"].items():
        if Path(name).name != name or content_sha256((directory / name).read_bytes()) != digest:
            raise ValueError("negative_semantic_review_file_drift")
    if (
        canonical_sha256(request["files"]) != request["package_sha256"]
        or receipt.get("status") != "reviewed"
        or receipt.get("reviewer_role") != "owner"
        or receipt.get("package_sha256") != request["package_sha256"]
        or receipt.get("proposals_sha256") != content_sha256(PROPOSALS.read_bytes())
        or request["proposals_sha256"] != receipt["proposals_sha256"]
        or not receipt.get("actual_user_response")
    ):
        raise ValueError("negative_semantic_review_receipt_not_authorized_or_bound")
    evidence = json.loads((directory / "evidence.json").read_bytes())
    required = set(request["control_ids"])
    if (
        len(evidence) != 5
        or len(required) != 5
        or {r["control_id"] for r in evidence} != required
        or set(receipt.get("conclusions", {})) != required
    ):
        raise ValueError("negative_semantic_review_five_controls_incomplete")
    index = {p["control"]["control_id"]: p for p in proposals}
    reviewed = {}
    for record in evidence:
        key = record["control_id"]
        proposal = index[key]
        if (
            receipt["conclusions"][key] != "FY2028_approved_market_risk_disclosure_absent"
            or proposal["control"]["category"] != "no_evidence"
            or canonical_sha256(proposal["control"]) != record["control_sha256"]
            or proposal["precondition"]["source_sha256"] != record["source_sha256"]
            or record["year_mention_records"] != len(record["mentions"])
            or not all(m["original_replay_verified"] for m in record["mentions"])
        ):
            raise ValueError("negative_semantic_review_control_or_original_source_drift")
        reviewed[key] = {
            "source_sha256": record["source_sha256"],
            "year_mention_records": record["year_mention_records"],
            "review_package_sha256": request["package_sha256"],
            "review_receipt_sha256": content_sha256(
                (directory / "review-receipt.json").read_bytes()
            ),
        }
    return reviewed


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


def validate(
    output: Path,
    semantic_review: Path | None = None,
    remaining_semantic_review: Path | None = None,
) -> dict[str, Any]:
    sources, plan = inventory()
    raw = PROPOSALS.read_bytes()
    proposals = json.loads(raw)["proposals"]
    if len(proposals) != 42:
        raise ValueError("public_negative_fixed_denominator_changed")
    reviewed = combine_reviews(
        load_semantic_review(semantic_review, proposals),
        load_remaining_review(remaining_semantic_review, proposals),
        proposals,
    )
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
            semantic = reviewed.get(control.control_id)
            if semantic:
                if "approved_predicate" in semantic:
                    verify_current_review(
                        semantic,
                        source_sha=doc["file_hash"],
                        corpus_sha=before["corpus_sha256"],
                        passed=good and passed,
                        details=details,
                    )
                else:
                    if (
                        semantic["source_sha256"] != doc["file_hash"]
                        or details["all_source_year_mentions"] != semantic["year_mention_records"]
                    ):
                        raise ValueError("reviewed_negative_current_corpus_year_context_drift")
                    passed = True
                    details["semantic_absence_basis"] = "owner_review_of_all_original_year_contexts"
                details.update(semantic)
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
                "independent_review_complete": bool(semantic),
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
        "independent_review_complete": sum(r["independent_review_complete"] for r in records),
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
    parser.add_argument("--semantic-review", type=Path)
    parser.add_argument("--remaining-semantic-review", type=Path)
    args = parser.parse_args()
    try:
        args.output.mkdir(parents=True, exist_ok=False)
        result = validate(args.output, args.semantic_review, args.remaining_semantic_review)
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
