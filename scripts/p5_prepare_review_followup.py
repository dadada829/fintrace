"""补充开发来源筛查、完整披露及现金源格；不签署 gold、不修改运行快照。"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import psycopg
import pymupdf
from dotenv import dotenv_values
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from app.diligence.datasets import DatasetManifest
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p5_development_data import json_bytes, write_new

BASE = ROOT / "docs/review/2026-10-18-p5-development-expansion"
PACKET = ROOT / "docs/evaluation/p5/development-expansion-v3"
OUT = BASE / "followup-v1"
CACHE = ROOT / "backend/var/p5-development-source-research/2026-10-18"
SOURCES = (
    (
        "team-2025",
        "1650372",
        "msft-2025",
        "pdf",
        70,
        "d44246824e35dc63a5b894b1b844f06a014878e10fd850eceeced6a7e2439321",
        "https://s206.q4cdn.com/270053503/files/doc_financials/2025/ar/TEAM-2025-Annual-Report.pdf",
    ),
    (
        "otex-2025",
        "1002638",
        "msft-2025",
        "pdf",
        144,
        "851a6a22fc9ed3bc9ac1d3ff7eedab30ed86324bab06eaecfacdcc7dcbf24cf9",
        "https://s23.q4cdn.com/197378439/files/doc_financials/2025/ar/OTEX-2025-Annual-Report-Print-Version.pdf",
    ),
    (
        "w-2025",
        "1616707",
        "amzn-2025",
        "html",
        None,
        "81ce0ca69d9627328c21bb5cab1113a07344b1f2d94db878fb886bf76fed626f",
        "https://d18rn0p25nwr6d.cloudfront.net/CIK-0001616707/f1d6387f-3555-4147-8fe8-8f5d047d6a05.html",
    ),
    (
        "w-2025",
        "1616707",
        "amzn-2025",
        "pdf",
        None,
        "321ecf8df6f8d78cf9e12f9da831285c625d17eadc631ff23bf1abbb2c5b9bf7",
        "https://s24.q4cdn.com/589059658/files/doc_financials/2025/ar/2025-Annual-Report.pdf",
    ),
)


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def source_supplement() -> dict:
    _, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    if protected & {"1650372", "1002638", "1616707", "1314727"}:
        raise ValueError("新增来源与保护留出主体重合")
    documents = json.loads((PACKET / "dataset.json").read_bytes())["documents"]
    records = []
    for key, cik, target, fmt, page, expected, url in SOURCES:
        path = CACHE / f"{key}.{fmt}"
        raw = path.read_bytes()
        if sha(raw) != expected:
            raise ValueError(f"新增来源字节变化: {key}.{fmt}")
        doc_id = str(uuid5(NAMESPACE_URL, url + "#sha256=" + expected))
        documents.append(
            {
                "doc_id": doc_id,
                "file_sha256": expected,
                "family": f"SEC-{cik}-fy2025",
                "split": "dev",
                "roles": ["peer", "annotation"],
                "content_exposed": True,
                "public_source_url": url,
                "license_basis": "发行人公开年报，仅本地研究复核；不声明另有再分发许可。",
                "dependency_keys": [
                    f"SEC-{cik}-fy2025",
                    f"entity:{cik}:development-consumed",
                ],
            }
        )
        record = {
            "source_id": key,
            "doc_id": doc_id,
            "target": target,
            "source_url": url,
            "source_sha256": expected,
            "bytes": len(raw),
            "local_path": path.relative_to(ROOT).as_posix(),
            "page_one_based": page,
            "business_admitted": False,
            "qualified_runtime_snapshot": False,
            "profile_receipt": None,
            "source_filing_date_verified": False,
        }
        if key == "w-2025" and fmt == "pdf":
            record["status"] = "text_extraction_rejected_font_encoding_use_separate_html"
            records.append(record)
            continue
        if fmt == "pdf":
            with pymupdf.open(path) as pdf:
                text = pdf[page - 1].get_text(sort=True)
            if "2025" not in text or "June 30" not in text or "thousands" not in text:
                raise ValueError("报表页、期间或单位未命中")
            row = next(
                line for line in text.splitlines() if line.strip().startswith("Total revenues")
            )
            values = re.findall(r"\d[\d,]*", row)
            scale = 1000
            locator = {
                "page_one_based": page,
                "row_label": "Total revenues",
                "column": "2025",
            }
            end = "2025-06-30"
        else:
            parser = PlainText()
            parser.feed(raw.decode("utf-8"))
            text = " ".join(" ".join(parser.parts).split())
            heading = "CONSOLIDATED STATEMENTS OF OPERATIONS - USD ($)"
            start = text.index(heading)
            section = text[start : start + 1400]
            match = re.search(r"Net revenue \$ ([\d,]+) \$ ([\d,]+) \$ ([\d,]+)", section)
            if not match or "12 Months Ended" not in section or "Dec. 31, 2025" not in section:
                raise ValueError("HTML 年度报表定位失败")
            row, values = match.group(), match.groups()
            scale = 1000000
            locator = {
                "normalized_text_offset": start + match.start(),
                "heading": heading,
                "column": "Dec. 31, 2025",
            }
            end = "2025-12-31"
        revenue = Decimal(values[0].replace(",", "")) * scale
        target_snapshot = json.loads((BASE / "offline" / target / "snapshot.json").read_bytes())
        facts = [
            f
            for f in target_snapshot["snapshot"]["facts"]
            if f["metric_code"] in {"total_revenue", "net_sales"} and f["period"]["end"] == end
        ]
        if len(facts) != 1:
            raise ValueError("目标比较收入不唯一")
        fact = facts[0]
        target_revenue = Decimal(fact["value"]) * fact["scale"]
        record.update(
            {
                "status": "source_screened_comparability_pending",
                "row_excerpt": row,
                "row_sha256": sha(row.encode()),
                "locator": locator,
                "candidate_revenue_usd": str(revenue),
                "unit_scale": scale,
                "target_revenue_fact_id": fact["fact_id"],
                "target_revenue_usd": str(target_revenue),
                "target_to_candidate_revenue_ratio": str(target_revenue / revenue),
                "same_reported_fiscal_year_end": fact["period"]["end"] == end,
                "full_period_comparability_receipt": None,
                "remaining_checks": [
                    "完整期间与披露日期",
                    "规模分类政策",
                    "业务结构与成本分类",
                    "独立画像复核",
                    "合格快照摄入",
                ],
            }
        )
        records.append(record)
    dataset = DatasetManifest.model_validate({"documents": documents})
    write_new(
        OUT / "dataset-with-supplement.json",
        json_bytes(dataset.model_dump(mode="json")),
    )
    result = {
        "schema_version": "p5-peer-source-screening-v1",
        "records": records,
        "web_only_exposures": [
            {
                "source_id": "sono-2025",
                "entity_key": "1314727",
                "family": "SEC-1314727-fy2025",
                "url": "https://www.sec.gov/Archives/edgar/data/1314727/000131472725000090/sono-20250927.htm",
                "status": "web_content_seen_original_download_unavailable_http_451",
                "local_source_sha256": None,
                "business_admitted": False,
                "future_holdout_eligible": False,
            }
        ],
        "new_local_source_files": len(records),
        "new_local_report_families": 3,
        "all_local_dataset_documents": len(dataset.documents),
        "admitted_business_peers": 0,
        "private_holdout_body_read": False,
        "model_send_attempts": 0,
    }
    write_new(OUT / "peer-source-screening.json", json_bytes(result))
    return result


def source_rows() -> dict:
    public, _ = inventory()
    public = {s.document.document_id: s for s in public}
    cases = [json.loads(line) for line in (PACKET / "candidates.jsonl").read_bytes().splitlines()]
    wanted = {
        "amzn-2025": "dev:amzn-2025:R12:duration:2025-12-31",
        "orcl-2024": "dev:orcl-2024:R12:duration:2023-05-31",
    }
    narratives, cash = [], []
    for key in ("aapl-2025", "msft-2025", "amzn-2025", "orcl-2024"):
        verified_bytes(public[key])
        folder = (
            ROOT / "docs/review/2026-10-17-p4-reader-wiring/copy"
            if key == "aapl-2025"
            else BASE / "sources" / key
        )
        copied = json.loads((folder / "copy.json").read_bytes())
        binding = json.loads((folder / "reader-binding.json").read_bytes())
        private = (ROOT / copied["credentials_file"]).resolve(strict=True)
        if not private.is_relative_to((ROOT / "backend/var/p4-reader").resolve()):
            raise ValueError("副本凭证路径越界")
        url = make_url(dotenv_values(private)["FINTRACE_RUNS_RETRIEVAL_DATABASE_URL"]).set(
            drivername="postgresql"
        )
        with psycopg.connect(
            url.render_as_string(hide_password=False),
            row_factory=dict_row,
            connect_timeout=5,
            options="-c default_transaction_read_only=on -c statement_timeout=10000",
        ) as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            identity = conn.execute(
                "SELECT current_database() AS db,current_user AS role,"
                "current_setting('transaction_read_only') AS readonly"
            ).fetchone()
            if identity != {
                "db": binding["database"],
                "role": binding["role"],
                "readonly": "on",
            }:
                raise ValueError("只读副本身份不符")
            if key in wanted:
                case = next(c for c in cases if c["case_id"] == wanted[key])
                ref = case["narrative_candidates"][0]
                row = conn.execute(
                    "SELECT text,source_anchor FROM blocks WHERE block_id=%s AND doc_id=%s",
                    (ref["block_id"], copied["doc_id"]),
                ).fetchone()
                if (
                    row is None
                    or sha(row["text"].encode()) != ref["block_sha256"]
                    or row["source_anchor"] != ref["source_anchor"]
                ):
                    raise ValueError("完整披露与既有原文摘要不一致")
                narratives.append(
                    {
                        "case_id": case["case_id"],
                        "source_id": key,
                        "source_url": case["source_url"],
                        "file_sha256": case["source_sha256"],
                        "period": case["period"],
                        **ref,
                        "full_block_text": row["text"],
                        "reviewed_triggered": None,
                        "review_reason": None,
                    }
                )
            if key == "orcl-2024":
                continue
            rows = conn.execute(
                "SELECT t.ordinal,t.table_id,t.title,t.unit,t.scale,t.currency,"
                "c.cell_id,c.row_idx,c.col_idx,c.header_path,c.raw_text,c.value_num "
                "FROM tables t JOIN table_cells c ON c.table_id=t.table_id "
                "WHERE t.doc_id=%s AND t.statement_kind='cash_flow' "
                "ORDER BY t.ordinal,c.row_idx,c.col_idx",
                (copied["doc_id"],),
            ).fetchall()
            groups = {}
            for row in rows:
                groups.setdefault((row["ordinal"], row["row_idx"]), []).append(row)
            selected = []
            for group in groups.values():
                label = " ".join(r["raw_text"] or "" for r in group if r["value_num"] is None)
                if re.search(r"cash|exchange|restricted", label, re.I):
                    selected.append(
                        {
                            "label": label,
                            "cells": [
                                dict(r, raw_sha256=sha((r["raw_text"] or "").encode()))
                                for r in group
                            ],
                        }
                    )
            cash.append(
                {
                    "source_id": key,
                    "file_sha256": public[key].document.source_sha256,
                    "source_url": public[key].document.source_url,
                    "rows": selected,
                    "status": "source_cells_only_not_admitted_snapshot_facts",
                    "review_receipt": None,
                }
            )
    # PostgreSQL UUID/Decimal 转字符串保真，不将源格视为已核验业务事实。
    for name, value in (
        ("r12-full-evidence.json", narratives),
        ("cash-source-rows.json", cash),
    ):
        write_new(
            OUT / name,
            (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode(),
        )
    return {
        "full_disclosures": len(narratives),
        "cash_documents": len(cash),
        "cash_candidate_rows": sum(len(c["rows"]) for c in cash),
    }


def main():
    source = source_supplement()
    rows = source_rows()
    summary = {
        "new_local_source_files": source["new_local_source_files"],
        "all_local_dataset_documents": source["all_local_dataset_documents"],
        **rows,
        "reviewed_gold": 0,
        "admitted_business_peers": 0,
        "model_send_attempts": 0,
    }
    summary["files"] = {
        name: sha((OUT / name).read_bytes())
        for name in (
            "cash-source-rows.json",
            "dataset-with-supplement.json",
            "peer-source-screening.json",
            "r12-full-evidence.json",
        )
    }
    write_new(OUT / "verification.json", json_bytes(summary))
    print(json.dumps({k: v for k, v in summary.items() if k != "files"}))


if __name__ == "__main__":
    main()
