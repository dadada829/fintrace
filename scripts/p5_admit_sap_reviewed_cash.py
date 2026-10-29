"""沿用已采纳的源格复核快照路径准入SAP现金；不写L3或声称产品抽取已修复。"""

import json
import sys
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
import psycopg
from psycopg.rows import dict_row

from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.contracts import (
    AnalysisPeriod,
    CellSource,
    NarrativeSource,
    SnapshotArtifact,
    SnapshotFact,
)
from app.diligence.inputs import CashComposition, DiligenceInputs, ReviewReceipt
from scripts.p5_prepare_sap_additional_equations import sha
from scripts.p5_probe_sap_signed_fact_readiness import reviewed_cases
from scripts.p5_register_lottery_fy2023_source import helper
from scripts.p5_register_sap_subtotal_sources import save

BASE = ROOT / "docs/review/2026-10-29-p5-sap-reviewed-cash-admission-evidence"
ORIGINAL = ROOT / "docs/review/2026-10-29-p5-sap-r01-admission-evidence"
RUNTIME = ROOT / "docs/review/2026-10-29-p5-sap-r01-runtime-evidence"
METRICS = {
    "opening": "cash_at_beginning_of_period",
    "closing": "cash_at_end_of_period",
    "operating": "cfo_operating",
    "investing": "cfi_investing",
    "financing": "cff_financing",
    "fx": "fx_effect_on_cash",
}


