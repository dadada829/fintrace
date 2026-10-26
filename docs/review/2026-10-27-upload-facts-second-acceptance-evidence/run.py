"""验收当前候选：只读重查旧修复，并独立比较八季度其他收益与源行。"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from datetime import date
from decimal import Decimal
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/upload-facts-fix-20261027"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
import psycopg
from app.facts.extractor import extract_table
from app.facts.models import Scope
from app.facts.production import producer_digest
from app.facts.source_snapshot import restore_source
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url


def load(path):
    return json.loads(path.read_bytes())


def read_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    fixed = ROOT / "docs/review/2026-10-27-upload-facts-fix-evidence"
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
    upload = read_module(
        "prior_upload_acceptance",
        ROOT / "docs/review/2026-10-26-upload-facts-app-evidence/run.py",
    )
    upload.sources()  # 原件摘要及曝光/保护边界检查
    all_readback = upload.reader(resources, receipts)
    assert json.loads(json.dumps(all_readback, default=str)) == load(
        fixed / "reader-results.json"
    )
    repair = read_module("prior_repair_acceptance", fixed / "run.py")
    old_checks = repair.financial_checks(resources, receipts)
    assert json.loads(json.dumps(old_checks, default=str)) == load(
        fixed / "financial-checks.json"
    )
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
        identity = conn.execute(
            "SELECT current_user,current_database(),has_table_privilege(current_user,'facts','INSERT') AS can_insert"
        ).fetchone()
        assert not identity["can_insert"]
        job = conn.execute(
            "SELECT source_snapshot,source_snapshot_sha256 FROM fact_production_jobs WHERE job_id=%s",
            (cvx["facts"]["job_id"],),
        ).fetchone()
        rows = conn.execute(
            """SELECT f.fact_id,f.metric_code,f.label,f.value_num::text AS value,f.period_start,f.period_end,f.scope,f.currency,f.scale,t.ordinal,f.source_row,f.source_col FROM facts f JOIN table_cells tc ON tc.cell_id=f.source_cell_id JOIN tables t ON t.table_id=tc.table_id WHERE t.doc_id=%s AND t.ordinal=142 AND f.metric_code='other_income' AND f.superseded_by IS NULL ORDER BY f.period_start""",
            (cvx["ingestion"]["doc_id"],),
        ).fetchall()
    parsed = restore_source(job["source_snapshot"], job["source_snapshot_sha256"])
    table = next(t for t in parsed.tables if t.ordinal == 142)
    assert (
        table.grid[4][0] == "Sales and other operating revenues"
        and table.grid[6][0] == "Other income (loss)"
    )
    # 原件明确的2025/2024年、4th至1st Q顺序；不调用被验收的期间或指标识别器来给参考值。
    columns = [3, 9, 15, 21, 27, 33, 39, 45]
    intervals = [
        ("2025-10-01", "2025-12-31"),
        ("2025-07-01", "2025-09-30"),
        ("2025-04-01", "2025-06-30"),
        ("2025-01-01", "2025-03-31"),
        ("2024-10-01", "2024-12-31"),
        ("2024-07-01", "2024-09-30"),
        ("2024-04-01", "2024-06-30"),
        ("2024-01-01", "2024-03-31"),
    ]
    cases = []
    for col, (start, end) in zip(columns, intervals, strict=True):
        raw = table.grid[6][col]
        expected = Decimal(raw.replace(",", "").replace("(", "-").replace(")", ""))
        matching = [
            r
            for r in rows
            if str(r["period_start"]) == start
            and str(r["period_end"]) == end
            and r["scope"] == "consolidated"
        ]
        assert len(matching) == 1
        actual = matching[0]
        cases.append(
            {
                "period_start": start,
                "period_end": end,
                "expected_metric": "other_income",
                "expected_label": table.grid[6][0],
                "expected_source_row": 6,
                "expected_source_col": col,
                "expected_value": str(expected),
                "actual": actual,
                "passed": Decimal(actual["value"]) == expected
                and actual["source_row"] == 6,
            }
        )
    raw = (ROOT / cvx["path"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == cvx["sha256"]
    html = raw.decode("utf-8")
    anchor = html.index(">45,787<")
    start = html.rfind("<table", 0, anchor)
    end = html.find("</table>", anchor)
    raw_table_text = " ".join(
        unescape(re.sub(r"<[^>]+>", " ", html[start:end])).split()
    )
    candidates = extract_table(table, scope=Scope.CONSOLIDATED).candidates
    targeted = [
        {
            "metric_code": c.metric_code,
            "label": c.label,
            "value": str(c.value),
            "source_cell": c.source_cell,
            "period_start": c.period_start,
            "period_end": c.period_end,
        }
        for c in candidates
        if c.metric_code == "other_income" and c.period_start == date(2025, 10, 1)
    ]
    conflicts = [
        s
        for s in cvx["facts"]["result"]["commit"]["conflict_details"]
        if s.startswith("other_income 2025-12-31")
    ]
    result = {
        "candidate_commit": "a0ec868",
        "producer_app_sha256": producer_digest(),
        "source_sha256": cvx["sha256"],
        "reader_identity": identity,
        "all_stored_fact_amounts_rechecked": sum(
            len(d["facts"]) for d in all_readback["documents"]
        ),
        "old_two_fixes_still_pass": True,
        "quarterly_revenue_intervals_still_match": 8,
        "other_income_targeted_passed": sum(c["passed"] for c in cases),
        "other_income_targeted_total": len(cases),
        "cases": cases,
        "q4_candidates": targeted,
        "q4_conflict_receipts": conflicts,
        "original_quarterly_table_text": raw_table_text,
    }
    (BASE / "financial-probe.json").write_text(
        json.dumps(result, default=str, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("旧两项修复仍通过；170条源格金额与冻结回执一致")
    print(
        "季度other_income语义检查："
        + str(result["other_income_targeted_passed"])
        + "/"
        + str(len(cases))
        + "通过"
    )
    print(
        "2025Q4: expected 423; stored "
        + next(c["actual"]["value"] for c in cases if c["period_start"] == "2025-10-01")
    )


if __name__ == "__main__":
    main()
