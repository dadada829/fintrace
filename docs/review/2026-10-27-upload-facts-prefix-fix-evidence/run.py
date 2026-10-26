"""F-03同源新实例复验：其他收益八季度及旧两项修复，保留旧失败库。"""

from __future__ import annotations

import importlib.util
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/upload-facts-prefix-fix-20261027"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
import psycopg
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url


def load_prior():
    spec = importlib.util.spec_from_file_location(
        "prior_scope_quarter_replay",
        ROOT / "docs/review/2026-10-27-upload-facts-fix-evidence/run.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_other_income(resources, receipts):
    cvx = next(r for r in receipts if r["ticker"] == "CVX")
    url = make_url(resources["reader_url"])
    assert (
        url.database == resources["database"]
        and url.username == resources["reader_role"]
    )
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
    ) as conn:
        assert not conn.execute(
            "SELECT has_table_privilege(current_user,'facts','INSERT')"
        ).fetchone()["has_table_privilege"]
        rows = conn.execute(
            """SELECT f.metric_code,f.label,f.value_num::text AS value,f.period_start,f.period_end,f.scope,f.currency,f.scale,f.source_row,f.source_col FROM facts f JOIN table_cells tc ON tc.cell_id=f.source_cell_id JOIN tables t ON t.table_id=tc.table_id WHERE t.doc_id=%s AND t.ordinal=142 AND f.metric_code='other_income' AND f.superseded_by IS NULL ORDER BY f.period_start""",
            (cvx["ingestion"]["doc_id"],),
        ).fetchall()
    expected = {
        ("2025-10-01", "2025-12-31"): "423",
        ("2025-07-01", "2025-09-30"): "576",
        ("2025-04-01", "2025-06-30"): "-89",
        ("2025-01-01", "2025-03-31"): "689",
        ("2024-10-01", "2024-12-31"): "3204",
        ("2024-07-01", "2024-09-30"): "482",
        ("2024-04-01", "2024-06-30"): "401",
        ("2024-01-01", "2024-03-31"): "695",
    }
    assert (
        len(rows) == 8
        and {
            (str(x["period_start"]), str(x["period_end"])): str(Decimal(x["value"]))
            for x in rows
        }
        == expected
    )
    assert all(
        x["source_row"] == 6
        and x["label"] == "Other income (loss)"
        and x["scope"] == "consolidated"
        and x["currency"] == "USD"
        and x["scale"] == 1000000
        for x in rows
    )
    return {"matched": 8, "total": 8, "expected_source_row": 6, "facts": rows}


def main():
    resources = json.loads((PRIVATE / "resources.json").read_bytes())
    assert resources["database"] not in {
        "fintrace_upload_facts_e85bcdc54a5f",
        "fintrace_upload_facts_4c3782d79a51",
    }
    module = load_prior()
    old_checks = module.financial_checks

    def expanded_checks(resources, receipts):
        return {
            **old_checks(resources, receipts),
            "quarterly_other_income": check_other_income(resources, receipts),
        }

    module.financial_checks = expanded_checks
    module.PRIVATE = PRIVATE
    module.BASE = BASE
    module.main()
    print("F-03八季度其他收益金额/源行/期间8/8一致，2025Q4正确值423；旧两项仍通过")


if __name__ == "__main__":
    main()
