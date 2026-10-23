"""只读核对四份已曝光原件及现有契约边界；不准入新的运行输入。"""
# ruff: noqa: E402

from __future__ import annotations

import argparse
import json
import re
import socket
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PACKET = ROOT / "docs/evaluation/p5/development-followup-20261023/balance-scope-v1"
REVIEW = ROOT / "docs/review/2026-10-23-p5-balance-scope-evidence"
COPY = ROOT / "docs/review/2026-10-18-p5-development-expansion/sources/amzn-2025"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from pydantic import ValidationError
from scripts.p3_public_corpus import inventory
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_assisted_direction_review import sha

from app.diligence.contracts import AnalysisPeriod, NarrativeSource, SnapshotFact
from app.diligence.inputs import DiligenceInputs, TextNumber
from app.diligence.narrative import NUMBER, NarrativeAmount
from app.ingest.html_tables import extract_tables
from app.ingest.inline_xbrl import annotate_inline_context
from app.ingest.layout import html_blocks
from app.rules.engine import InputUnavailableError, Selection

MONEY = re.compile(r"\$\s*(?P<value>\d+\.\d+)\s+billion\b")
DATES = re.compile(
    r"December (?P<d1>\d{1,2}), (?P<y1>20\d{2})"
    r"(?: and (?:(?P<m2>December) (?P<d2>\d{1,2}), )?(?P<y2>20\d{2}))?"
)


def numeric_inventory(text):
    amounts = [
        {
            "start": m.start("value"),
            "end": m.end("value"),
            "value": m["value"],
            "unit": "billion USD",
            "scale": 10**9,
            "status": "proposal_only",
        }
        for m in MONEY.finditer(text)
    ]
    date_spans = set()
    for m in DATES.finditer(text):
        date(int(m["y1"]), 12, int(m["d1"]))
        if m["y2"]:
            date(int(m["y2"]), 12, int(m["d2"] or m["d1"]))
        date_spans.update(m.span(k) for k in ("d1", "y1", "d2", "y2") if m[k])
    actual = {(m.start(), m.end()) for m in NUMBER.finditer(text)}
    if actual != date_spans | {(a["start"], a["end"]) for a in amounts}:
        raise ValueError("完整原段落有未覆盖数字，不能仅标两个客户金额")
    return {
        "financial_amounts": amounts,
        "date_tokens": [{"start": a, "end": b, "raw": text[a:b]} for a, b in sorted(date_spans)],
        "all_number_tokens": len(actual),
        "runtime_qualified": False,
    }


def census():
    for item in json.loads((REVIEW / "SHA256SUMS.json").read_bytes())["files"]:
        p = (ROOT / item["path"]).resolve()
        if not p.is_relative_to(ROOT) or sha(p.read_bytes()) != item["sha256"]:
            raise ValueError("已展示及已复核材料变化")
    specs = {s["source_id"]: s for s in json.loads((PACKET / "sources.json").read_bytes())}
    _, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    keys = ["amzn-2022", "amzn-2023", "amzn-2024", "amzn-2025"]
    if any(specs[k]["entity_key"] in protected for k in keys):
        raise ValueError("候选与未见保护主体重叠")
    component_data = json.loads((PACKET / "customer-receivables.json").read_bytes())
    paragraphs = {}
    for balance in component_data["balances"].values():
        for item in [balance, *balance["corroborating_sources"]]:
            paragraphs[item["source"]["source_id"]] = item["source"]
    rows = []
    for key in keys:
        spec = specs[key]
        path = (ROOT / spec["local_path"]).resolve()
        if not path.is_relative_to((ROOT / "backend/var").resolve()):
            raise ValueError("原件超出已曝光缓存")
        raw = path.read_bytes()
        if sha(raw) != spec["source_sha256"]:
            raise ValueError("原件摘要变化")
        html = raw.decode("utf-8")
        tables = extract_tables(html, min_rows=0, min_cols=0)
        annotate_inline_context(tables, html)
        blocks = html_blocks(html)
        expected = paragraphs[key]
        block = blocks[expected["block_ordinal"]]
        if (block.text, block.source_anchor) != (expected["text"], expected["source_anchor"]):
            raise ValueError("完整客户应收段落与本人展示不符")
        candidates, customer_rows = [], []
        for table in tables:
            for n, row in enumerate(table.grid):
                text = " ".join(v for v in row if v)
                concepts = {
                    f"{r}:{c}": v
                    for (r, c), v in table.cell_concepts.items()
                    if r == n and "receivable" in v.lower()
                }
                if re.search(r"receivables?|应收", text, re.I) or concepts:
                    record = {
                        "table_ordinal": table.ordinal,
                        "row": n,
                        "row_text": row,
                        "table_grid_sha256": sha(json_bytes(table.grid)),
                        "receivable_concepts": concepts,
                    }
                    candidates.append(record)
                    if re.search(
                        r"customer\s+receivables?|trade\s+receivables?",
                        text + " " + (table.title or ""),
                        re.I,
                    ):
                        customer_rows.append(record)
        numbers = numeric_inventory(block.text)
        rows.append(
            {
                "source_id": key,
                "file_sha256": sha(raw),
                "original_bytes": len(raw),
                "all_html_tables": len(tables),
                "receivable_candidate_rows": candidates,
                "explicit_customer_or_trade_rows": customer_rows,
                "paragraph": expected,
                "numbers": numbers,
            }
        )
    return rows


