"""固定S／RBRK成本原文及期间边界，研究派生不替换R10合并原值。"""

from __future__ import annotations

import hashlib
import json
import re
from decimal import ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "docs/review/2026-10-29-p5-r10-remaining-cost-evidence"
SOURCES = {
    "S": (
        "backend/var/p5-r10-admission-research-20261024/s-annual-pdf.pdf",
        "ad9d8eafff76c863aab4c836befbdc0d99a02a0644b701f644fd3362c15d30f9",
        [70, 72, 93, 94, 117],
    ),
    "RBRK": (
        "backend/var/p5-r10-source-completion-20261024/rbrk-annual.pdf",
        "cbe9c44544d65c84119d1dca27041c00672f45f84333a8addd4df3cdf2935bc3",
        [68, 69, 72, 73, 78, 91],
    ),
}


def build():
    pages = {}
    for ticker, (relative, digest, selected) in SOURCES.items():
        path = ROOT / relative
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("原财务PDF摘要不符")
        with pymupdf.open(path) as document:
            for page_no in selected:
                page = document[page_no - 1]
                text = page.get_text()
                pages[f"{ticker}:{page_no}"] = {
                    "ticker": ticker,
                    "file_sha256": digest,
                    "pdf_page": page_no,
                    "page_text_sha256": hashlib.sha256(text.encode()).hexdigest(),
                    "text": text,
                }
    inventory = pages["S:70"]["text"]
    if not re.search(r"Inventory write-offs due to restructuring\s+—\s+—\s+720", inventory):
        raise ValueError("S历史库存行与当前年度位置不符")
    if not all(
        token in pages["S:72"]["text"] for token in ("inventory-related costs", "third-party cloud")
    ):
        raise ValueError("S当前成本边界原文缺失")
    cost = pages["RBRK:73"]["text"]
    revenue = pages["RBRK:72"]["text"]
    if not all(t in cost for t in ("229,741", "32,136", "261,877", "2026", "2025")):
        raise ValueError("RBRK当前GAAP成本行不符")
    if not all(t in revenue for t in ("1,263,927", "52,264", "1,316,191")):
        raise ValueError("RBRK当前收入行不符")
    with localcontext() as context:
        context.prec = 40
        cost_weight = Decimal("32136") / Decimal("261877") * 100
        revenue_weight = Decimal("52264") / Decimal("1316191") * 100
        derived = {
            "other_cost_share_percent": str(
                cost_weight.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            ),
            "other_revenue_share_percent": str(
                revenue_weight.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            ),
            "cost_inputs_usd_thousand": {
                "subscription": "229741",
                "other": "32136",
                "total": "261877",
            },
            "revenue_inputs_usd_thousand": {
                "subscription": "1263927",
                "other": "52264",
                "total": "1316191",
            },
            "cost_witness": "RBRK:73",
            "revenue_witness": "RBRK:72",
            "scope": "research_only_not_runtime_financial_fact_replacement",
        }
    if Decimal("229741") + Decimal("32136") != Decimal("261877"):
        raise ValueError("成本分项未勾稽")
    if Decimal("1263927") + Decimal("52264") != Decimal("1316191"):
        raise ValueError("收入分项未勾稽")
    summary = {
        "source_pdfs": len(SOURCES),
        "frozen_page_witnesses": len(pages),
        "S_fy2026_inventory_cost_amount": None,
        "S_historical_inventory_writeoff_fiscal_year": "FY2024",
        "S_historical_inventory_writeoff_usd_thousand": "720",
        "RBRK_material_rights_allocated_cost": None,
        "RBRK_common_saas_profile_approved": False,
        "native_facts_written": 0,
        "new_gold": 0,
        "new_profile_receipts": 0,
        "model_calls": 0,
    }
    BASE.mkdir(exist_ok=True)
    for name, value in (
        ("page-witnesses.json", pages),
        ("cost-weight-diagnostics.json", derived),
        ("summary.json", summary),
    ):
        raw = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        path = BASE / name
        if path.exists() and path.read_text(encoding="utf-8") != raw:
            raise ValueError("成本研究证据变化")
        path.write_text(raw, encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    print(json.dumps(derived, ensure_ascii=False))


if __name__ == "__main__":
    build()
