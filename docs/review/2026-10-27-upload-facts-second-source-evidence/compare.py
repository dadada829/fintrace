"""对已封存191条事实作只读SEC第二来源比较，不更新旧agreement或挑值。"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from collections import Counter
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/upload-facts-second-source-20261027"
FIXED = ROOT / "docs/review/2026-10-27-upload-facts-boundary-fix-evidence"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
import psycopg
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from app.facts.models import FactCandidate, PeriodPrecision, PeriodType, Scope, UnitSource
from app.facts.production import producer_digest
from app.facts.source_snapshot import restore_source
from app.facts.validation import validate_candidate
from app.facts.xbrl import CONCEPT_MAP, parse_companyfacts


def load(path):
    return json.loads(path.read_bytes(), parse_float=Decimal)


def save(name, value):
    text = json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n"
    p = BASE / name
    if p.exists() and p.read_text(encoding="utf-8") != text:
        raise ValueError("frozen comparison differs: " + name)
    p.write_text(text, encoding="utf-8", newline="\n")


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def bind_versions(receipts):
    result = {}
    for ticker, cik, path, end in [
        ("CVX", "93410", "backend/var/p5-r12-cvx-timing-20261026/submissions.json", "2025-12-31"),
        (
            "RBRK",
            "1943896",
            "backend/var/p5-r10-profile-preparation-20261026/submissions-1943896.json",
            "2026-01-31",
        ),
    ]:
        raw = (ROOT / path).read_bytes()
        payload = json.loads(raw)
        assert str(int(payload["cik"])) == cik
        recent = payload["filings"]["recent"]
        chosen = [
            i
            for i, form in enumerate(recent["form"])
            if form == "10-K" and recent["reportDate"][i] == end
        ]
        assert len(chosen) == 1
        i = chosen[0]
        case = next(x for x in receipts if x["ticker"] == ticker)
        assert hashlib.sha256((ROOT / case["path"]).read_bytes()).hexdigest() == case["sha256"]
        binding = {
            key: recent[key][i]
            for key in ("accessionNumber", "filingDate", "reportDate", "form", "primaryDocument")
        }
        binding.update(
            cik=cik,
            original_sha256=case["sha256"],
            metadata_path=path,
            metadata_sha256=hashlib.sha256(raw).hexdigest(),
        )
        if ticker == "CVX":
            metadata = load(
                ROOT / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/filing-metadata.json"
            )
            assert metadata["accession"] == binding["accessionNumber"]
            binding.update(
                binding_basis="prior_SEC_filing_index_and_original_variant_proof",
                filing_url=metadata["source_url"],
            )
        else:
            import pymupdf

            with pymupdf.open(ROOT / case["path"]) as doc:
                cover = doc[0].get_text()
                signed = doc[120].get_text()
                assert (
                    "FORM 10-K" in cover
                    and "RUBRIK, INC." in cover
                    and re.search(r"January\s+31,\s*2026", cover)
                )
                assert (
                    re.search(r"March\s+19,\s*2026", signed)
                    and binding["filingDate"] == "2026-03-19"
                )
            index_bytes = (
                ROOT / "backend/var/p5-r10-source-completion-20261024/rbrk-index.htm"
            ).read_bytes()
            prior_downloads = load(
                ROOT / "backend/var/p5-r10-source-completion-20261024/downloads.json"
            )
            index_receipt = next(x for x in prior_downloads if x["source_id"] == "rbrk-index")
            pdf_receipt = next(x for x in prior_downloads if x["source_id"] == "rbrk-annual")
            assert hashlib.sha256(index_bytes).hexdigest() == index_receipt["sha256"]
            assert pdf_receipt["sha256"] == case["sha256"]
            assert pdf_receipt["url"] in index_bytes.decode("utf-8")
            binding.update(
                binding_basis="registered_issuer_CIK_and_PDF_form_period_signature_date_unique_submissions_row",
                pdf_cover_page=1,
                pdf_signature_page=121,
                ir_index_sha256=hashlib.sha256(index_bytes).hexdigest(),
                pdf_link_found_on_registered_issuer_index=True,
                pdf_and_SEC_HTML_byte_identity_claimed=False,
            )
        result[ticker] = binding
    return result


def main():
    manifest = load(FIXED / "evidence-manifest.json")
    assert all(
        hashlib.sha256((FIXED / name).read_bytes()).hexdigest() == sha
        for name, sha in manifest["files"].items()
    )
    assert producer_digest() == manifest["producer_app_sha256"]
    original = module(
        "source_guards", ROOT / "docs/review/2026-10-26-upload-facts-app-evidence/run.py"
    )
    original.sources()
    receipts = load(FIXED / "application-results.json")
    resources = load(ROOT / "backend/var/upload-facts-boundary-fix-20261027/resources.json")
    frozen = load(FIXED / "reader-results.json")
    fresh = original.reader(resources, receipts)
    assert json.loads(json.dumps(fresh, default=str)) == frozen
    prior = module("eleven_checks", FIXED / "run.py").financial_checks(resources, receipts)
    assert json.loads(json.dumps(prior, default=str)) == load(FIXED / "financial-checks.json")
    bindings = bind_versions(receipts)
    download = load(BASE / "download-receipts.json")
    url = make_url(resources["reader_url"])
    assert url.username == resources["reader_role"] and url.database == resources["database"]
    comparisons = []
    official = []
    stats = {}
    saved_facts = []
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
    ) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        identity = conn.execute(
            "SELECT current_user,current_database(),has_table_privilege(current_user,'facts','UPDATE') AS can_update,current_setting('transaction_read_only') AS transaction_read_only"
        ).fetchone()
        assert not identity["can_update"] and identity["transaction_read_only"] == "on"
        for receipt in receipts:
            ticker = receipt["ticker"]
            binding = bindings[ticker]
            accession = binding["accessionNumber"]
            source = next(x for x in download["sources"] if x["ticker"] == ticker)
            observations = []
            all_observations = []
            if source["status"] == "downloaded":
                body = (ROOT / source["private_path"]).read_bytes()
                assert hashlib.sha256(body).hexdigest() == source["sha256"]
                payload = json.loads(body, parse_float=Decimal)
                observations = parse_companyfacts(payload, accession=accession)
                all_observations = parse_companyfacts(payload)
                official.extend({"ticker": ticker, **asdict(x)} for x in observations)
            job = conn.execute(
                "SELECT source_snapshot,source_snapshot_sha256 FROM fact_production_jobs WHERE job_id=%s",
                (receipt["facts"]["job_id"],),
            ).fetchone()
            parsed = restore_source(job["source_snapshot"], job["source_snapshot_sha256"])
            tables = {t.ordinal: t for t in parsed.tables}
            rows = conn.execute(
                "SELECT f.* FROM facts f JOIN table_cells tc ON tc.cell_id=f.source_cell_id JOIN tables t ON t.table_id=tc.table_id WHERE t.doc_id=%s AND f.superseded_by IS NULL ORDER BY f.metric_code,f.period_end,f.period_start",
                (receipt["ingestion"]["doc_id"],),
            ).fetchall()
            document_results = []
            for f in rows:
                concept = tables[f["source_table_ordinal"]].cell_concepts.get(
                    (f["source_row"], f["source_col"])
                )
                candidate = FactCandidate(
                    metric_code=f["metric_code"],
                    value=f["value_num"],
                    source_table_ordinal=f["source_table_ordinal"],
                    source_cell=(f["source_row"], f["source_col"]),
                    label=f["label"],
                    period_end=f["period_end"],
                    period_start=f["period_start"],
                    period_type=PeriodType(f["period_type"]),
                    scope=Scope(f["scope"]),
                    unit=f["unit"],
                    scale=f["scale"],
                    currency=f["currency"],
                    period_precision=PeriodPrecision(f["period_precision"]),
                    unit_source=UnitSource(f["unit_source"]),
                    source_concept=concept,
                )
                comparison = validate_candidate(
                    candidate, observations, entity_key=receipt["cik"], accession=accession
                )
                details = {
                    "ticker": ticker,
                    "fact_id": f["fact_id"],
                    "candidate": asdict(candidate),
                    "accession": accession,
                    "official_response_sha256": source.get("sha256"),
                    "validation": asdict(comparison),
                    "stored_agreement_unchanged": f["xbrl_agreement"],
                }
                if comparison.agreement.value == "no_data":
                    if source["status"] != "downloaded":
                        reason = "official_source_unavailable"
                    elif f["metric_code"] not in CONCEPT_MAP:
                        reason = "metric_has_no_registered_SEC_concept_map"
                    elif concept and concept not in CONCEPT_MAP[f["metric_code"]]:
                        reason = "original_cell_concept_not_in_registered_metric_map"
                    elif comparison.reason and "异值" in comparison.reason:
                        reason = "multiple_values_same_key_not_arbitrarily_selected"
                    else:
                        cross = validate_candidate(
                            candidate, all_observations, entity_key=receipt["cik"]
                        )
                        reason = (
                            "only_other_accessions_or_restated_records_available"
                            if cross.agreement.value != "no_data"
                            else "no_exact_concept_currency_period_scope_in_bound_accession"
                        )
                    details["no_data_category"] = reason
                comparisons.append(details)
                document_results.append(details)
                saved_facts.append({"ticker": ticker, **f, "source_concept": concept})
            stats[ticker] = {
                "facts": len(rows),
                "bound_observations": len(observations),
                "agreement_counts": dict(
                    Counter(x["validation"]["agreement"].value for x in document_results)
                ),
                "no_data_reasons": dict(
                    Counter(
                        x.get("no_data_category")
                        for x in document_results
                        if x["validation"]["agreement"].value == "no_data"
                    )
                ),
            }
    assert len(comparisons) == 191 and all(
        x["stored_agreement_unchanged"] == "no_data" for x in comparisons
    )
    summary = {
        "status": "independent_SEC_comparison_completed_not_automatically_written_to_fact_jobs",
        "producer_app_sha256": producer_digest(),
        "database": resources["database"],
        "reader_identity": identity,
        "facts_total": len(comparisons),
        "agreement_counts": dict(Counter(x["validation"]["agreement"].value for x in comparisons)),
        "documents": stats,
        "network_requests": download["requests_this_registered_batch"],
        "fact_writes": 0,
        "model_calls": 0,
        "gold_delta": 0,
        "production_enabled": False,
        "old_eleven_checks_retained": True,
        "same_issuer_filing_independent_representation_not_independent_audit": True,
    }
    for name, value in [
        ("version-bindings.json", bindings),
        ("official-observations.json", official),
        ("comparisons.json", comparisons),
        ("facts-before-validation.json", saved_facts),
        ("summary.json", summary),
    ]:
        save(name, value)
    print(json.dumps(summary, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
