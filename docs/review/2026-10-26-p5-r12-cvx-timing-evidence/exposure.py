"""保留检索旁及片段的曝光，不把它们算成已取得完整原件或独立案例。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import BASE, PRIVATE, ROOT, encoded, sha, write_new


def collect_keys(value, result):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {"entity_key", "cik"} and str(item).isdigit():
                result.add(str(item).lstrip("0"))
            elif key == "exposed_entity_keys":
                result.update(str(v).lstrip("0") for v in item)
            else:
                collect_keys(item, result)
    elif isinstance(value, list):
        for item in value:
            collect_keys(item, result)


def main():
    from scripts.p3_public_corpus import inventory

    prior_path = (
        ROOT
        / "docs/review/2026-10-25-p5-r10-comparability-evidence/dataset-with-comparability.json"
    )
    prior = json.loads(prior_path.read_bytes())
    plan = json.loads((BASE / "source-plan.json").read_bytes())
    receipt = next(
        r
        for r in json.loads((BASE / "download-receipt.json").read_bytes())
        if r["name"] == "current-original.htm"
    )
    original = next(
        d for d in prior["documents"] if d["file_sha256"] == plan["existing_source_sha256"]
    )
    added = original | {
        "doc_id": str(uuid5(NAMESPACE_URL, receipt["url"] + "#sha256=" + receipt["sha256"])),
        "file_sha256": receipt["sha256"],
        "dependency_keys": original["dependency_keys"]
        + [
            "static-html:"
            + json.loads((BASE / "variant-proof.json").read_bytes())["static_html_sha256"]
        ],
    }
    successor = prior | {"documents": prior["documents"] + [added]}
    if len({d["doc_id"] for d in successor["documents"]}) != len(successor["documents"]):
        raise ValueError("重复文档版本")
    write_new(BASE / "dataset-with-r12-timing.json", encoded(successor))
    tickers = json.loads((PRIVATE / "company-tickers.json").read_bytes())
    resolved = {r["ticker"]: str(r["cik_str"]) for r in tickers.values()}
    records = []
    for ticker, url in (
        ("GE", "https://www.geaerospace.com/sites/default/files/geaerospace_2025annualreport.pdf"),
        (
            "NFE",
            "https://www.sec.gov/Archives/edgar/data/1749723/000174972325000042/nfe-20241231x10k.pdf",
        ),
        (
            "RNR",
            "https://investor.renre.com/reports-filings/sec-filings/content/0001140361-26-010190/0001140361-26-010190.pdf",
        ),
        (
            "AROW",
            "https://content-archive.fast-edgar.com/20251106/ASZ2O222H22282Z2222G2CZZ8AJAP2G89272/",
        ),
        ("RANG", "https://app.edgar.tools/companies/RANGR/disclosures/new-accounting-standards"),
        (
            "CVX",
            "https://jinunconventional.com/Documents/references/Annual_Reports/Chevron/Chevron_2025_Annual_Report.pdf",
        ),
        (
            "CVX",
            "https://www.sec.gov/Archives/edgar/data/93410/000009341025000062/cvx-20250630.htm",
        ),
        (
            "CVX",
            "https://www.sec.gov/Archives/edgar/data/93410/000009341025000108/cvx-20250930.htm",
        ),
    ):
        cik = "93410" if ticker == "CVX" else resolved[ticker]
        records.append(
            {
                "ticker": ticker,
                "entity_key": cik,
                "url": url,
                "exposure_level": "search_excerpt_only",
                "content_exposed": True,
                "full_body_opened": False,
                "exclude_entity_from_unseen": True,
                "used_for_case_calculation": False,
                "local_file_sha256": None,
            }
        )
    write_new(
        BASE / "web-research-exposure.json",
        encoded(
            {
                "date_local": "2026-10-26",
                "records": records,
                "query_scope": "Chevron ASU 2023-09 时间补证；检索旁及片段不参与案例判断",
                "metadata_only_results": [
                    "https://www.sec.gov/edgar/browse/?CIK=CIK0001839839",
                    "https://sec-api.io/datasets/form-1-files",
                ],
                "non_financial_results_ignored": True,
            }
        ),
    )
    keys = set()
    prior_files = [
        ROOT
        / "docs/evaluation/p5/development-expansion-v3/batches"
        / "r11-positive-audits-v1/exposure-exclusions.json",
        ROOT / "docs/review/2026-10-24-p5-r10-peer-admission-research/web-exposure.json",
    ]
    for path in prior_files:
        collect_keys(json.loads(path.read_bytes()), keys)
    for document in successor["documents"]:
        for key in document["dependency_keys"]:
            if key.startswith("entity:"):
                keys.add(key.split(":")[1])
    keys.update(r["entity_key"] for r in records)
    _, registry = inventory()
    protected = {
        d.entity_key
        for d in registry.roster.documents
        if registry.index()[d.document_id].split == "holdout"
    }
    new_snippets = {r["entity_key"] for r in records if r["entity_key"] != "93410"}
    write_new(
        BASE / "exposure-exclusions.json",
        encoded(
            {
                "exposed_entity_keys": sorted(keys),
                "new_incidental_excerpt_entity_keys": sorted(new_snippets),
                "protected_incidental_overlap": sorted(new_snippets & protected),
                "unresolved_entity_dependencies": ["CytoDyn", "Trilogy Metals"],
                "local_document_count": len(successor["documents"]),
                "local_report_families": len({d["family"] for d in successor["documents"]}),
                "incidental_excerpt_full_bodies_opened": 0,
                "counting_boundary": "".join(
                    [
                        "60/48仅为有摘要本地文件及其家族；",
                        "旁及网页片段另保留实体级排除，不充作完整原件或新增独立样本",
                    ]
                ),
                "source_metadata_files": [
                    "filing-index.html",
                    "submissions.json",
                    "company-tickers.json",
                ],
                "parent_metadata_sha256": {
                    p.relative_to(ROOT).as_posix(): sha(p.read_bytes())
                    for p in [*prior_files, prior_path]
                },
            }
        ),
    )
    sys.stdout.write(
        encoded(
            {
                "local_documents": len(successor["documents"]),
                "incidental_excerpt_entities": len(new_snippets),
                "protected_overlap": len(new_snippets & protected),
            }
        ).decode()
    )


if __name__ == "__main__":
    main()