def customer_mapping(rows):
    original = json.loads((PACKET / "customer-receivables.json").read_bytes())["balances"]
    mapped = []
    for row in rows:
        text = row["paragraph"]["text"]
        dates = next(DATES.finditer(text))
        customer = re.search(
            r"customer receivables, net, were \$\s*(?P<v1>\d+\.\d+) billion "
            r"and \$\s*(?P<v2>\d+\.\d+) billion",
            text,
        )
        if customer is None or not dates["y2"]:
            raise ValueError("客户分项没有明确的两年日期及并列金额")
        for n in (1, 2):
            point = dates["y" + str(n)] + "-12-31"
            old = original[point]
            value = customer["v" + str(n)]
            if Decimal(value) != Decimal(old["reported_value"]):
                raise ValueError("客户分项重叠披露与已核对余额不一致")
            start, end = customer.span("v" + str(n))
            mapped.append(
                {
                    "source_id": row["source_id"],
                    "source_sha256": row["file_sha256"],
                    "period_end": point,
                    "value": value,
                    "scale": 10**9,
                    "number_start": start,
                    "number_end": end,
                    "year_span": dates.span("y" + str(n)),
                    "canonical_in_existing_packet": old["source"]["source_id"] == row["source_id"]
                    and old["number_start"] == start,
                    "runtime_admitted": False,
                }
            )
    return mapped


def read_existing_source(expected):
    import psycopg
    from dotenv import dotenv_values
    from psycopg.rows import dict_row
    from sqlalchemy.engine import make_url

    copied = json.loads((COPY / "copy.json").read_bytes())
    binding = json.loads((COPY / "reader-binding.json").read_bytes())
    private = (ROOT / copied["credentials_file"]).resolve()
    if not private.is_relative_to((ROOT / "backend/var/p4-reader").resolve()):
        raise ValueError("只读副本凭证路径不符")
    url = make_url(dotenv_values(private)["FINTRACE_RUNS_RETRIEVAL_DATABASE_URL"])
    if (url.host, url.port, url.database, url.username) != (
        binding["host"],
        binding["port"],
        binding["database"],
        binding["role"],
    ):
        raise ValueError("登记的只读副本身份不符")
    if (
        copied["source_document"] != "amzn-2025"
        or copied["source_sha256"] != expected["source_sha256"]
    ):
        raise ValueError("登记副本不是当前已核对原件")
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
        options="-c default_transaction_read_only=on -c statement_timeout=10000",
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        identity = conn.execute(
            "SELECT current_database() AS database,current_user AS role,"
            "current_setting('transaction_read_only') AS readonly"
        ).fetchone()
        if identity != {"database": binding["database"], "role": binding["role"], "readonly": "on"}:
            raise ValueError("实际连接不属于登记只读角色")
        document = conn.execute(
            "SELECT file_hash FROM documents WHERE doc_id=%s", (copied["doc_id"],)
        ).fetchone()
        if document != {"file_hash": copied["source_sha256"]}:
            raise ValueError("实际文档原件不符")
        block = conn.execute(
            "SELECT block_id,text,source_anchor FROM blocks WHERE doc_id=%s AND order_index=%s",
            (copied["doc_id"], expected["block_ordinal"]),
        ).fetchone()
        if not block or (block["text"], block["source_anchor"]) != (
            expected["text"],
            expected["source_anchor"],
        ):
            raise ValueError("实际完整段落不符")
        chunks = conn.execute(
            "SELECT chunk_id,text FROM chunks WHERE doc_id=%s AND chunk_type='text' "
            "AND min_block_order<=%s AND max_block_order>=%s ORDER BY chunk_id",
            (copied["doc_id"], expected["block_ordinal"], expected["block_ordinal"]),
        ).fetchall()
        matches = [c for c in chunks if block["text"] in c["text"]]
        if len(matches) != 1:
            raise ValueError("完整段落没有唯一真实切片")
        chunk = matches[0]
    source = NarrativeSource(
        doc_id=copied["doc_id"],
        file_sha256=copied["source_sha256"],
        chunk_id=chunk["chunk_id"],
        block_ids=(block["block_id"],),
        start=0,
        end=len(block["text"]),
        raw_text=block["text"],
        raw_sha256=sha(block["text"].encode()),
        source_anchor=block["source_anchor"],
    )
    return {
        "source": source.model_dump(mode="json"),
        "chunk_text": chunk["text"],
        "chunk_sha256": sha(chunk["text"].encode()),
        "quote_start_in_chunk": chunk["text"].index(block["text"]),
        "identity": identity,
        "runtime_admission": False,
    }


