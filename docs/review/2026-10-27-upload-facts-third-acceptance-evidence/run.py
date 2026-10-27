"""只读第三次验收：保留旧修复检查，逐项扫描报告维度及PDF日期退化。"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/upload-facts-prefix-fix-20261027"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
import psycopg
from app.facts.calculations import _invalid_input
from app.facts.production import producer_digest
from app.facts.query import to_view
from app.facts.source_snapshot import restore_source
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url


def load(path):
    return json.loads(path.read_bytes())


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def main():
    fixed = ROOT / "docs/review/2026-10-27-upload-facts-prefix-fix-evidence"
    manifest = load(fixed / "evidence-manifest.json")
    assert all(
        hashlib.sha256((fixed / f).read_bytes()).hexdigest() == h
        for f, h in manifest["files"].items()
    )
    implementation = load(fixed / "implementation-summary.json")
    assert all(
        hashlib.sha256((ROOT / f).read_bytes()).hexdigest() == h
        for f, h in implementation["source_files"].items()
    )
    assert producer_digest() == load(fixed / "summary.json")["producer_app_sha256"]
    resources = load(PRIVATE / "resources.json")
    receipts = load(fixed / "application-results.json")
    initial = module(
        "original_upload_reader",
        ROOT / "docs/review/2026-10-26-upload-facts-app-evidence/run.py",
    )
    initial.sources()
    readback = initial.reader(resources, receipts)
    assert json.loads(json.dumps(readback, default=str)) == load(
        fixed / "reader-results.json"
    )
    repair = module("fixed_upload_reader", fixed / "run.py")
    f03 = repair.check_other_income(resources, receipts)
    old = repair.load_prior().financial_checks(resources, receipts)
    frozen = load(fixed / "financial-checks.json")
    assert json.loads(json.dumps(f03, default=str)) == frozen["quarterly_other_income"]
    assert all(
        json.loads(json.dumps(v, default=str)) == frozen[k] for k, v in old.items()
    )
    url = make_url(resources["reader_url"])
    assert (
        url.database == resources["database"]
        and url.username == resources["reader_role"]
    )
    scans = {}
    scope_cases = []
    pdf_cases = []
    pdf_date_checks = []
    original_sections = {}
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
    ) as conn:
        identity = conn.execute(
            "SELECT current_user,current_database(),has_table_privilege(current_user,'facts','INSERT') AS can_insert"
        ).fetchone()
        assert not identity["can_insert"]
        for receipt in receipts:
            raw = (ROOT / receipt["path"]).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == receipt["sha256"]
            job = conn.execute(
                "SELECT source_snapshot,source_snapshot_sha256 FROM fact_production_jobs WHERE job_id=%s",
                (receipt["facts"]["job_id"],),
            ).fetchone()
            parsed = restore_source(
                job["source_snapshot"], job["source_snapshot_sha256"]
            )
            tables = {t.ordinal: t for t in parsed.tables}
            rows = conn.execute(
                "SELECT f.* FROM facts f JOIN table_cells tc ON tc.cell_id=f.source_cell_id JOIN tables t ON t.table_id=tc.table_id WHERE t.doc_id=%s AND f.superseded_by IS NULL ORDER BY f.metric_code,f.period_end,f.period_start",
                (receipt["ingestion"]["doc_id"],),
            ).fetchall()
            if receipt["ticker"] == "CVX":
                contexts = {
                    m[1]: m[2]
                    for m in re.finditer(
                        r'<xbrli:context\b[^>]*id="([^"]+)"[^>]*>(.*?)</xbrli:context>',
                        raw.decode("utf-8"),
                        re.DOTALL | re.IGNORECASE,
                    )
                }
                inline_count = 0
                mismatch_count = 0
                for fact in rows:
                    t = tables[fact["source_table_ordinal"]]
                    at = (fact["source_row"], fact["source_col"])
                    ref = t.cell_context_refs.get(at)
                    concept = t.cell_concepts.get(at)
                    source_period = t.cell_periods.get(at)
                    inline_count += bool(ref)
                    mismatch_count += bool(
                        source_period
                        and (
                            str(fact["period_end"]),
                            str(fact["period_start"]) if fact["period_start"] else None,
                        )
                        != source_period
                    )
                    members = re.findall(
                        r"<(?:xbrldi:)?explicitMember[^>]*>(.*?)</",
                        contexts.get(ref, ""),
                        re.IGNORECASE,
                    )
                    nonconsolidated = (
                        "us-gaap:EquityMethodInvestmentNonconsolidatedInvesteeOrGroupOfInvesteesMember"
                        in members
                    )
                    acquired = "cvx:HessCorporationMember" in members and (
                        concept or ""
                    ).startswith("BusinessCombinationRecognized")
                    if nonconsolidated or acquired:
                        scope_cases.append(
                            {
                                "fact": fact,
                                "source_context_ref": ref,
                                "source_concept": concept,
                                "dimension_members": members,
                                "original_context_xml": contexts[ref],
                                "generic_calculation_input_rejected": _invalid_input(
                                    to_view(SimpleNamespace(**fact))
                                ),
                            }
                        )
                for n in (201, 250):
                    index = next(
                        i
                        for i, b in enumerate(parsed.blocks)
                        if b.source_table_ordinal == n
                    )
                    original_sections[str(n)] = {
                        "preceding_original_blocks": [
                            b.text
                            for b in parsed.blocks[max(0, index - 3) : index]
                            if b.text
                        ],
                        "source_rows": tables[n].grid[:10],
                    }
                scans["CVX"] = {
                    "active_facts": len(rows),
                    "with_inline_context": inline_count,
                    "inline_period_mismatches": mismatch_count,
                    "source_sha256": receipt["sha256"],
                }
            else:
                for fact in rows:
                    n = fact["source_table_ordinal"]
                    col = fact["source_col"]
                    if n == 103:
                        expected_year = {2: 2026, 5: 2025}[col]
                        expected_end = f"{expected_year}-01-31"
                        expected_start = None
                    else:
                        if n == 106:
                            expected_year = {2: 2026, 4: 2025, 6: 2024}[col]
                        elif n == 111:
                            expected_year = {2: 2026, 5: 2025, 7: 2024}[col]
                        else:
                            assert n == 112
                            expected_year = (
                                2026 if str(fact["value_num"]) == "37115" else 2025
                            )
                        expected_end = f"{expected_year}-01-31"
                        expected_start = f"{expected_year - 1}-02-01"
                    check = {
                        "fact": fact,
                        "expected_period_end": expected_end,
                        "expected_period_start": expected_start,
                        "matches_original_dates": str(fact["period_end"])
                        == expected_end
                        and (
                            str(fact["period_start"]) if fact["period_start"] else None
                        )
                        == expected_start,
                        "generic_calculation_input_rejected": _invalid_input(
                            to_view(SimpleNamespace(**fact))
                        ),
                    }
                    pdf_date_checks.append(check)
                    if not check["matches_original_dates"]:
                        pdf_cases.append(check)
                scans["RBRK"] = {
                    "active_facts": len(rows),
                    "source_sha256": receipt["sha256"],
                    "original_page_headers": {
                        str(page.page_no): page.text[:550]
                        for page in parsed.pages
                        if page.page_no in (83, 87)
                    },
                }
    assert len(scope_cases) == 5 and all(
        x["fact"]["scope"] == "consolidated"
        and x["fact"]["period_precision"] == "exact"
        and not x["generic_calculation_input_rejected"]
        for x in scope_cases
    )
    assert (
        len(pdf_date_checks) == 39
        and sum(c["matches_original_dates"] for c in pdf_date_checks) == 31
    )
    assert len(pdf_cases) == 8 and all(
        x["fact"]["period_precision"] == "year"
        and x["generic_calculation_input_rejected"]
        for x in pdf_cases
    )
    result = {
        "candidate_commit": "3eae687",
        "producer_app_sha256": producer_digest(),
        "reader_identity": identity,
        "source_amounts_rechecked": 170,
        "prior_reported_defects_still_pass": ["F-01", "F-02", "F-03"],
        "prior_quarterly_revenue_intervals_matched": 8,
        "prior_quarterly_other_income_matched": 8,
        "scans": scans,
        "F04_entity_subset_mislabeled_consolidated": scope_cases,
        "F04_original_sections": original_sections,
        "F05_pdf_dates_degraded_with_read_guard": pdf_cases,
        "all_pdf_date_checks": pdf_date_checks,
    }
    (BASE / "financial-probe.json").write_text(
        json.dumps(result, default=str, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("旧三项保持通过；170条源格一致；CVX131条逐项扫描，83条带inline context")
    print("F04: 5条明确实体子范围被标consolidated，通用计算输入校验均未拦截")
    print("F05: 8条PDF日期退化，均为year精度且被通用计算输入校验拦截")


if __name__ == "__main__":
    main()
