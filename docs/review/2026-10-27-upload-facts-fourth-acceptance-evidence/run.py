"""第四轮只读财务语义与缺口审查；仅访问已登记候选和既有开发原件。"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/upload-facts-fourth-acceptance-20261027"
FIXED = ROOT / "docs/review/2026-10-27-upload-facts-scope-date-fix-evidence"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

import psycopg
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from app.facts.production import producer_digest
from app.facts.source_snapshot import restore_source


def load(path):
    return json.loads(path.read_bytes())


def save(path, value):
    encoded = json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") != encoded:
        raise ValueError("冻结证据不同，禁止覆盖: " + path.name)
    path.write_text(encoded, encoding="utf-8", newline="\n")


def main():
    PRIVATE.mkdir(parents=True, exist_ok=True)
    manifest = load(FIXED / "evidence-manifest.json")
    assert all(
        hashlib.sha256((FIXED / f).read_bytes()).hexdigest() == h
        for f, h in manifest["files"].items()
    )
    summary = load(FIXED / "summary.json")
    assert producer_digest() == summary["producer_app_sha256"]
    spec = importlib.util.spec_from_file_location(
        "original_guards", ROOT / "docs/review/2026-10-26-upload-facts-app-evidence/run.py"
    )
    initial = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(initial)
    cases = initial.sources()
    resources = load(ROOT / "backend/var/upload-facts-scope-date-fix-20261027/resources.json")
    assert resources["database"] == summary["database"]
    url = make_url(resources["reader_url"])
    assert url.database == resources["database"] and url.username == resources["reader_role"]
    receipts = load(FIXED / "application-results.json")
    readback = initial.reader(resources, receipts)
    assert json.loads(json.dumps(readback, default=str)) == load(FIXED / "reader-results.json")
    fixed_spec = importlib.util.spec_from_file_location("prior_fixed_checks", FIXED / "run.py")
    fixed_checks = importlib.util.module_from_spec(fixed_spec)
    fixed_spec.loader.exec_module(fixed_checks)
    retained = fixed_checks.financial_checks(resources, receipts)
    assert json.loads(json.dumps(retained, default=str)) == load(FIXED / "financial-checks.json")
    result = {"producer_app_sha256": producer_digest(), "documents": [], "original_sources": cases}
    readable = []
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
    ) as connection:
        connection.execute("SET TRANSACTION READ ONLY")
        identity = connection.execute(
            "SELECT current_user,current_database(),"
            "has_table_privilege(current_user,'facts','INSERT') AS can_insert,"
            "current_setting('transaction_read_only') AS transaction_read_only"
        ).fetchone()
        assert not identity["can_insert"] and identity["transaction_read_only"] == "on"
        result["reader_identity"] = identity
        for receipt in receipts:
            doc_id = receipt["ingestion"]["doc_id"]
            job = connection.execute(
                "SELECT source_snapshot,source_snapshot_sha256,producer_sha256 "
                "FROM fact_production_jobs WHERE job_id=%s",
                (receipt["facts"]["job_id"],),
            ).fetchone()
            assert job["producer_sha256"] == summary["producer_app_sha256"]
            parsed = restore_source(job["source_snapshot"], job["source_snapshot_sha256"])
            tables = {t.ordinal: t for t in parsed.tables}
            facts = connection.execute(
                "SELECT f.* FROM facts f JOIN table_cells tc ON tc.cell_id=f.source_cell_id "
                "JOIN tables t ON t.table_id=tc.table_id "
                "WHERE t.doc_id=%s AND f.superseded_by IS NULL "
                "ORDER BY f.source_table_ordinal,f.source_row,f.period_end,f.period_start",
                (doc_id,),
            ).fetchall()
            gaps = connection.execute(
                "SELECT metric_code,label,reason,missing_fields,source_table_ordinal,source_row "
                "FROM fact_gaps WHERE document_id=%s "
                "ORDER BY source_table_ordinal,source_row,reason",
                (doc_id,),
            ).fetchall()
            records = []
            readable.append("\n## " + receipt["ticker"])
            for fact in facts:
                t = tables[fact["source_table_ordinal"]]
                at = (fact["source_row"], fact["source_col"])
                record = {
                    "fact": fact,
                    "source": {
                        "ordinal": t.ordinal,
                        "title": t.title,
                        "kind": t.statement_kind,
                        "page_no": t.page_no,
                        "context_error": t.context_error,
                        "concept": t.cell_concepts.get(at),
                        "dimensions": t.cell_dimensions.get(at),
                        "context_ref": t.cell_context_refs.get(at),
                        "cell_period": t.cell_periods.get(at),
                        "headers": t.grid[: t.header_rows],
                        "near_rows": {
                            str(i): t.grid[i]
                            for i in range(max(0, at[0] - 2), min(len(t.grid), at[0] + 2))
                        },
                    },
                }
                records.append(record)
                readable.append(
                    f"t{t.ordinal} r{at[0]} c{at[1]} | {fact['metric_code']} | {fact['label']} | "
                    f"{fact['value_num']} | {fact['period_start']} -> {fact['period_end']} | "
                    f"{fact['scope']} {fact['currency']}*{fact['scale']} | "
                    f"{t.cell_concepts.get(at)} | {t.cell_dimensions.get(at)}"
                )
            for gap in gaps:
                t = tables.get(gap["source_table_ordinal"])
                row = gap["source_row"]
                gap["source_row_values"] = (
                    t.grid[row]
                    if t is not None and row is not None and 0 <= row < len(t.grid)
                    else None
                )
                gap["source_title"] = t.title if t is not None else None
            doc = {
                "ticker": receipt["ticker"],
                "doc_id": doc_id,
                "facts": records,
                "gaps": gaps,
                "gap_reasons": dict(Counter(g["reason"] for g in gaps)),
                "commit_report": receipt["facts"]["result"]["commit"],
            }
            result["documents"].append(doc)
            readable.append("\nGAP REASONS " + json.dumps(doc["gap_reasons"], ensure_ascii=False))
            readable.append("\nCOMMIT " + json.dumps(doc["commit_report"], ensure_ascii=False))
    assert sum(len(x["facts"]) for x in result["documents"]) == summary["facts_read_back"]
    save(BASE / "source-audit.json", result)
    (PRIVATE / "facts-readable.txt").write_text("\n".join(readable) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "fact_counts": {x["ticker"]: len(x["facts"]) for x in result["documents"]},
                "gap_counts": {x["ticker"]: len(x["gaps"]) for x in result["documents"]},
                "transaction_read_only": True,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
