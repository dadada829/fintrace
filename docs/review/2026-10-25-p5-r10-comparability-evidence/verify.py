"""离线重放四案原文映射、主表算式、两案 SEC 期间及曝光后继。"""

from __future__ import annotations

import argparse
import json
import re
import runpy
import socket
import sys
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

import pymupdf

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIOR = BASE.parent / "2026-10-24-p5-r10-source-completion"
RESEARCH = BASE.parent / "2026-10-24-p5-r10-peer-admission-research"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.datasets import DatasetManifest  # noqa: E402

probe = runpy.run_path(str(BASE / "probe_native.py"))
sha, encoded, read_source = probe["sha"], probe["encoded"], probe["read_source"]
CIKS = {"CRWD": "1535527", "S": "1583708", "OKTA": "1660134", "RBRK": "1943896"}
PAGE_COUNTS = {"CRWD": 136, "S": 148, "OKTA": 191, "RBRK": 127}
ACCESSIONS = {"CRWD": "0001535527-26-000010", "OKTA": "0001660134-26-000020"}
CUTOFF = date(2026, 10, 18)
PERIOD = {"start": "2025-02-01", "end": "2026-01-31"}


def ratio(value):
    with localcontext() as ctx:
        ctx.prec = 28
        decimal = Decimal(value.numerator) / Decimal(value.denominator)
    return {"fraction": str(value), "decimal28": str(decimal)}


def row_values(text, label):
    matches = re.findall(
        r"(?<!\w)" + re.escape(label) + r"\s+\$?\s*([\d,]+)\s+\$?\s*([\d,]+)\s+\$?\s*([\d,]+)",
        text,
    )
    if len(matches) != 1:
        raise ValueError(f"源行缺失或多义：{label}")
    return [int(v.replace(",", "")) for v in matches[0]]


def financial_case(source, doc):
    page = doc[source["statement_page"] - 1]
    text = " ".join(page.get_text().split())
    if (
        "statements of operations" not in text.lower()
        or "Year Ended January 31, 2026 2025 2024" not in text
        or ("in millions" if source["statement_scale"] == 1_000_000 else "in thousands") not in text
    ):
        raise ValueError("主表标题、年度列或量级漂移")
    revenue_section, cost_section = text.split("Cost of revenue", 1)
    metrics = {}
    for key, label, section in (
        (
            "total_revenue",
            "Revenue" if source["ticker"] == "S" else "Total revenue",
            revenue_section,
        ),
        (
            "cost_of_revenue",
            "Cost of revenue" if source["ticker"] == "S" else "Total cost of revenue",
            text,
        ),
        ("gross_profit", "Gross profit", text),
    ):
        values = row_values(section, label)
        words = [w for w in page.get_text("words") if w[4] == f"{values[0]:,}"]
        if len(words) != 1:
            raise ValueError("源金额位置不唯一")
        metrics[key] = {
            "label": label,
            "annual_columns": values,
            "current_value": values[0],
            "bbox": list(words[0][:4]),
        }
    rev, cost, gross = (
        metrics[k]["current_value"] for k in ("total_revenue", "cost_of_revenue", "gross_profit")
    )
    if any(
        r - c != g
        for r, c, g in zip(
            metrics["total_revenue"]["annual_columns"],
            metrics["cost_of_revenue"]["annual_columns"],
            metrics["gross_profit"]["annual_columns"],
            strict=True,
        )
    ):
        raise ValueError("三年度收入/成本/毛利算式不成立")
    result = {
        "ticker": source["ticker"],
        "source_sha256": source["sha256"],
        "pdf_page": source["statement_page"],
        "printed_page": page.get_text().split()[-1],
        "scale": source["statement_scale"],
        "page_text_sha256": sha(text.encode()),
        "metrics": metrics,
        "gross_margin": ratio(Fraction(gross, rev)),
        "production_input": False,
    }
    if source["ticker"] != "S":
        other = {
            "RBRK": "Other",
            "OKTA": "Professional services and other",
            "CRWD": "Professional services",
        }[source["ticker"]]
        components = {}
        for key, label in (("subscription", "Subscription"), ("other", other)):
            revenues = row_values(revenue_section, label)
            costs = row_values(cost_section, label)
            components[key] = {"label": label, "revenue_columns": revenues, "cost_columns": costs}
        if any(
            sum(components[k][f"{kind}_columns"][i] for k in components)
            != metrics[metric]["annual_columns"][i]
            for kind, metric in (("revenue", "total_revenue"), ("cost", "cost_of_revenue"))
            for i in range(3)
        ):
            raise ValueError("三年度组合与主表合计不一致")
        subrev = components["subscription"]["revenue_columns"][0]
        subcost = components["subscription"]["cost_columns"][0]
        otherrev = components["other"]["revenue_columns"][0]
        othercost = components["other"]["cost_columns"][0]
        result["components"] = components
        result["mix_diagnostics"] = {
            "other_revenue_share_pct": ratio(Fraction(otherrev * 100, rev)),
            "other_cost_share_pct": ratio(Fraction(othercost * 100, cost)),
            "subscription_margin_pct": ratio(Fraction((subrev - subcost) * 100, subrev)),
            "other_margin_pct": ratio(Fraction((otherrev - othercost) * 100, otherrev)),
            "consolidated_minus_subscription_margin_pp": ratio(
                (Fraction(gross, rev) - Fraction(subrev - subcost, subrev)) * 100
            ),
            "not_a_policy_or_adjusted_fact": True,
        }
    if source["ticker"] == "RBRK":
        note = " ".join(doc[71].get_text().split())
        match = re.search(
            r"Subscription Credits accounted for approximately \$([\d.]+) million", note
        )
        if match is None:
            raise ValueError("重大权利非经常收入披露缺失")
        amount_usd = Decimal(match[1]) * 1_000_000
        result["material_rights"] = {
            "pdf_page": 72,
            "approximate_usd": str(amount_usd),
            "approximate_share_of_revenue_pct": ratio(
                Fraction(amount_usd) / (rev * source["statement_scale"]) * 100
            ),
            "associated_cost": None,
            "adjusted_gross_margin": None,
        }
    return result


