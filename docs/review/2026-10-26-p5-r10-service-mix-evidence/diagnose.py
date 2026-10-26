"""从既有完整年报主表计算服务组合差额；仅生成诊断，不登记或调整事实。"""
# ruff: noqa: T201

import hashlib
import json
import re
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

import pymupdf

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
PRIVATE = ROOT / "backend/var/p5-r10-service-mix-20261026"
SOURCES = {
    "OKTA": (
        "backend/var/p5-r10-admission-research-20261024/okta-annual-issuer.pdf",
        153,
        "million",
        1000000,
    ),
    "CRWD": ("backend/var/p5-r10-comparability-20261025/crwd-annual-sec.pdf", 85, "thousand", 1000),
}
METRICS = (
    "subscription_revenue",
    "service_revenue",
    "total_revenue",
    "subscription_cost",
    "service_cost",
    "cost_of_revenue",
    "gross_profit",
)


def load(path):
    return json.loads(path.read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("冻结成本诊断变化：" + path.name)
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def extract(ticker):
    relative, number, unit, scale = SOURCES[ticker]
    snapshot_path = (
        ROOT
        / f"docs/review/2026-10-25-p5-r10-peer-admission-evidence/artifacts/{ticker}/snapshot.json"
    )
    snapshot = load(snapshot_path)["snapshot"]
    expected = snapshot["analysis"]["documents"][0]["file_sha256"]
    raw = (ROOT / relative).read_bytes()
    if sha(raw) != expected:
        raise ValueError("既有原件摘要变化")
    with pymupdf.open(ROOT / relative) as document:
        page = document[number - 1]
        text = page.get_text()
        if "CONSOLIDATED STATEMENTS OF OPERATIONS" not in text.upper() or not re.search(
            r"2026\s+2025\s+2024", text
        ):
            raise ValueError("主表或年度表头不符")
        PRIVATE.mkdir(parents=True, exist_ok=True)
        text_path = PRIVATE / f"{ticker.lower()}-statement.txt"
        if not text_path.exists():
            text_path.write_text(text, encoding="utf-8", newline="\n")
        lines = {}
        for word in page.get_text("words"):
            lines.setdefault(round(word[1], 3), []).append(word)
        rows = []
        wanted = {
            "Subscription",
            "Professional services",
            "Professional services and other",
            "Total revenue",
            "Total cost of revenue",
            "Gross profit",
        }
        for _, words in sorted(lines.items()):
            words.sort(key=lambda w: w[0])
            label = " ".join(w[4] for w in words if w[0] < 300)
            if label not in wanted:
                continue
            cells = [w for w in words if w[0] > 350 and re.fullmatch(r"\d[\d,]*", w[4])]
            if len(cells) != 3:
                raise ValueError("年度源行不是三列")
            rows.append(
                {
                    "label": label,
                    "year": "2026",
                    "raw_text": cells[0][4],
                    "value": str(Decimal(cells[0][4].replace(",", ""))),
                    "bbox": [str(v) for v in cells[0][:4]],
                    "all_year_values": [w[4] for w in cells],
                }
            )
        if len(rows) != 7 or [r["label"] for r in rows] != [
            "Subscription",
            "Professional services and other" if ticker == "OKTA" else "Professional services",
            "Total revenue",
            "Subscription",
            "Professional services and other" if ticker == "OKTA" else "Professional services",
            "Total cost of revenue",
            "Gross profit",
        ]:
            raise ValueError("收入／成本主表行次序不符")
    values = dict(zip(METRICS, rows, strict=True))
    for metric in ("total_revenue", "cost_of_revenue", "gross_profit"):
        facts = [f for f in snapshot["facts"] if f["metric_code"] == metric]
        if (
            len(facts) != 1
            or Decimal(facts[0]["value"]) != Decimal(values[metric]["value"])
            or facts[0]["scale"] != scale
        ):
            raise ValueError("合并金额与已验收快照不符")
    return {
        "ticker": ticker,
        "source_path": relative,
        "source_sha256": expected,
        "snapshot_path": snapshot_path.relative_to(ROOT).as_posix(),
        "snapshot_file_sha256": sha(snapshot_path.read_bytes()),
        "page": number,
        "page_text_sha256": sha(text.encode()),
        "unit": unit,
        "scale": scale,
        "currency": "USD",
        "scope": "consolidated",
        "period": {"start": "2025-02-01", "end": "2026-01-31"},
        "cells": values,
    }


def calculate(source):
    values = {k: Decimal(v["value"]) for k, v in source["cells"].items()}
    f = {k: Fraction(v) for k, v in values.items()}
    if (
        values["total_revenue"] <= 0
        or values["subscription_revenue"] <= 0
        or values["service_revenue"] <= 0
    ):
        raise ValueError("非正分母")
    residuals = (
        f["subscription_revenue"] + f["service_revenue"] - f["total_revenue"],
        f["subscription_cost"] + f["service_cost"] - f["cost_of_revenue"],
        f["total_revenue"] - f["cost_of_revenue"] - f["gross_profit"],
    )
    if any(residuals):
        raise ValueError("分项与合并金额不守恒")
    subscription = (f["subscription_revenue"] - f["subscription_cost"]) / f["subscription_revenue"]
    service = (f["service_revenue"] - f["service_cost"]) / f["service_revenue"]
    total = f["gross_profit"] / f["total_revenue"]
    service_share = f["service_revenue"] / f["total_revenue"]
    difference = total - subscription
    if total != (1 - service_share) * subscription + service_share * service:
        raise ValueError("组合恒等式不成立")
    ratios = {
        "service_revenue_share": service_share,
        "consolidated_margin": total,
        "subscription_margin": subscription,
        "service_margin": service,
        "consolidated_minus_subscription_margin": difference,
    }

    def percentage(value):
        with localcontext() as context:
            context.prec = 28
            return str(
                (Decimal(value.numerator) * 100 / Decimal(value.denominator)).quantize(
                    Decimal("0.0001")
                )
            )

    return {
        "ticker": source["ticker"],
        "ratios": {
            k: {"fraction": str(v), "percent_or_percentage_points": percentage(v)}
            for k, v in ratios.items()
        },
        "service_gross_profit_original_unit": str(f["service_revenue"] - f["service_cost"]),
        "reconciliation_residuals": [str(v) for v in residuals],
        "diagnostic_only": True,
        "replacement_fact_created": False,
        "business_peer_admitted": False,
        "economic_group_verified": False,
        "new_human_approval": False,
    }


if __name__ == "__main__":
    sources = [extract(ticker) for ticker in SOURCES]
    results = [calculate(source) for source in sources]
    save(BASE / "source-cells.json", sources)
    save(BASE / "diagnostics.json", results)
    print(json.dumps(results, ensure_ascii=False))
