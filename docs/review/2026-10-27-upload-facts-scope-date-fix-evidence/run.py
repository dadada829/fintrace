"""同一HTML/PDF新实例复验：实体子范围与PDF日期，包含旧三项正向对照。"""

from __future__ import annotations

import asyncio
import importlib.util
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/upload-facts-scope-date-fix-20261027"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
import psycopg
from app.facts.production import producer_digest
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def financial_checks(resources, receipts):
    old = load_module(
        "old_three_defects",
        ROOT / "docs/review/2026-10-27-upload-facts-prefix-fix-evidence/run.py",
    )
    f03 = old.check_other_income(resources, receipts)
    retained = old.load_prior().financial_checks(resources, receipts)
    url = make_url(resources["reader_url"])
    assert (
        url.database == resources["database"]
        and url.username == resources["reader_role"]
    )
    results = {}
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
    ) as connection:
        identity = connection.execute(
            "SELECT current_user,current_database(),has_table_privilege(current_user,'facts','INSERT') AS can_insert"
        ).fetchone()
        assert not identity["can_insert"]
        for case in receipts:
            rows = connection.execute(
                """SELECT f.metric_code,f.label,f.value_num::text AS value,f.period_start,f.period_end,f.period_precision,f.scope,f.currency,f.scale,f.source_table_ordinal,f.source_row,f.source_col FROM facts f JOIN table_cells tc ON tc.cell_id=f.source_cell_id JOIN tables t ON t.table_id=tc.table_id WHERE t.doc_id=%s AND f.superseded_by IS NULL ORDER BY f.metric_code,f.period_end,f.period_start""",
                (case["ingestion"]["doc_id"],),
            ).fetchall()
            if case["ticker"] == "CVX":
                assert not [f for f in rows if f["source_table_ordinal"] in (201, 250)]
                tax = [
                    f
                    for f in rows
                    if f["metric_code"] == "income_before_tax"
                    and f["source_table_ordinal"] == 152
                ]
                assert {(str(f["period_end"]), f["value"]) for f in tax} == {
                    ("2025-12-31", "19743"),
                    ("2024-12-31", "27506"),
                    ("2023-12-31", "29584"),
                }
                results["F04"] = {
                    "reported_subset_facts_remaining": 0,
                    "group_income_before_tax": tax,
                    "source_201_250_fact_count": 0,
                }
            else:
                date_checks = []
                for fact in rows:
                    n = fact["source_table_ordinal"]
                    col = fact["source_col"]
                    if n == 103:
                        year = {1: 2026, 2: 2026, 4: 2025, 5: 2025}[col]
                        start = None
                    elif n == 105:
                        year = {2: 2026, 3: 2026, 5: 2025, 6: 2025, 8: 2024, 9: 2024}[
                            col
                        ]
                        start = f"{year - 1}-02-01"
                    elif n == 106:
                        year = {2: 2026, 4: 2025, 6: 2024}[col]
                        start = f"{year - 1}-02-01"
                    elif n == 111:
                        year = {1: 2026, 2: 2026, 4: 2025, 5: 2025, 7: 2024, 8: 2024}[
                            col
                        ]
                        start = f"{year - 1}-02-01"
                    elif n == 112:
                        year = {5: 2026, 6: 2025, 7: 2024}[col]
                        start = f"{year - 1}-02-01"
                    else:
                        raise AssertionError(
                            "new_source_requires_independent_date_reference:" + str(n)
                        )
                    assert (
                        str(fact["period_end"]) == f"{year}-01-31"
                        and (
                            str(fact["period_start"]) if fact["period_start"] else None
                        )
                        == start
                    )
                    assert fact["period_precision"] == "exact"
                    date_checks.append(fact)
                for metric, values in {
                    "total_assets": {"2766536": "2026-01-31", "1422974": "2025-01-31"},
                    "cash_and_equivalents": {
                        "380196": "2026-01-31",
                        "186331": "2025-01-31",
                    },
                    "accounts_payable": {"15329": "2026-01-31", "10439": "2025-01-31"},
                    "depreciation_amortization": {
                        "37115": "2026-01-31",
                        "28868": "2025-01-31",
                    },
                }.items():
                    for value, end in values.items():
                        selected = [
                            f
                            for f in rows
                            if f["metric_code"] == metric
                            and Decimal(f["value"]) == Decimal(value)
                        ]
                        assert (
                            len(selected) == 1 and str(selected[0]["period_end"]) == end
                        )
                cash = [f for f in rows if f["metric_code"] == "cfo_operating"]
                assert {(str(f["period_end"]), f["value"]) for f in cash} == {
                    ("2026-01-31", "282908"),
                    ("2025-01-31", "48228"),
                    ("2024-01-31", "-4518"),
                }
                results["F05"] = {
                    "date_checks_matched": len(date_checks),
                    "date_checks_total": len(rows),
                    "reported_eight_dates_restored": 8,
                    "year_precision_facts": 0,
                    "facts": date_checks,
                }
    return {
        "reader_identity": identity,
        "old_F01_F02": retained,
        "old_F03": f03,
        **results,
    }


def main():
    module = load_module(
        "initial_upload_acceptance",
        ROOT / "docs/review/2026-10-26-upload-facts-app-evidence/run.py",
    )
    module.PRIVATE = PRIVATE
    resources = module.load(PRIVATE / "resources.json")
    assert resources["database"] not in {
        "fintrace_upload_facts_e85bcdc54a5f",
        "fintrace_upload_facts_4c3782d79a51",
        "fintrace_upload_facts_98a061cd53e3",
    }
    cases = module.sources()
    candidate = producer_digest()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        with module.database_only(resources) as network:
            receipts = loop.run_until_complete(module.application(resources, cases))
    finally:
        loop.run_until_complete(loop.shutdown_asyncgens())
        loop.close()
    assert producer_digest() == candidate
    readback = module.reader(resources, receipts)
    checks = financial_checks(resources, receipts)
    for file, value in [
        ("application-results.json", receipts),
        ("reader-results.json", readback),
        ("financial-checks.json", checks),
    ]:
        module.save(BASE / file, value)
    module.save(
        BASE / "application-summary.json",
        {
            "status": "F04_F05_and_previous_three_defects_passed",
            "producer_app_sha256": candidate,
            "database": resources["database"],
            "application_role": resources["app_role"],
            "reader_role": resources["reader_role"],
            "documents": len(receipts),
            "auto_identified_documents": sum(
                r["facts"]["confirmation"] is None for r in receipts
            ),
            "facts_written": sum(
                r["facts"]["result"]["commit"]["written"] for r in receipts
            ),
            "facts_read_back": sum(len(r["facts"]) for r in readback["documents"]),
            "prior_rubrik_snapshot_values_matched": readback[
                "prior_rubrik_snapshot_values_matched"
            ],
            "entity_subset_facts_remaining": 0,
            "group_tax_income_matches": 3,
            "reported_pdf_dates_fixed": 8,
            "rbrk_date_checks_matched": checks["F05"]["date_checks_matched"],
            "rbrk_date_checks_total": checks["F05"]["date_checks_total"],
            "old_three_defects_retained": True,
            "python_socket_guard": network,
            "new_downloads": 0,
            "model_calls": 0,
            "gold_delta": 0,
            "production_enabled": False,
        },
    )
    print(
        "F04子范围事实0、集团税前利润三年正确；F05八日期恢复且全部RBRK事实日期精确；旧三项保持通过"
    )


if __name__ == "__main__":
    main()
