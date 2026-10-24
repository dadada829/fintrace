"""离线复核 R10 来源研究、规模敏感性与曝光后继；不签发同业资格。"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import runpy
import socket
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

import pymupdf

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIOR = BASE.parent / "2026-10-24-p5-r10-peer-source-followup"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_public_corpus import inventory  # noqa: E402

from app.diligence.datasets import DatasetManifest  # noqa: E402

PDF_CASES = (
    {
        "source_id": "s-annual-pdf",
        "ticker": "S",
        "pages": 148,
        "statement_page": 87,
        "printed_page": "85",
        "labels": ("Revenue", "Cost of revenue", "Gross profit"),
        "scale": 1000,
        "unit_text": "in thousands, except share and per share data",
        "context_pages": (67, 71, 72, 91, 93, 94),
        "context_anchors": (
            "Our fiscal year ends on January 31",
            "The consolidated financial statements include the accounts of SentinelOne",
            "Our reporting currency and the functional currency",
            "Cost of revenue consists primarily",
            "inventory-related costs",
        ),
    },
    {
        "source_id": "okta-annual-issuer",
        "ticker": "OKTA",
        "pages": 191,
        "statement_page": 153,
        "printed_page": "66",
        "labels": ("Total revenue", "Total cost of revenue", "Gross profit"),
        "scale": 1_000_000,
        "unit_text": "dollars in millions, shares in thousands, except per share data",
        "context_pages": (92, 135, 136, 149, 158),
        "context_anchors": (
            "The Company’s fiscal year ends on January 31",
            "accounting principles generally accepted in the United States",
            "translated into U.S. dollars",
            "Cost of Subscription. Cost of subscription primarily consists",
            "Cost of Professional Services and Other",
        ),
    },
)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decimal(value):
    with localcontext() as context:
        context.prec = 28
        return str(Decimal(value.numerator) / Decimal(value.denominator))


def build():
    # 重新核对既有源格和目标快照，不能仅信任手填的规模比。
    previous = runpy.run_path(str(PRIOR / "verify.py"))["build"]()
    for name, raw in previous.items():
        if raw != (PRIOR / name).read_bytes():
            raise ValueError("既有来源补证已漂移")
    old_cases = json.loads(previous["cases.json"])
    intent = json.loads((BASE / "cohort-intent.json").read_bytes())
    if intent["candidate_tickers"] != ["CRWD", "S", "OKTA", "RBRK"]:
        raise ValueError("事前候选名单变化")
    _, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    sources = json.loads((BASE / "sources.json").read_bytes())
    web = json.loads((BASE / "web-exposure.json").read_bytes())
    if protected.intersection(s["entity_key"] for s in sources + web):
        raise ValueError("来源与保护主体重叠，禁止读取")
    raw_sources = {}
    for source in sources:
        path = (ROOT / source["local_path"]).resolve(strict=True)
        if not path.is_relative_to((ROOT / "backend/var").resolve()):
            raise ValueError("来源路径越界")
        raw = path.read_bytes()
        if sha(raw) != source["sha256"] or len(raw) != source["bytes"]:
            raise ValueError("来源摘要/字节变化")
        raw_sources[source["source_id"]] = raw
    for key, metadata in (
        ("s-annual-pdf", "s-ir"),
        ("s-annual-issuer", "s-ir"),
        ("okta-annual-issuer", "okta-ir"),
    ):
        url = next(s["url"] for s in sources if s["source_id"] == key)
        if url.removeprefix("https:").encode() not in raw_sources[metadata]:
            raise ValueError("原件链接不在发行人入口内")
    cases = []
    for spec in PDF_CASES:
        raw = raw_sources[spec["source_id"]]
        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            if len(doc) != spec["pages"]:
                raise ValueError("PDF 页数变化")
            page = doc[spec["statement_page"] - 1]
            text = " ".join(page.get_text().split())
            if (
                "CONSOLIDATED STATEMENTS OF OPERATIONS" not in text
                or "Year Ended January 31, 2026 2025 2024" not in text
                or spec["unit_text"] not in text
                or not text.endswith(spec["printed_page"])
            ):
                raise ValueError("主表/年度列/量级/印刷页码不符")
            cells = []
            for metric, label in zip(
                ("total_revenue", "cost_of_revenue", "gross_profit"), spec["labels"], strict=True
            ):
                matches = re.findall(
                    re.escape(label) + r"\s+\$?\s*([\d,]+)\s+\$?\s*([\d,]+)\s+\$?\s*([\d,]+)",
                    text,
                )
                if len(matches) != 1:
                    raise ValueError("年度源行缺失或多义")
                value = matches[0][0]
                words = [w for w in page.get_text("words") if w[4].strip() == value]
                if len(words) != 1:
                    raise ValueError("当前年度数字坐标多义")
                cells.append(
                    {
                        "metric": metric,
                        "label": label,
                        "current_display_value": value.replace(",", ""),
                        "annual_columns": list(matches[0]),
                        "scale": spec["scale"],
                        "bbox": list(words[0][:4]),
                    }
                )
            values = [Fraction(c["current_display_value"]) for c in cells]
            if values[0] <= 0 or values[0] - values[1] != values[2]:
                raise ValueError("收入减成本不等于毛利")
            contexts = {n: " ".join(doc[n - 1].get_text().split()) for n in spec["context_pages"]}
            joined = " ".join(contexts.values())
            for anchor in spec["context_anchors"]:
                if anchor not in joined:
                    raise ValueError(f"完整上下文锚点变化：{anchor}")
            cases.append(
                {
                    "ticker": spec["ticker"],
                    "source_id": spec["source_id"],
                    "source_sha256": sha(raw),
                    "pdf_page": spec["statement_page"],
                    "printed_page": spec["printed_page"],
                    "page_text_sha256": sha(text.encode()),
                    "source_cells": cells,
                    "gross_margin_fraction": str(values[2] / values[0]),
                    "gross_margin_decimal": decimal(values[2] / values[0]),
                    "context_page_text_sha256": {
                        str(n): sha(t.encode()) for n, t in contexts.items()
                    },
                    "context_anchors": list(spec["context_anchors"]),
                    "period_candidate": intent["requested_period"],
                    "period_basis": (
                        "年末日附注及主表完整年度标题；本批未取得 inline XBRL "
                        "完整起止上下文，尚未签发期间资格。"
                    ),
                    "profile_review_receipt": None,
                    "business_peer_admitted": False,
                    "rule_gold": None,
                }
            )
    sensitivity = []
    target_specs = json.loads((PRIOR / "targets.json").read_bytes())
    for case in old_cases:
        target = next(t for t in target_specs if t["source_id"] == case["target"])
        artifact = json.loads((ROOT / target["snapshot_path"]).read_bytes())
        facts = [
            f
            for f in artifact["snapshot"]["facts"]
            if f["metric_code"] in {"total_revenue", "net_sales"} and f["period"] == case["period"]
        ]
        if len(facts) != 1:
            raise ValueError("目标收入不唯一")
        fact = facts[0]
        candidate = case["gaap_source_cells"][0]
        a = Fraction(fact["value"]) * fact["scale"]
        b = Fraction(candidate["display_value"]) * candidate["scale"]
        ratio = max(a, b) / min(a, b)
        sensitivity.append(
            {
                "target": case["target"],
                "candidate": case["source_id"],
                "target_revenue_usd": str(a),
                "candidate_revenue_usd": str(b),
                "larger_to_smaller_fraction": str(ratio),
                "larger_to_smaller_decimal": decimal(ratio),
                "diagnostic_max_ratio_pass": {str(n): ratio <= n for n in (2, 3, 5, 10)},
                "policy_adopted": False,
            }
        )
    dataset = json.loads(previous["dataset-with-peer-followup.json"])
    for source in sources:
        if source["kind"] == "metadata":
            continue
        dataset["documents"].append(
            {
                "doc_id": str(uuid5(NAMESPACE_URL, source["url"] + "#sha256=" + source["sha256"])),
                "file_sha256": source["sha256"],
                "family": source["family"],
                "split": "dev",
                "roles": ["peer", "annotation"],
                "content_exposed": True,
                "public_source_url": source["url"],
                "license_basis": "发行人公开材料，仅本地研究；peer 是用途，不代表已准入。",
                "dependency_keys": [
                    source["family"],
                    f"entity:{source['entity_key']}:development-consumed",
                ],
            }
        )
    manifest = DatasetManifest.model_validate(dataset)
    families = {d.family for d in manifest.documents}
    summary = {
        "frozen_candidates": len(intent["candidate_tickers"]),
        "new_full_annual_files": sum(s["kind"] == "annual" for s in sources),
        "new_supplemental_xbrl_files": sum(s["kind"] == "xbrl_display" for s in sources),
        "new_metadata_files": sum(s["kind"] == "metadata" for s in sources),
        "pdf_source_cells_verified": sum(len(c["source_cells"]) for c in cases),
        "gaap_equations_verified": len(cases),
        "old_pair_size_diagnostics": sum(len(c["diagnostic_max_ratio_pass"]) for c in sensitivity),
        "old_pair_size_diagnostics_passed": sum(
            sum(c["diagnostic_max_ratio_pass"].values()) for c in sensitivity
        ),
        "consumed_files_with_original_hash": len(manifest.documents),
        "report_families_with_original_hash": len(families),
        "additional_web_only_exposed_families": len({w["family"] for w in web} - families),
        "total_exposed_families": len(families | {w["family"] for w in web}),
        "business_peers_admitted": 0,
        "new_gold": 0,
        "cumulative_development_gold": json.loads(previous["summary.json"])[
            "cumulative_development_gold"
        ],
        "database_writes": 0,
        "model_send_attempts": 0,
        "protected_overlap": 0,
        "financial_policy_changed": False,
    }
    bindings = {
        "pymupdf_version": pymupdf.VersionBind,
        "input_sha256": {
            p.name: sha(p.read_bytes())
            for p in (
                BASE / "cohort-intent.json",
                BASE / "sources.json",
                BASE / "web-exposure.json",
                BASE / "acquisition.json",
                BASE / "verify.py",
            )
        },
        "prior_cases_sha256": sha(previous["cases.json"]),
    }
    return {
        name: encoded(value)
        for name, value in {
            "cases.json": cases,
            "size-sensitivity.json": sensitivity,
            "dataset-with-research.json": manifest.model_dump(mode="json"),
            "summary.json": summary,
            "bindings.json": bindings,
        }.items()
    }


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线复核禁止网络")):
        result = build()
    for name, raw in result.items():
        if args.write:
            (BASE / name).write_bytes(raw)
        elif (BASE / name).read_bytes() != raw:
            raise ValueError(f"研究证据漂移：{name}")
    sys.stdout.write(result["summary.json"].decode())


if __name__ == "__main__":
    main()
