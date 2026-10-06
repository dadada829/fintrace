"""盘点已见 P2 与十份新候选；仅访问申报元数据 API，不下载新报告正文。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.p3_gold_contract import canonical_sha256, content_sha256

ROOT = Path(__file__).resolve().parents[1]
DEV_IDS = {
    "msft-2025",
    "jpm-2025",
    "meta-2024",
    "adbe-2024",
    "ashare-600519-2024",
    "ashare-600036-2024",
    "ashare-002594-2024",
    "ashare-600660-2024",
}
SEC_CANDIDATES = (
    ("nvda", "1045810"),
    ("orcl", "1341439"),
    ("crm", "1108524"),
    ("ibm", "51143"),
    ("v", "1403161"),
)
A_CANDIDATES = (
    ("兴业银行", "601166"),
    ("海康威视", "002415"),
    ("万华化学", "600309"),
    ("工商银行", "601398"),
    ("隆基绿能", "601012"),
)
SEEN_NEW = {"nvda", "orcl"}


async def sec_metadata(client: httpx.AsyncClient, ticker: str, cik: str) -> dict:
    url = f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json"
    result = {
        "candidate_id": f"{ticker}-2024",
        "entity_key": cik,
        "market": "SEC",
        "language": "en",
        "report_year": 2024,
        "family_id": f"sec-{cik}-fy2024",
        "metadata_url": url,
        "source_url": None,
        "exposure": "seen" if ticker in SEEN_NEW else "owner_audit_pending",
        "exposure_reason": "engineering_review_or_search_excerpt"
        if ticker in SEEN_NEW
        else "no_body_access_this_run;history_not_yet_certified",
        "proposed_split": "train" if ticker in SEEN_NEW else "holdout",
        "source_sha256": None,
        "license_review": "owner_pending",
        "qualified": False,
    }
    try:
        response = await client.get(url)
        response.raise_for_status()
        recent = response.json()["filings"]["recent"]
        match = next(
            i
            for i, form in enumerate(recent["form"])
            if form == "10-K" and recent["reportDate"][i].startswith("2024-")
        )
        accession = recent["accessionNumber"][match]
        document = recent["primaryDocument"][match]
        result.update(
            {
                "accession": accession,
                "report_date": recent["reportDate"][match],
                "source_url": (
                    f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/"
                    f"{accession.replace('-', '')}/{document}"
                ),
                "metadata_status": "verified_api_metadata",
            }
        )
    except (httpx.HTTPError, ValueError, KeyError, StopIteration) as exc:
        result["metadata_status"] = "pending"
        result["error_type"] = type(exc).__name__
    return result


async def a_share_metadata(client: httpx.AsyncClient, name: str, ticker: str) -> dict:
    url = "https://www.cninfo.com.cn/new/hisAnnouncement/query"
    result = {
        "candidate_id": f"ashare-{ticker}-2023",
        "entity_key": ticker,
        "market": "A_SHARE",
        "language": "zh",
        "report_year": 2023,
        "family_id": f"ashare-{ticker}-fy2023",
        "metadata_url": url,
        "source_url": None,
        "source_sha256": None,
        "exposure": "owner_audit_pending",
        "exposure_reason": "no_body_access_this_run;history_not_yet_certified",
        "proposed_split": "holdout" if ticker in ("601166", "002415", "600309") else "dev",
        "license_review": "owner_pending",
        "qualified": False,
    }
    try:
        response = await client.post(
            url,
            data={
                "pageNum": "1",
                "pageSize": "30",
                "column": "szse",
                "tabName": "fulltext",
                "searchkey": name,
                "seDate": "2024-01-01~2024-12-31",
                "category": "category_ndbg_szsh;",
                "isHLtitle": "false",
            },
        )
        response.raise_for_status()
        rows = response.json().get("announcements") or []
        row = next(
            r
            for r in rows
            if r.get("secCode") == ticker
            and "2023" in r.get("announcementTitle", "")
            and not any(word in r["announcementTitle"] for word in ("摘要", "英文", "取消"))
        )
        result.update(
            {
                "announcement_id": row["announcementId"],
                "announcement_title": row["announcementTitle"],
                "source_url": "https://static.cninfo.com.cn/" + row["adjunctUrl"],
                "metadata_status": "verified_api_metadata",
            }
        )
    except (httpx.HTTPError, ValueError, KeyError, StopIteration) as exc:
        result["metadata_status"] = "pending"
        result["error_type"] = type(exc).__name__
    return result


async def build_roster() -> dict:
    manifest_bytes = (ROOT / "docs/reviews/p2-core-labels-v5/manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    documents = []
    for doc in manifest["documents"]:
        artifact = doc["artifact"]
        if content_sha256((ROOT / artifact["path"]).read_bytes()) != artifact["sha256"]:
            raise ValueError("已见 source bytes 与 P2 冻结参考不一致")
        documents.append(
            {
                "document_id": doc["document_id"],
                "entity_key": doc["entity_key"],
                "market": doc["market"],
                "language": "en" if doc["market"] == "SEC" else "zh",
                "report_year": doc["report_year"],
                "family_id": f"{doc['market']}-{doc['entity_key']}-fy{doc['report_year']}",
                "source_kind": doc["source_kind"],
                "source_path": artifact["path"],
                "source_url": artifact["source_url"],
                "source_sha256": artifact["sha256"],
                "exposure": "seen",
                "exposure_reason": "p2_formal_acceptance_consumed",
                "proposed_split": "dev" if doc["document_id"] in DEV_IDS else "train",
                "qualified": "seen_train_dev_only",
            }
        )
    async with httpx.AsyncClient(
        timeout=15,
        headers={"User-Agent": "FinTrace research contact fintrace-research@example.com"},
        follow_redirects=False,
    ) as client:
        candidates = await asyncio.gather(
            *(sec_metadata(client, ticker, cik) for ticker, cik in SEC_CANDIDATES),
            *(a_share_metadata(client, name, ticker) for name, ticker in A_CANDIDATES),
        )
    return {
        "schema_version": "p3-source-roster-draft-v1",
        "status": "owner_review_pending_not_frozen",
        "p2_reference_sha256": content_sha256(manifest_bytes),
        "known_documents": documents,
        "new_candidates": candidates,
        "target_document_count": 30,
        "qualified_unseen_holdout_documents": 0,
        "proposed_split_is_not_formal_split": True,
        "holdout_owner": "project_owner",
        "holdout_vm": "192.168.100.128",
        "owner_requirements": [
            "source_license_review",
            "exposure_history_attestation",
            "private_download_hash_and_family_audit",
            "structured_calc_independent_annotation",
        ],
        "no_new_report_body_downloaded": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    roster = asyncio.run(build_roster())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes((json.dumps(roster, ensure_ascii=False, indent=2) + "\n").encode())
    print(
        json.dumps(
            {
                "known": len(roster["known_documents"]),
                "candidates": len(roster["new_candidates"]),
                "metadata_verified": sum(
                    c.get("metadata_status") == "verified_api_metadata"
                    for c in roster["new_candidates"]
                ),
                "qualified_unseen": 0,
                "roster_sha256": canonical_sha256(roster),
            }
        )
    )


if __name__ == "__main__":
    main()