def contract_proof(record):
    base = DiligenceInputs.model_validate_json(
        (
            ROOT
            / "docs/review/2026-10-18-p5-development-expansion"
            / "r12-admission-v1/amzn-2025/inputs.json"
        ).read_bytes()
    )
    source = NarrativeSource.model_validate(record["source"])
    match = re.search(
        r"customer receivables, net, were \$ 34\.3 billion and \$ (?P<value>40\.4) billion",
        source.raw_text,
    )
    if match is None:
        raise ValueError("当前完整客户应收金额定位失败")
    amount = NarrativeAmount(
        fact_id=uuid5(NAMESPACE_URL, "p5-r07-proposal-only:" + source.sha256),
        entity_id=base.target.snapshot.analysis.entity_id,
        metric_code="accounts_receivable_net",
        scope="consolidated",
        period=AnalysisPeriod(kind="point_in_time", start=None, end=date(2025, 12, 31)),
        value="40.4",
        unit="billion USD",
        scale=10**9,
        source=source,
        start=match.start("value"),
        end=match.end("value"),
        annotation_actor="codex-proposal-probe",
        annotation_version="proposal-only-not-admitted",
    )
    table_payload = base.target.snapshot.facts[0].model_dump(mode="json")
    table_payload["source"] = source.model_dump(mode="json")
    try:
        SnapshotFact.model_validate(table_payload)
    except ValidationError as exc:
        source_errors = [e["type"] for e in exc.errors() if e["loc"][0] == "source"]
    else:
        raise ValueError("表格事实意外接受了段落来源")
    number = TextNumber(
        source_sha256=source.raw_sha256,
        start=amount.start,
        end=amount.end,
        kind="financial",
        fact_id=amount.fact_id,
    )
    data = base.model_dump(mode="json")
    data["narrative_amounts"].append(amount.model_dump(mode="json"))
    data["text_numbers"].append(number.model_dump(mode="json"))
    data["policy"]["qualification_hashes"].extend([amount.sha256, number.sha256])
    data["resources"]["max_facts"] += 1
    data["resources"]["max_text_bytes"] += len(source.raw_text.encode())
    data["resources"]["max_snapshot_bytes"] += len(json_bytes(data))
    try:
        DiligenceInputs.model_validate(data)
    except ValidationError as exc:
        if not any("段落金额超出冻结目标、期间或尚无核验资格" in e["msg"] for e in exc.errors()):
            raise
    else:
        raise ValueError("未经新上下文资格的时点金额意外准入")
    existing = base.narrative_amounts[0]
    if existing.fact_id not in base.facts():
        raise ValueError("已合格 R12 金额不在来源账册")
    try:
        Selection(base, existing.period, []).fact("probe", existing.metric_code, existing.period)
    except InputUnavailableError as exc:
        if exc.reason != "missing_input":
            raise
    else:
        raise ValueError("表格选择器意外选择段落金额")
    return {
        "actual_source_readonly": True,
        "table_source_rejected": bool(source_errors),
        "table_source_error_types": sorted(set(source_errors)),
        "unqualified_point_balance_rejected": True,
        "existing_qualified_r12_amount_in_ledger": True,
        "existing_qualified_r12_amount_excluded_from_table_selection": True,
        "new_runtime_amounts_admitted": 0,
        "production_changes": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with patch.object(socket.socket, "connect", side_effect=AssertionError("原件核对禁止网络")):
        rows = census()
    expected = next(r for r in rows if r["source_id"] == "amzn-2025")["paragraph"]
    source = (
        read_existing_source(expected)
        if args.build
        else json.loads((OUT / "actual-source.json").read_bytes())
    )
    proof = contract_proof(source)
    mapping = customer_mapping(rows)
    summary = {
        "originals": len(rows),
        "html_tables": sum(r["all_html_tables"] for r in rows),
        "explicit_customer_or_trade_rows": sum(
            len(r["explicit_customer_or_trade_rows"]) for r in rows
        ),
        "receivable_candidate_rows": sum(len(r["receivable_candidate_rows"]) for r in rows),
        "customer_observations": len(mapping),
        "distinct_customer_balance_dates": len({m["period_end"] for m in mapping}),
        "all_paragraph_number_tokens": sum(r["numbers"]["all_number_tokens"] for r in rows),
        "financial_number_tokens": sum(len(r["numbers"]["financial_amounts"]) for r in rows),
        "date_number_tokens": sum(len(r["numbers"]["date_tokens"]) for r in rows),
        "model_send_attempts": 0,
        "source_database_writes": 0,
        "new_runtime_admissions": 0,
    }
    for name, value in {
        "table-census.json": rows,
        "actual-source.json": source,
        "contract-proof.json": proof,
        "summary.json": summary,
        "customer-date-map.json": mapping,
    }.items():
        raw = json_bytes(value)
        if args.check:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("原件或契约证据无法重放：" + name)
        else:
            write_new(OUT / name, raw)
    sys.stdout.write(json.dumps(summary) + "\n")


if __name__ == "__main__":
    main()