def export_source(key, cases):
    record = json.loads((RUNTIME / key / "ingestion.json").read_bytes())
    binding = json.loads((RUNTIME / key / "reader-binding.json").read_bytes())
    helpers = helper()
    helpers.PRIVATE = ROOT / "backend/var/p5-sap-r01-20261029" / key
    expected = {(c["row"], c["col"]): c for case in cases for c in case["cells"]}
    ordinals = {c["table_ordinal"] for c in expected.values()}
    if len(ordinals) != 1 or len(expected) != 18:
        raise ValueError("每份原件必须唯一现金流主表及18个源格")
    with psycopg.connect(
        helpers.reader_url().set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        options="-c default_transaction_read_only=on -c statement_timeout=30000",
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        identity = conn.execute(
            "SELECT current_database() AS db,current_user AS role,"
            "current_setting('transaction_read_only') AS readonly"
        ).fetchone()
        if identity != {"db": binding["database"], "role": binding["role"], "readonly": "on"}:
            raise ValueError("实际只读来源身份不符")
        doc = conn.execute(
            "SELECT file_hash,byte_size FROM documents WHERE doc_id=%s", (record["doc_id"],)
        ).fetchone()
        if (
            doc["file_hash"] != record["source_sha256"]
            or doc["byte_size"] != record["retained_bytes"]
        ):
            raise ValueError("来源原件身份不符")
        table = conn.execute(
            "SELECT table_id,ordinal,unit,scale,currency FROM tables "
            "WHERE doc_id=%s AND ordinal=%s",
            (record["doc_id"], next(iter(ordinals))),
        ).fetchone()
        if (table["unit"], table["scale"], table["currency"]) != ("million", 1000000, "EUR"):
            raise ValueError("真实现金表单位、倍率或币种不符")
        blocks = conn.execute(
            "SELECT block_id,source_anchor FROM blocks WHERE doc_id=%s AND source_table_ordinal=%s",
            (record["doc_id"], table["ordinal"]),
        ).fetchall()
        if len(blocks) != 1:
            raise ValueError("现金表正文块不唯一")
        full_cells = conn.execute(
            "SELECT cell_id,row_idx,col_idx,raw_text,norm_text,value_num,header_path "
            "FROM table_cells "
            "WHERE table_id=%s ORDER BY row_idx,col_idx",
            (table["table_id"],),
        ).fetchall()
        selected = []
        for row in full_cells:
            expected_cell = expected.get((row["row_idx"], row["col_idx"]))
            if expected_cell is None:
                continue
            if (
                row["value_num"] != Decimal(expected_cell["value"])
                or row["raw_text"] != expected_cell["raw_text"]
                or expected_cell["source_sha256"] != doc["file_hash"]
            ):
                raise ValueError("真实源格与独立签收清单不同")
            chunks = conn.execute(
                "SELECT chunk_id,text FROM chunks WHERE doc_id=%s AND table_id=%s "
                "AND chunk_type='row' AND row_idx=%s",
                (record["doc_id"], table["table_id"], row["row_idx"]),
            ).fetchall()
            if len(chunks) != 1:
                raise ValueError("真实行片不唯一")
            selected.append(
                {**row, "chunk_id": chunks[0]["chunk_id"], "chunk_text": chunks[0]["text"]}
            )
        if len(selected) != 18:
            raise ValueError("现金源格回读不完整")
        closing = next(c for c in cases[0]["cells"] if c["role"] == "closing")
        row = next(
            r for r in selected if (r["row_idx"], r["col_idx"]) == (closing["row"], closing["col"])
        )
        quote = "Cash and cash equivalents at the end of the period"
        if quote not in row["chunk_text"]:
            raise ValueError("现金范围标签不在真实行片中")
        start = row["chunk_text"].index(quote)
        anchor = NarrativeSource(
            doc_id=record["doc_id"],
            file_sha256=doc["file_hash"],
            chunk_id=row["chunk_id"],
            block_ids=(blocks[0]["block_id"],),
            start=start,
            end=start + len(quote),
            raw_text=quote,
            raw_sha256=sha(quote.encode()),
            source_anchor=blocks[0]["source_anchor"],
        )
        facts = conn.execute("SELECT count(*) AS count FROM facts").fetchone()["count"]
        if facts != 6:
            raise ValueError("原R01来源库事实数发生变化")
    return json.loads(
        json.dumps(
            {
                "doc_id": record["doc_id"],
                "source_sha256": record["source_sha256"],
                "table": table,
                "cells": selected,
                "full_statement_cells": full_cells,
                "full_statement_cells_sha256": sha(
                    json.dumps(full_cells, default=str, sort_keys=True).encode()
                ),
                "scope_anchor": anchor.model_dump(mode="json"),
                "source_l3_facts": facts,
                "read_only": True,
                "database_writes": 0,
            },
            default=str,
        )
    )


def admit(key, cases, decision, decision_sha, evidence):
    value = DiligenceInputs.model_validate_json((ORIGINAL / key / "inputs.json").read_bytes())
    snapshot = value.target.snapshot.model_dump(mode="json")
    facts = list(snapshot["facts"])
    compositions, results = [], []
    periods = list(snapshot["analysis"]["periods"])
    for case in cases:
        signed = next(r for r in decision["labels"] if r["case_id"] == case["case_id"])
        if not signed["cash_complete_components_accepted"]:
            raise ValueError("完整现金组成项未独立签收")
        end, start = case["period_end_start"]
        period = {"kind": "duration", "start": start, "end": end}
        periods.append(period)
        for cell in case["cells"]:
            row = next(
                r
                for r in evidence["cells"]
                if (r["row_idx"], r["col_idx"]) == (cell["row"], cell["col"])
            )
            source = CellSource(
                doc_id=evidence["doc_id"],
                file_sha256=evidence["source_sha256"],
                table_id=evidence["table"]["table_id"],
                table_ordinal=evidence["table"]["ordinal"],
                cell_id=row["cell_id"],
                row=row["row_idx"],
                col=row["col_idx"],
                chunk_id=row["chunk_id"],
                raw_text=row["raw_text"],
                raw_sha256=sha(row["raw_text"].encode()),
                header_path=row["header_path"],
                cell_value=cell["value"],
            )
            fact = SnapshotFact(
                fact_id=uuid5(
                    NAMESPACE_URL, "sap-reviewed-cash:" + case["case_id"] + ":" + source.sha256
                ),
                entity_id=snapshot["analysis"]["entity_id"],
                metric_code=METRICS[cell["role"]],
                scope="consolidated",
                period=period,
                unit="million",
                scale=1000000,
                currency="EUR",
                value=cell["value"],
                label=cell["row_text"][0],
                extractor="rule",
                confidence="1",
                unit_source="table",
                period_precision="exact",
                xbrl_agreement="no_data",
                source_authority="statement",
                source_format="html_table",
                source=source,
            )
            facts.append(fact.model_dump(mode="json"))
        payload = {
            "period": AnalysisPeriod.model_validate(period),
            "component_metrics": tuple(
                METRICS[c["role"]] for c in case["cells"] if c["role"] != "closing"
            ),
            "source": NarrativeSource.model_validate(evidence["scope_anchor"]),
        }
        proposition = CashComposition.model_construct(**payload).proposition_sha256
        receipt = ReviewReceipt(
            source_sha256=payload["source"].raw_sha256,
            proposition_sha256=proposition,
            actor="user",
            version="p5-sap-reviewed-cash-20261029-v1",
            mode="human_verified",
            reason="用户签收16视图及现金完整组成项，仅开发；原答复SHA "
            + decision_sha
            + "；完整源表SHA "
            + evidence["full_statement_cells_sha256"],
        )
        compositions.append(CashComposition(**payload, receipt=receipt))
    snapshot["analysis"]["periods"] = periods
    snapshot["facts"] = facts
    from app.diligence.contracts import FactsSnapshot

    target = FactsSnapshot.model_validate(snapshot)
    data = value.model_dump(mode="json")
    data["target"] = SnapshotArtifact(snapshot=target, snapshot_sha256=target.sha256).model_dump(
        mode="json"
    )
    data["cash_compositions"] = [c.model_dump(mode="json") for c in compositions]
    data["policy"]["qualification_hashes"] = [c.receipt.sha256 for c in compositions]
    data["policy"]["threshold_basis"] += (
        "；沿用已采纳源格复核快照路径准入六项现金，不声称L3原生抽取已修复"
    )
    resources = data["resources"]
    resources["profile"] = "sap-reviewed-cash-source-cell-snapshot"
    resources["max_facts"] = len(facts)
    resources["max_text_bytes"] = sum(len(f["source"]["raw_text"].encode()) for f in facts) + sum(
        len(c.source.raw_text.encode()) for c in compositions
    )
    resources["basis"] = [
        f"实际来源原件{resources['max_original_bytes']}字节；24快照事实，其中18为已独立签收的源格快照，原来源L3仍6事实。",
        f"源格及完整性锚点原文共{resources['max_text_bytes']} UTF-8字节；不开放额外原件或金额。",
        "沿用1MiB快照与报告上限、32状态及128动作上限；仅本次开发样例。",
    ]
    updated = DiligenceInputs.model_validate(data)
    report = analyze_diligence(updated)
    verify_diligence(report, updated)
    for case in cases:
        rule = next(
            r
            for r in report.rules
            if r.code == "R05" and r.period.end.isoformat() == case["period_end_start"][0]
        )
        signed = next(r for r in decision["labels"] if r["case_id"] == case["case_id"])
        if (rule.outcome.value == "triggered") != (
            signed["label"] != "clear"
        ) or rule.outcome.value not in ("clear", "triggered"):
            raise ValueError("现金源格快照结果与独立标签不符")
        results.append(
            {
                "case_id": case["case_id"],
                "outcome": rule.outcome.value,
                "input_sha256": updated.sha256,
                "source_mode": "reviewed_source_cell_snapshot",
                "native_fact_extraction_complete": False,
            }
        )
    return updated, report, results


def main():
    reviewed, decision, decision_sha = reviewed_cases()
    cases = [c for c in reviewed if c["case_id"].split(":")[2] == "R05"]
    BASE.mkdir(exist_ok=True)
    results = []
    for key in ("sap-2025", "sap-2024"):
        selected = [c for c in cases if c["cells"][0]["source_key"] == key]
        evidence = export_source(key, selected)
        value, report, rows = admit(key, selected, decision, decision_sha, evidence)
        out = BASE / key
        out.mkdir(exist_ok=True)
        save(out / "source-cells.json", evidence)
        save(out / "inputs.json", value.model_dump(mode="json"))
        save(out / "report.json", report.model_dump(mode="json"))
        (out / "report.md").write_bytes(render_diligence(report).markdown.encode())
        (out / "review-notes.md").write_bytes(
            (
                "本报告现金准入沿用已采纳的独立签收源格快照路径；不等于产品原生事实抽取修复。\n\n"
                + selected[0]["rounding_notice"]["exact"]
                + "\n"
            ).encode()
        )
        results.extend(rows)
    summary = {
        "results": results,
        "views": len(results),
        "clear": sum(r["outcome"] == "clear" for r in results),
        "triggered": sum(r["outcome"] == "triggered" for r in results),
        "reviewed_cell_facts": 36,
        "source_l3_writes": 0,
        "native_fact_extraction_complete": False,
        "decision_sha256": decision_sha,
        "new_gold": 0,
        "model_calls": 0,
    }
    save(BASE / "summary.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "results"}))


if __name__ == "__main__":
    main()
