"""核对Lottery补充原件，保留不同审计版本，接续开发来源和曝光账本。"""

# ruff: noqa: E402, T201
from __future__ import annotations

import copy
import gzip
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PARENT = ROOT / "docs/review/2026-10-28-p5-r10-control-review-evidence"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from scripts.p5_prepare_positive_audits import protected_entities

from app.diligence.datasets import DatasetManifest


def load(path):
    return json.loads(path.read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def helper():
    spec = importlib.util.spec_from_file_location("control_source_helper", PARENT / "acquire.py")
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result.helper


def source(row):
    receipt = load(BASE / (row["key"] + "-receipt.json"))
    raw = gzip.decompress((BASE / (row["key"] + ".html.gz")).read_bytes())
    if (
        any(receipt[key] != row[key] for key in row)
        or not receipt["complete_original"]
        or receipt["response_status"] != 200
        or receipt["final_url"] != row["url"]
        or receipt["response_sha256"] != sha(raw)
        or receipt["response_bytes"] != len(raw)
    ):
        raise ValueError("固定原件、收据或响应字节变化")
    text = helper().document_text(raw)
    return {**row, "receipt": receipt, "text_sha256": sha(text.encode()), "text": text}


def exact(text, quote):
    if text.count(quote) != 1:
        raise ValueError("意见限定没有唯一原文位置")
    start = text.index(quote)
    return {"start": start, "end": start + len(quote), "exact": quote}


def exposure(sources, documents):
    parent = load(PARENT / "exposure-exclusions.json")
    protected = protected_entities()
    if "1673481" in protected:
        raise ValueError("来源发行人不得是保护主体")
    path = ROOT / "backend/var/p5-r12-cvx-timing-20261026/company-tickers.json"
    receipt = load(
        ROOT / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/exposure-metadata-receipt.json"
    )
    if sha(path.read_bytes()) != receipt["sha256"]:
        raise ValueError("名称扫描的缓存元数据变化")
    scans = {
        row["key"]: " " + " ".join(re.findall(r"[a-z0-9]+", row["text"].lower())) + " "
        for row in sources
    }
    excluded = set(parent["exposed_entity_keys"])
    matches = []
    for item in load(path).values():
        name = " ".join(re.findall(r"[a-z0-9]+", item["title"].lower()))
        name = re.sub(r"^the ", "", name)
        while re.search(
            r" (?:inc|incorporated|corp|corporation|co|company|ltd|limited|plc|llc)$", name
        ):
            name = name.rsplit(" ", 1)[0]
        if not name or (len(name.split()) == 1 and len(name) < 6):
            continue
        found = [key for key, text in scans.items() if " " + name + " " in text]
        cik = str(item["cik_str"])
        if found:
            matches.append(
                {
                    "entity_key": cik,
                    "metadata_title": item["title"],
                    "source_keys": found,
                    "already_excluded": cik in excluded,
                    "protected_entity": cik in protected,
                    "incidental_entity_full_body_opened": False,
                }
            )
    added = {row["entity_key"] for row in matches} - excluded
    result = copy.deepcopy(parent)
    result.update(
        parent_exclusions_sha256=sha((PARENT / "exposure-exclusions.json").read_bytes()),
        exposed_entity_keys=sorted(excluded | added),
        new_original_files=len(sources),
        local_document_count=len(documents),
        boundary="追加Lottery正式原件及保守名称排除；不是新增独立标签，未命中不证明未见。",
        new_lottery_name_matches=matches,
        new_lottery_incidental_entity_keys=sorted(added),
        unresolved_search_names=[
            "SEGG Media",
            "California Lottery",
            "Texas Lottery",
            "Iowa Lottery",
            "New York Lottery",
        ],
        search_names_scope="检索结果／重定向旁及名称，未推断CIK；继续保守排除，未打开旁及主体正文。",
        control_review_scan_complete=False,
        sealed_roster_modified=False,
    )
    return result, {
        "exclusions": len(excluded | added),
        "new_incidental_exclusions": len(added),
        "protected_intersection": sorted((excluded | added) & protected),
        "incidental_full_body_reads": 0,
    }


def build():
    sources = [source(row) for row in load(BASE / "plan.json")]
    indexed = {row["key"]: row for row in sources}
    consent = indexed["consent-20231010"]
    annual = indexed["annual-fy2023"]
    witnesses = [
        {
            "source_key": consent["key"],
            "scope": "同意书仅佐证原报告日期及持续经营强调；不替代完整保留意见",
            **exact(
                consent["text"],
                "Our report dated June 15, 2023, related to these financial statements, included "
                "an emphasis paragraph regarding an uncertainty as to the Company’s ability to "
                "continue as a going concern.",
            ),
        },
        {
            "source_key": annual["key"],
            "scope": "2023／2022财务报表的后继保留措辞；不是旧2022／2021版本",
            **exact(
                annual["text"],
                "In our opinion, except for the effects of the Company having not filed its "
                "2023 and 2022 United States federal and state corporate income tax returns "
                "as described in note 11 of the financial statements, the financial statements "
                "present fairly, in all material respects, the financial position of the Company "
                "as of December 31, 2023, and 2022, and the results of its operations and its cash "
                "flows for the years then ended in conformity with accounting principles "
                "generally accepted in the United States of America.",
            ),
        },
        {
            "source_key": annual["key"],
            "scope": "后继审计报告签署日，不迁移为原2023-06-15意见",
            **exact(
                annual["text"],
                "Yusufali Musaji Managing Partner Yusufali & Associates, LLC PCAOB registration "
                "# 3313 We have served as the company’s auditor since 2022 April 2, 2024",
            ),
        },
    ]
    parent = load(PARENT / "dataset-with-control-review.json")
    dataset = copy.deepcopy(parent)
    for row in sources:
        dataset["documents"].append(
            {
                "doc_id": str(
                    uuid5(NAMESPACE_URL, row["url"] + ":" + row["receipt"]["response_sha256"])
                ),
                "file_sha256": row["receipt"]["response_sha256"],
                "family": row["family"],
                "split": "dev",
                "roles": ["annotation"],
                "content_exposed": True,
                "public_source_url": row["url"],
                "license_basis": "SEC公开补充原件，仅本地研究和来源核对，不声明再分发许可。",
                "dependency_keys": [row["family"], "entity:1673481:development-consumed"],
                "derived_from": [],
            }
        )
    DatasetManifest.model_validate(dataset)
    exclusions, exposure_summary = exposure(sources, dataset["documents"])
    return {
        "dataset-with-lottery-sources.json": dataset,
        "exposure-exclusions.json": exclusions,
        "source-review.json": {
            "sources": [{k: v for k, v in row.items() if k != "text"} for row in sources],
            "witnesses": witnesses,
            "old_case": "supplement:ltry-2022:R11:2022-12-31",
            "old_report_signed_on": "2023-06-15",
            "later_report_signed_on": "2024-04-02",
            "same_audit_report": False,
            "old_case_runtime_blocker_closed": False,
            "later_report_human_review": None,
            "new_gold": 0,
            "model_calls": 0,
            "database_writes": 0,
        },
        "summary.json": {
            "complete_originals": len(sources),
            "direct_acquisition_requests": len(sources),
            "automatic_retries": 0,
            "original_bytes": sum(row["receipt"]["response_bytes"] for row in sources),
            "documents": len(dataset["documents"]),
            "families": len({row["family"] for row in dataset["documents"]}),
            "parent_documents_preserved": dataset["documents"][: len(parent["documents"])]
            == parent["documents"],
            "source_witnesses": len(witnesses),
            "exposure": exposure_summary,
            "full_r11_matrix_ready": False,
            "new_human_decisions": 0,
            "new_gold": 0,
            "model_calls": 0,
            "database_writes": 0,
        },
    }


if __name__ == "__main__":
    result = build()
    for name, value in result.items():
        raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
        path = BASE / name
        if "--verify" in sys.argv:
            if path.read_bytes() != raw:
                raise ValueError("后继来源或曝光账本重放不同")
        else:
            with path.open("xb") as stream:
                stream.write(raw)
    print(json.dumps(result["summary.json"], ensure_ascii=False))
