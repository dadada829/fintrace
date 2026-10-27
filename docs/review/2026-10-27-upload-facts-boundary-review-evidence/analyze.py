"""原表行层级、流动性及组成项候选的只读分析；诊断合计不写入事实。"""

from __future__ import annotations

import ast
import hashlib
import html
import importlib.util
import json
import re
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
import psycopg
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from app.facts.authority import candidate_rank
from app.facts.calculations import _invalid_input
from app.facts.extractor import extract_table
from app.facts.metric_dict import all_metrics, by_code
from app.facts.models import Scope
from app.facts.query import to_view
from app.facts.source_snapshot import restore_source
from app.ingest.normalize import parse_number


def fact_view(record):
    f = dict(record)
    for field in ("value_num", "confidence"):
        f[field] = Decimal(f[field])
    for field in ("period_start", "period_end"):
        f[field] = date.fromisoformat(f[field]) if f[field] else None
    return to_view(SimpleNamespace(**f))


def main():
    spec = importlib.util.spec_from_file_location("boundary_collector", BASE / "run.py")
    collector = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(collector)
    audit = collector.load(BASE / "source-audit.json")
    assert collector.producer_digest() == audit["producer_app_sha256"]
    resources = collector.load(ROOT / "backend/var/upload-facts-metric-fix-20261027/resources.json")
    receipts = collector.load(
        ROOT / "docs/review/2026-10-27-upload-facts-metric-fix-evidence/application-results.json"
    )
    url = make_url(resources["reader_url"])
    assert url.database == resources["database"] == audit["reader_identity"]["current_database"]
    assert url.username == resources["reader_role"]
    tables = {}
    contexts = []
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
    ) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        for receipt in receipts:
            job = conn.execute(
                "SELECT source_snapshot,source_snapshot_sha256 "
                "FROM fact_production_jobs WHERE job_id=%s",
                (receipt["facts"]["job_id"],),
            ).fetchone()
            parsed = restore_source(job["source_snapshot"], job["source_snapshot_sha256"])
            selected = {142, 152, 183, 186} if receipt["ticker"] == "CVX" else {103, 105, 159}
            tables[receipt["ticker"]] = {
                t.ordinal: t for t in parsed.tables if t.ordinal in selected
            }
            for t in tables[receipt["ticker"]].values():
                contexts.append(
                    {
                        "ticker": receipt["ticker"],
                        "ordinal": t.ordinal,
                        "page_no": t.page_no,
                        "kind": t.statement_kind,
                        "title": t.title,
                        "authority": t.source_authority,
                        "header_rows": t.header_rows,
                        "label_column": t.label_column,
                        "rows": t.grid,
                    }
                )
    cvx = next(d for d in audit["documents"] if d["ticker"] == "CVX")
    rubrik = next(d for d in audit["documents"] if d["ticker"] == "RBRK")
    expense_facts = [
        x for x in cvx["facts"] if x["fact"]["metric_code"] == "total_operating_expenses"
    ]
    deferred_facts = [x for x in rubrik["facts"] if x["fact"]["metric_code"] == "deferred_revenue"]
    assert len(expense_facts) == 11 and len(deferred_facts) == 2
    assert not any(_invalid_input(fact_view(x["fact"])) for x in expense_facts + deferred_facts)
    expenses = []
    t = tables["CVX"][152]
    for year, col in [(2025, 6), (2024, 15), (2023, 21)]:
        parts = [
            {"row": r, "label": t.grid[r][t.label_column], "amount": parse_number(t.grid[r][col])}
            for r in range(10, 18)
        ]
        total = parse_number(t.grid[18][col])
        assert all(p["amount"] is not None for p in parts)
        assert sum((p["amount"] for p in parts), Decimal(0)) == total
        operating = parts[1]["amount"]
        sga = parts[2]["amount"]
        assert operating != total and operating + sga > operating
        expenses.append(
            {
                "year": year,
                "operating_expense_component": operating,
                "sga_separate_component": sga,
                "reported_costs_and_other_deductions": total,
                "parts": parts,
                "diagnostic_only_not_proposed_opex_total": True,
            }
        )
    controls = []
    t = tables["RBRK"][105]
    for year, col in [(2026, 2), (2025, 5), (2024, 8)]:
        parts = [parse_number(t.grid[r][col]) for r in (12, 13, 14)]
        total = parse_number(t.grid[15][col])
        assert sum(parts, Decimal(0)) == total
        controls.append(
            {
                "year": year,
                "research": parts[0],
                "sales_and_marketing": parts[1],
                "ga": parts[2],
                "reported_total_operating_expenses": total,
                "component_sum_matched": True,
            }
        )
    deferred = []
    t = tables["RBRK"][103]
    for year, col in [(2026, 1), (2025, 4)]:
        current = parse_number(t.grid[17][col])
        noncurrent = parse_number(t.grid[19][col])
        selected = next(
            x["fact"] for x in deferred_facts if x["fact"]["period_end"] == f"{year}-01-31"
        )
        assert Decimal(selected["value_num"]) == current
        assert current is not None and noncurrent is not None and noncurrent > 0
        deferred.append(
            {
                "year": year,
                "current_row": 17,
                "current": current,
                "noncurrent_row": 19,
                "noncurrent": noncurrent,
                "diagnostic_component_sum": current + noncurrent,
                "fact_matches_current_only": True,
                "sum_is_not_committed_fact": True,
            }
        )
    subset_candidates = []
    for ticker, ordinals, codes in [
        ("CVX", (183, 186), {"total_assets", "total_liabilities", "accounts_payable"}),
        ("RBRK", (159,), {"research_and_development", "general_and_administrative"}),
    ]:
        for ordinal in ordinals:
            extraction = extract_table(tables[ticker][ordinal], scope=Scope.CONSOLIDATED)
            for c in extraction.candidates:
                if c.metric_code in codes:
                    subset_candidates.append(
                        {
                            "ticker": ticker,
                            "table": ordinal,
                            "metric": c.metric_code,
                            "value": c.value,
                            "period_start": c.period_start,
                            "period_end": c.period_end,
                            "source_cell": c.source_cell,
                            "label": c.label,
                            "scope": c.scope,
                            "authority": c.source_authority,
                            "rank": candidate_rank(c),
                            "complete": c.is_complete(),
                        }
                    )
    assert len(subset_candidates) == 16 and all(c["complete"] for c in subset_candidates)
    active_subset_sources = [
        x
        for d in audit["documents"]
        for x in d["facts"]
        if (d["ticker"] == "CVX" and x["fact"]["source_table_ordinal"] in (183, 186))
        or (d["ticker"] == "RBRK" and x["fact"]["source_table_ordinal"] == 159)
    ]
    assert not active_subset_sources
    native_source = next(c for c in audit["original_sources"] if c["ticker"] == "CVX")
    native_bytes = (ROOT / native_source["path"]).read_bytes()
    assert hashlib.sha256(native_bytes).hexdigest() == native_source["sha256"]
    raw = native_bytes.decode("utf-8")
    native_tables = [
        m[0]
        for m in re.finditer(r"<table\b.*?</table>", raw, re.S | re.I)
        if all(
            f'name="us-gaap:{concept}"' in m[0]
            for concept in (
                "OperatingCostsAndExpenses",
                "SellingGeneralAndAdministrativeExpense",
                "ProfitLoss",
            )
        )
    ]
    assert len(native_tables) == 1
    native_text = html.unescape(re.sub(r"<[^>]+>", " ", native_tables[0]))
    native_text = " ".join(native_text.split())
    native_path = BASE / "cvx-original-cost-statement.txt"
    if native_path.exists():
        assert native_path.read_text(encoding="utf-8") == native_text + "\n"
    native_path.write_text(native_text + "\n", encoding="utf-8", newline="\n")
    formulas = []
    for metric in all_metrics():
        if metric.calc_formula:
            names = {
                n.id
                for n in ast.walk(ast.parse(metric.calc_formula, mode="eval"))
                if isinstance(n, ast.Name)
            }
            if names & {"total_operating_expenses", "deferred_revenue"}:
                formulas.append(metric.code)
    assert not formulas
    result = {
        "producer_app_sha256": audit["producer_app_sha256"],
        "facts_read_back": 200,
        "status": "financial_boundary_review_not_closed",
        "F09": {
            "active_expense_component_as_total_code": 11,
            "facts": expense_facts,
            "cvx_cost_partition": expenses,
            "rbrk_valid_total_controls": controls,
            "canonical_metric_name": by_code("total_operating_expenses").name_en,
        },
        "F10": {
            "current_only_values_under_generic_code": 2,
            "facts": deferred_facts,
            "partitions": deferred,
            "canonical_metric_name": by_code("deferred_revenue").name_en,
            "canonical_total_contract_not_defined": True,
            "no_claim_current_amount_is_numerically_wrong": True,
        },
        "F11": {
            "subset_candidates_still_emitted": 16,
            "candidates": subset_candidates,
            "current_active_pollution_from_these_sources": 0,
            "requires_primary_missing_commit_test_after_implementation_authorization": True,
        },
        "generic_input_rejects_thirteen_boundary_facts": False,
        "current_builtin_derived_metrics_using_these_two_codes": formulas,
        "new_uploads": 0,
        "fact_writes": 0,
        "new_downloads": 0,
        "model_calls": 0,
        "gold_delta": 0,
        "production_enabled": False,
    }
    collector.save(BASE / "boundary-findings.json", result)
    collector.save(BASE / "source-contexts.json", contexts)
    print(
        json.dumps(
            {
                "active_expense_component_as_total_code": 11,
                "current_only_deferred_values": 2,
                "subset_candidates_still_emitted": len(subset_candidates),
                "current_builtin_derived_consumers": formulas,
                "status": result["status"],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
