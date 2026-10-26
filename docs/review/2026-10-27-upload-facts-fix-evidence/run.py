"""在全新隔离实例重放同一HTML/PDF，实查担保范围及八个季度，不改旧验收库。"""

from __future__ import annotations

import asyncio
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/upload-facts-fix-20261027"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
import psycopg
from app.facts.production import producer_digest
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url


def financial_checks(resources, receipts):
    url = make_url(resources["reader_url"])
    assert (
        url.database == resources["database"]
        and url.username == resources["reader_role"]
    )
    cvx = next(r for r in receipts if r["ticker"] == "CVX")
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
    ) as conn:
        identity = conn.execute(
            "SELECT current_user,current_database(),has_table_privilege(current_user,'facts','INSERT') AS can_insert"
        ).fetchone()
        assert not identity["can_insert"]
        facts = conn.execute(
            """SELECT f.metric_code,f.value_num::text AS value,f.period_start,f.period_end,f.scope,t.ordinal FROM facts f JOIN table_cells tc ON tc.cell_id=f.source_cell_id JOIN tables t ON t.table_id=tc.table_id WHERE t.doc_id=%s AND f.superseded_by IS NULL AND (t.ordinal IN (114,115,142) OR (f.metric_code='net_income' AND f.period_start='2025-01-01' AND f.period_end='2025-12-31')) ORDER BY t.ordinal,f.metric_code,f.period_end""",
            (cvx["ingestion"]["doc_id"],),
        ).fetchall()
    annual = [
        f
        for f in facts
        if f["metric_code"] == "net_income"
        and str(f["period_start"]) == "2025-01-01"
        and str(f["period_end"]) == "2025-12-31"
        and f["scope"] == "consolidated"
    ]
    assert (
        len(annual) == 1
        and annual[0]["value"] == "12485"
        and annual[0]["ordinal"] == 152
    )
    assert not any(f["ordinal"] in (114, 115) for f in facts)
    quarters = [
        f for f in facts if f["ordinal"] == 142 and f["metric_code"] == "total_revenue"
    ]
    expected = {
        ("2025-10-01", "2025-12-31"): "46873",
        ("2025-07-01", "2025-09-30"): "49726",
        ("2025-04-01", "2025-06-30"): "44822",
        ("2025-01-01", "2025-03-31"): "47610",
        ("2024-10-01", "2024-12-31"): "52226",
        ("2024-07-01", "2024-09-30"): "50669",
        ("2024-04-01", "2024-06-30"): "51181",
        ("2024-01-01", "2024-03-31"): "48716",
    }
    assert (
        len(quarters) == 8
        and {
            (str(f["period_start"]), str(f["period_end"])): f["value"] for f in quarters
        }
        == expected
    )
    return {
        "identity": identity,
        "annual_net_income_matches_original_consolidated_profitloss": True,
        "excluded_group_fact_count": 0,
        "quarterly_revenue_intervals_matched": len(quarters),
        "facts": facts,
    }


def main():
    spec = importlib.util.spec_from_file_location(
        "prior_upload_app_acceptance",
        ROOT / "docs/review/2026-10-26-upload-facts-app-evidence/run.py",
    )
    prior = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    prior.PRIVATE = PRIVATE
    resources = prior.load(PRIVATE / "resources.json")
    assert resources["database"].startswith("fintrace_upload_facts_")
    assert resources["database"] != "fintrace_upload_facts_e85bcdc54a5f"
    cases = prior.sources()
    candidate = producer_digest()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        with prior.database_only(resources) as network:
            receipts = loop.run_until_complete(prior.application(resources, cases))
    finally:
        loop.run_until_complete(loop.shutdown_asyncgens())
        loop.close()
    assert candidate == producer_digest()
    readback = prior.reader(resources, receipts)
    checks = financial_checks(resources, receipts)
    prior.save(BASE / "application-results.json", receipts)
    prior.save(BASE / "reader-results.json", readback)
    prior.save(BASE / "financial-checks.json", checks)
    prior.save(
        BASE / "application-summary.json",
        {
            "status": "same_original_html_pdf_replay_and_two_financial_repairs_passed",
            "database": resources["database"],
            "application_role": resources["app_role"],
            "reader_role": resources["reader_role"],
            "producer_app_sha256": candidate,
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
            "annual_net_income": "12485",
            "excluded_group_fact_count": 0,
            "quarterly_revenue_intervals_matched": 8,
            "python_socket_guard": network,
            "new_downloads": 0,
            "model_calls": 0,
            "gold_delta": 0,
            "production_enabled": False,
        },
    )
    print(
        "同一HTML/PDF新库重放通过；合并净利润12485，担保组合事实0，八季度金额/起止日8/8一致"
    )


if __name__ == "__main__":
    main()