def structured_case(ticker, annual, sources, financial):
    def source(kind):
        return next(s for s in sources if s["ticker"] == ticker and s["kind"] == kind)

    metadata_source, facts_source = source("metadata"), source("xbrl_api")
    metadata = json.loads(read_source(metadata_source))
    data = json.loads(read_source(facts_source))
    if str(metadata["cik"]).lstrip("0") != CIKS[ticker] or str(data["cik"]) != CIKS[ticker]:
        raise ValueError("SEC API 主体不一致")
    recent = metadata["filings"]["recent"]
    rows = [dict(zip(recent, values, strict=True)) for values in zip(*recent.values(), strict=True)]
    accession = ACCESSIONS[ticker]
    filing = [
        r
        for r in rows
        if r["accessionNumber"] == accession
        and r["form"] == "10-K"
        and r["reportDate"] == PERIOD["end"]
    ]
    if len(filing) != 1 or date.fromisoformat(filing[0]["filingDate"]) > CUTOFF:
        raise ValueError("申报日期、类型或报告期未满足截止")
    annual_filing = None
    if ticker == "CRWD":
        entries = [
            r
            for r in rows
            if r["form"] == "ARS"
            and r["reportDate"] == PERIOD["end"]
            and annual["url"]
            == (
                f"https://www.sec.gov/Archives/edgar/data/{CIKS[ticker]}/"
                f"{r['accessionNumber'].replace('-', '')}/{r['primaryDocument']}"
            )
        ]
        if len(entries) != 1 or date.fromisoformat(entries[0]["filingDate"]) > CUTOFF:
            raise ValueError("本批 PDF 必须绑定实际 ARS 申报，不冒称原始 10-K 字节")
        annual_filing = {
            k: entries[0][k] for k in ("accessionNumber", "filingDate", "form", "primaryDocument")
        }
    tags = (
        "RevenueFromContractWithCustomerIncludingAssessedTax"
        if ticker == "CRWD"
        else "RevenueFromContractWithCustomerExcludingAssessedTax",
        "CostOfGoodsAndServicesSold",
        "GrossProfit",
    )
    matches = []
    for metric, tag in zip(("total_revenue", "cost_of_revenue", "gross_profit"), tags, strict=True):
        concept = data["facts"]["us-gaap"][tag]
        # 不使用 frame/fy 推断财年，也不使用其他申报的较新重列金额。
        facts = [
            f
            for f in concept["units"].get("USD", [])
            if f.get("accn") == accession
            and f.get("start") == PERIOD["start"]
            and f.get("end") == PERIOD["end"]
        ]
        expected = financial["metrics"][metric]["current_value"] * financial["scale"]
        if not facts or any(
            f["val"] != expected
            or f["form"] != "10-K"
            or f["fp"] != "FY"
            or f["filed"] != filing[0]["filingDate"]
            or date.fromisoformat(f["filed"]) > CUTOFF
            for f in facts
        ):
            raise ValueError("API 同一合并年度概念与 PDF 不符，或申报绑定不合格")
        matches.append(
            {
                "metric": metric,
                "taxonomy": "us-gaap",
                "tag": tag,
                "label": concept["label"],
                "occurrences": facts,
            }
        )
    return {
        "ticker": ticker,
        "period": PERIOD,
        "period_days": (
            date.fromisoformat(PERIOD["end"]) - date.fromisoformat(PERIOD["start"])
        ).days
        + 1,
        "accession": accession,
        "filing_date": filing[0]["filingDate"],
        "pdf_ars_filing": annual_filing,
        "metadata_sha256": metadata_source["sha256"],
        "companyfacts_sha256": facts_source["sha256"],
        "pdf_sha256": annual["sha256"],
        "numeric_matches": matches,
        "same_issuer_same_fiscal_year_confirmation_only": True,
        "pdf_is_original_10k_filing_bytes": False,
        "ars_and_10k_accessions_are_distinct": ticker == "CRWD",
        "independent_official_crosscheck": False,
        "api_has_context_ids": False,
        "api_snapshot_obtained_after_cutoff": True,
        "tax_tag_difference_unresolved": ticker == "CRWD",
        "production_input": False,
    }


