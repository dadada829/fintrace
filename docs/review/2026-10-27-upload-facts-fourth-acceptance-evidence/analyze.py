"""冻结回查后的指标语义探针和缺口分类；不写事实或缺口。"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter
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

from app.facts.calculations import _invalid_input, calculate_metric, check_balance_sheet
from app.facts.metric_dict import match_metric
from app.facts.query import to_view
from app.facts.source_snapshot import restore_source


def view(record):
    fact = dict(record)
    for key in ("value_num", "confidence"):
        fact[key] = Decimal(fact[key])
    for key in ("period_start", "period_end"):
        fact[key] = date.fromisoformat(fact[key]) if fact[key] else None
    return to_view(SimpleNamespace(**fact))


def category(gap):
    reason = gap["reason"]
    if "异值冲突" in reason:
        return "candidate_conflict_rejected"
    if gap["missing_fields"]:
        return "scope_missing_rejected"
    if reason == "标签未匹配到指标":
        return "unmapped_label_needs_review"
    if "标签不完整或含未验证的限定词" in reason:
        return "qualified_label_needs_review"
    if "范围" in reason or "业务合并" in reason:
        return "entity_or_transaction_subset_rejected"
    if "指标与报表类型不符" in reason:
        return "statement_type_rejected"
    if "合计行优先" in reason:
        return "duplicate_component_rejected"
    return "structure_period_or_quality_rejected"


def main():
    spec = importlib.util.spec_from_file_location("collector", BASE / "run.py")
    collector = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(collector)
    audit = collector.load(BASE / "source-audit.json")
    assert collector.producer_digest() == audit["producer_app_sha256"]
    documents = audit["documents"]
    probes = []
    for label in (
        "Time deposits",
        "Selling, general and administrative expenses",
        "Net loss",
        "Loss from operations",
        "Loss before income taxes",
        "Total stockholders' deficit",
        "Accounts receivable, net of allowances of $299 and $499",
    ):
        metric = match_metric(label)
        probes.append(
            {
                "original_label": label,
                "matched_code": metric.code if metric else None,
                "canonical_name_cn": metric.name_cn if metric else None,
                "canonical_name_en": metric.name_en if metric else None,
            }
        )
    deposits = [
        x
        for d in documents
        for x in d["facts"]
        if d["ticker"] == "CVX" and x["fact"]["metric_code"] == "deposits"
    ]
    sga = [
        x
        for d in documents
        for x in d["facts"]
        if d["ticker"] == "CVX" and x["fact"]["metric_code"] == "general_and_administrative"
    ]
    assert len(deposits) == 2 and len(sga) == 11
    assert all(x["source"]["concept"] == "TimeDepositsAtCarryingValue" for x in deposits)
    assert all(x["fact"]["label"] == "Selling, general and administrative expenses" for x in sga)
    assert not any(_invalid_input(view(x["fact"])) for x in deposits + sga)
    rubrik = next(d for d in documents if d["ticker"] == "RBRK")
    for code in (
        "net_income",
        "operating_income",
        "income_before_tax",
        "total_equity",
        "accounts_receivable_net",
    ):
        assert not any(x["fact"]["metric_code"] == code for x in rubrik["facts"])
    fy2026 = [view(x["fact"]) for x in rubrik["facts"] if x["fact"]["period_end"] == "2026-01-31"]
    net_margin = calculate_metric("net_margin", fy2026)
    balance = check_balance_sheet(fy2026)
    assert net_margin.value is None and balance.status == "no_data"
    gap_rows = []
    for d in documents:
        for number, gap in enumerate(d["gaps"]):
            gap_rows.append(
                {
                    "ticker": d["ticker"],
                    "record_index": number,
                    "table": gap["source_table_ordinal"],
                    "row": gap["source_row"],
                    "label": gap["label"],
                    "category": category(gap),
                    "reason": gap["reason"],
                }
            )
    categories = dict(Counter(x["category"] for x in gap_rows))
    assert sum(categories.values()) == 938
    assert (
        categories["candidate_conflict_rejected"] == 7 and categories["scope_missing_rejected"] == 3
    )
    contexts = []
    resources = collector.load(
        ROOT / "backend/var/upload-facts-scope-date-fix-20261027/resources.json"
    )
    url = make_url(resources["reader_url"])
    assert url.database == resources["database"] == audit["reader_identity"]["current_database"]
    assert url.username == resources["reader_role"]
    receipts = collector.load(
        ROOT
        / "docs/review/2026-10-27-upload-facts-scope-date-fix-evidence/application-results.json"
    )
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
    ) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        assert (
            conn.execute("SELECT current_user").fetchone()["current_user"]
            == resources["reader_role"]
        )
        for receipt in receipts:
            job = conn.execute(
                "SELECT source_snapshot,source_snapshot_sha256 "
                "FROM fact_production_jobs WHERE job_id=%s",
                (receipt["facts"]["job_id"],),
            ).fetchone()
            parsed = restore_source(job["source_snapshot"], job["source_snapshot_sha256"])
            ordinals = (
                {142, 152, 156, 183, 186} if receipt["ticker"] == "CVX" else {103, 105, 137, 159}
            )
            for table in parsed.tables:
                if table.ordinal in ordinals:
                    contexts.append(
                        {
                            "ticker": receipt["ticker"],
                            "ordinal": table.ordinal,
                            "page_no": table.page_no,
                            "title": table.title,
                            "kind": table.statement_kind,
                            "context_error": table.context_error,
                            "rows": table.grid,
                        }
                    )
    selected_missing = [
        g
        for g in rubrik["gaps"]
        if (g["source_table_ordinal"], g["source_row"])
        in {(105, 17), (105, 22), (105, 24), (103, 32), (103, 4)}
    ]
    assert len(selected_missing) == 5
    result = {
        "producer_app_sha256": audit["producer_app_sha256"],
        "status": "financial_semantic_acceptance_failed",
        "facts_scanned": 200,
        "F06": {"misclassified_asset_time_deposits": deposits, "count": 2},
        "F07": {"combined_selling_general_administrative_as_general_only": sga, "count": 11},
        "F08": {
            "selected_missing_source_rows": selected_missing,
            "selected_rows": 5,
            "selected_period_values": 13,
            "net_margin_reason": net_margin.reason,
            "balance_check_status": balance.status,
            "balance_check_reason": balance.reason,
        },
        "label_match_probes": probes,
        "gap_records_total": len(gap_rows),
        "gap_categories": categories,
        "commit_gap_rows": 10,
        "conflict_candidate_events": sum(
            d["commit_report"]["rejected_conflicts"] for d in documents
        ),
        "generic_input_gate_rejects_F06_F07": False,
        "new_uploads": 0,
        "new_downloads": 0,
        "model_calls": 0,
        "fact_writes": 0,
        "gold_delta": 0,
        "production_enabled": False,
    }
    collector.save(BASE / "financial-findings.json", result)
    collector.save(BASE / "gap-classification.json", gap_rows)
    collector.save(BASE / "source-contexts.json", contexts)
    print(
        json.dumps(
            {
                "facts_scanned": 200,
                "F06_misclassified": 2,
                "F07_misclassified": 11,
                "F08_selected_missing_period_values": 13,
                "gap_categories": categories,
                "conflict_events": result["conflict_candidate_events"],
                "net_margin_reason": net_margin.reason,
                "balance_check": balance.status,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