def build():
    annuals = json.loads((BASE / "sources.json").read_bytes())
    structured = json.loads((BASE / "structured-sources.json").read_bytes())
    intent = json.loads((RESEARCH / "cohort-intent.json").read_bytes())
    if (
        {s["ticker"]: s["entity_key"] for s in annuals} != CIKS
        or len(annuals) != 4
        or set(intent["candidate_tickers"]) != set(CIKS)
        or intent["cutoff"] != CUTOFF.isoformat()
    ):
        raise ValueError("固定候选、主体或截止变化")
    original_sources = json.loads((RESEARCH / "sources.json").read_bytes()) + json.loads(
        (PRIOR / "sources.json").read_bytes()
    )
    for s in annuals:
        if s["ticker"] == "CRWD":
            continue
        old = next(o for o in original_sources if o["source_id"] == s["source_id"])
        if any(old[k] != s[k] for k in ("url", "local_path", "bytes", "sha256", "entity_key")):
            raise ValueError("既有原件绑定变化")
    docs = {}
    try:
        for source in annuals:
            d = pymupdf.open(stream=read_source(source), filetype="pdf")
            docs[source["ticker"]] = d
            if len(d) != PAGE_COUNTS[source["ticker"]]:
                raise ValueError("完整原件页数变化")
        financials = {s["ticker"]: financial_case(s, docs[s["ticker"]]) for s in annuals}
        mapping = json.loads((BASE / "mapping-input.json").read_bytes())
        if (
            mapping["review_status"] != "assistant_source_review_only"
            or mapping["profile_review_receipt"] is not None
            or mapping["business_peers_admitted"] != 0
        ):
            raise ValueError("助手来源核对不能升级画像签收")
        for claim in mapping["claims"]:
            contexts = {
                n: " ".join(docs[claim["ticker"]][n - 1].get_text().split()) for n in claim["pages"]
            }
            joined = " ".join(contexts.values())
            if any(anchor not in joined for anchor in claim["anchors"]):
                raise ValueError(f"映射原文依据缺失：{claim['ticker']}/{claim['dimension']}")
            claim["page_text_sha256"] = {str(n): sha(t.encode()) for n, t in contexts.items()}
            claim["source_sha256"] = next(
                s["sha256"] for s in annuals if s["ticker"] == claim["ticker"]
            )
        periods = [
            structured_case(
                t, next(s for s in annuals if s["ticker"] == t), structured, financials[t]
            )
            for t in ("CRWD", "OKTA")
        ]
    finally:
        for d in docs.values():
            d.close()
    current_bindings = probe["bindings"]()
    natives = [
        json.loads((BASE / f"native-{t.lower()}.json").read_bytes()) for t in ("S", "OKTA", "CRWD")
    ]
    for native in natives:
        source = next(s for s in annuals if s["ticker"] == native["ticker"])
        if (
            native["source_sha256"] != source["sha256"]
            or native["implementation_sha256"] != current_bindings
            or native["pymupdf_version"] != pymupdf.VersionBind
            or native["production_input"]
        ):
            raise ValueError("完整原件探针的来源、实现或运行版本漂移")
    dataset = json.loads((PRIOR / "dataset-with-completion.json").read_bytes())
    new_sources = [s for s in annuals if s["ticker"] == "CRWD"] + [
        s for s in structured if s["kind"] == "xbrl_api"
    ]
    for s in new_sources:
        dataset["documents"].append(
            {
                "doc_id": str(uuid5(NAMESPACE_URL, s["url"] + "#sha256=" + s["sha256"])),
                "file_sha256": s["sha256"],
                "family": s["family"],
                "split": "dev",
                "roles": ["peer", "annotation"] if s["kind"] == "annual" else ["annotation"],
                "content_exposed": True,
                "public_source_url": s["url"],
                "license_basis": (
                    "SEC 官方公开来源，本地开发核对；API 为多期间快照，仅使用冻结申报。"
                ),
                "dependency_keys": [s["family"], f"entity:{s['entity_key']}:development-consumed"],
            }
        )
    manifest = DatasetManifest.model_validate(dataset)
    families = {d.family for d in manifest.documents}
    web = json.loads((RESEARCH / "web-exposure.json").read_bytes())
    remaining = [w for w in web if w["family"] not in families]
    acquisitions = json.loads((BASE / "acquisition.json").read_bytes())
    for source in [*annuals, *structured]:
        read_source(source)
        if source in structured or source["ticker"] == "CRWD":
            received = [
                a for a in acquisitions if a["source_id"] == source["source_id"] and "sha256" in a
            ]
            if len(received) != 1 or any(
                received[0][k] != source[k] for k in ("url", "local_path", "bytes", "sha256")
            ):
                raise ValueError("获取日志与来源清单不一致")
    summary = {
        "full_annual_sources_replayed": len(annuals),
        "new_full_annual_files": 1,
        "new_companyfacts_snapshots": sum(s["kind"] == "xbrl_api" for s in structured),
        "new_submission_metadata": sum(s["kind"] == "metadata" for s in structured),
        "business_source_claims": len(mapping["claims"]),
        "business_source_pages": len(
            {(c["ticker"], n) for c in mapping["claims"] for n in c["pages"]}
        ),
        "current_year_main_statement_cells": sum(len(f["metrics"]) for f in financials.values()),
        "three_year_gross_profit_equations": len(financials) * 3,
        "new_exact_periods_confirmed": len(periods),
        "new_pdf_api_numeric_matches": sum(len(p["numeric_matches"]) for p in periods),
        "same_issuer_confirmation_only": True,
        "native_full_documents": len(natives),
        "native_tables": sum(n["tables"] for n in natives),
        "native_parser_warnings": sum(len(n["parser_warnings"]) for n in natives),
        "native_exact_annual_candidates": sum(n["exact_annual_candidates"] for n in natives),
        "native_complete_primary_candidates": sum(
            sum(n["complete_primary_candidates"].values()) for n in natives
        ),
        "new_native_facts": 0,
        "business_peers_admitted": 0,
        "new_gold": 0,
        "cumulative_development_gold": json.loads((PRIOR / "summary.json").read_bytes())[
            "cumulative_development_gold"
        ],
        "consumed_files_with_original_hash": len(manifest.documents),
        "report_families_with_original_hash": len(families),
        "remaining_web_only_exposed_families": len(remaining),
        "total_exposed_families": len(families | {w["family"] for w in web}),
        "protected_overlap": len(set(CIKS.values()) & probe["protected_entities"]()),
        "acquisition_successes": sum("sha256" in a for a in acquisitions),
        "acquisition_failures": sum("error" in a for a in acquisitions),
        "database_writes": 0,
        "model_send_attempts": 0,
        "financial_policy_changed": False,
    }
    input_paths = [
        BASE / n
        for n in (
            "verify.py",
            "probe_native.py",
            "sources.json",
            "structured-sources.json",
            "acquisition.json",
            "mapping-input.json",
            "native-s.json",
            "native-okta.json",
            "native-crwd.json",
            "test_evidence.py",
        )
    ]
    input_paths += [
        RESEARCH / "cohort-intent.json",
        PRIOR / "dataset-with-completion.json",
        PRIOR / "summary.json",
    ]
    bindings = {
        "product_code_baseline": "6197615",
        "pymupdf_version": pymupdf.VersionBind,
        "inputs": {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in input_paths},
    }
    return {
        name: encoded(value)
        for name, value in {
            "financial-source-cells.json": list(financials.values()),
            "source-mapping.json": mapping,
            "structured-periods.json": periods,
            "dataset-with-comparability.json": manifest.model_dump(mode="json"),
            "remaining-web-exposure.json": remaining,
            "summary.json": summary,
            "bindings.json": bindings,
        }.items()
    }


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--write", action="store_true")
    modes.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with patch.object(socket.socket, "connect", side_effect=AssertionError("重放禁止网络")):
        results = build()
    for name, raw in results.items():
        if args.write:
            (BASE / name).write_bytes(raw)
        elif (BASE / name).read_bytes() != raw:
            raise ValueError(f"证据漂移：{name}")
    sys.stdout.write(results["summary.json"].decode())


if __name__ == "__main__":
    main()
