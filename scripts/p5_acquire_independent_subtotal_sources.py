"""固定两家非保护发行人的官方开发来源；只追加账本，不读取旁及主体正文。"""

import copy
import gzip
import hashlib
import json
import re
import sys
import time
from html import unescape
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
import httpx

from app.diligence.datasets import DatasetManifest
from scripts.p1_fetch_samples import UA
from scripts.p5_prepare_positive_audits import protected_entities
from scripts.p5_register_sap_subtotal_sources import save

BASE = ROOT / "docs/review/2026-10-29-p5-independent-subtotal-sources-evidence"
PARENT = ROOT / "docs/review/2026-10-29-p5-r10-okta-pdf-equivalence-evidence"
SPECS = (
    (
        "nokia-2025-index",
        "924613",
        "2026-03-05",
        "000162828026015034",
        "0001628280-26-015034-index.htm",
        "directory",
    ),
    (
        "nokia-2025",
        "924613",
        "2026-03-05",
        "000162828026015034",
        "nok-20251231.htm",
        "financial_report",
    ),
    (
        "ericsson-2025-index",
        "717826",
        "2026-03-12",
        "000119312526104149",
        "0001193125-26-104149-index.html",
        "directory",
    ),
    (
        "ericsson-2025-wrapper",
        "717826",
        "2026-03-12",
        "000119312526104149",
        "d948057d20f.htm",
        "filing_wrapper",
    ),
    (
        "ericsson-2025",
        "717826",
        "2026-03-12",
        "000119312526104149",
        "d948057dex151.htm",
        "incorporated_financial_report",
    ),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def acquire():
    protected = protected_entities()
    if any(cik in protected for _, cik, *_ in SPECS):
        raise ValueError("禁止获取保护主体原件")
    BASE.mkdir(exist_ok=True)
    rows = []
    with httpx.Client(
        headers={"User-Agent": UA},
        transport=httpx.HTTPTransport(retries=0),
        timeout=60,
        follow_redirects=False,
    ) as client:
        for key, cik, filing_date, accession, name, role in SPECS:
            if filing_date > "2026-10-18":
                raise ValueError("来源超出研究截止")
            url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{name}"
            archive, receipt = BASE / (key + ".html.gz"), BASE / (key + "-receipt.json")
            if receipt.exists():
                record = json.loads(receipt.read_bytes())
                if record["status"] != 200:
                    raise ValueError("已冻结失败请求，不自动重试")
                raw = gzip.decompress(archive.read_bytes())
                if (
                    sha(raw) != record["sha256"]
                    or len(raw) != record["bytes"]
                    or record["url"] != url
                ):
                    raise ValueError("已冻结原件身份变化")
            else:
                response = client.get(url)
                raw = response.content
                record = {
                    "key": key,
                    "entity_key": cik,
                    "filing_date": filing_date,
                    "report_date": "2025-12-31",
                    "role": role,
                    "url": url,
                    "status": response.status_code,
                    "bytes": len(raw),
                    "sha256": sha(raw),
                    "automatic_retries": 0,
                    "redirects": 0,
                }
                save(receipt, record)
                if (
                    response.status_code != 200
                    or len(raw) > 25000000
                    or b"<html" not in raw[:10000].lower()
                ):
                    raise ValueError("官方原件未成功取得或超过固定范围")
                archive.write_bytes(gzip.compress(raw, mtime=0))
                time.sleep(0.3)
            rows.append(record)
    save(BASE / "sources.json", rows)
    return rows


def ledger(rows):
    parent_path = (
        ROOT
        / "docs/review/2026-10-29-p5-reviewed-label-registration-evidence"
        / "dataset-with-reviewed-labels.json"
    )
    parent = json.loads(parent_path.read_bytes())
    data = copy.deepcopy(parent)
    ids = {r["key"]: str(uuid5(NAMESPACE_URL, r["url"] + ":" + r["sha256"])) for r in rows}
    for row in rows:
        cik = row["entity_key"]
        family = "SEC-" + cik + "-fy2025"
        data["documents"].append(
            {
                "doc_id": ids[row["key"]],
                "file_sha256": row["sha256"],
                "family": family,
                "split": "dev",
                "roles": ["annotation"],
                "content_exposed": True,
                "public_source_url": row["url"],
                "license_basis": "官方公开申报，仅本地开发勾稽研究；不声明再分发许可。",
                "dependency_keys": [family, "entity:" + cik + ":development-consumed"],
                "derived_from": [ids["ericsson-2025-wrapper"]]
                if row["key"] == "ericsson-2025"
                else [],
            }
        )
    manifest = DatasetManifest.model_validate(data)
    inherited = DatasetManifest.model_validate(parent)
    by_id = {d.doc_id: d for d in manifest.documents}
    if any(by_id[d.doc_id] != d for d in inherited.documents):
        raise ValueError("不得改写父账本")
    save(BASE / "dataset-with-independent-subtotals.json", manifest.model_dump(mode="json"))
    metadata = ROOT / "backend/var/p5-r12-cvx-timing-20261026/company-tickers.json"
    receipt = json.loads(
        (
            ROOT
            / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/exposure-metadata-receipt.json"
        ).read_bytes()
    )
    if sha(metadata.read_bytes()) != receipt["sha256"]:
        raise ValueError("曝光扫描元数据未绑定")
    texts = {
        r["key"]: unescape(
            re.sub(
                "<[^>]+>",
                " ",
                gzip.decompress((BASE / (r["key"] + ".html.gz")).read_bytes()).decode("utf-8"),
            )
        )
        for r in rows
    }
    # 保留检索片段已旁及的名称；不为解析名称而打开其正文。
    texts["search-result-snippets"] = (
        "Nokia Ericsson Inseego Alcatel-Lucent Jefferies AMF Fonder SEGG Media"
    )
    normalized = {
        k: " " + " ".join(re.findall(r"[a-z0-9]+", t.lower())) + " " for k, t in texts.items()
    }
    matches = []
    for item in json.loads(metadata.read_bytes()).values():
        name = " ".join(re.findall(r"[a-z0-9]+", item["title"].lower()))
        name = re.sub(r"^the ", "", name)
        while re.search(
            r" (?:inc|incorporated|corp|corporation|co|company|ltd|limited|plc|llc)$", name
        ):
            name = name.rsplit(" ", 1)[0]
        if not name or (len(name.split()) == 1 and len(name) < 6):
            continue
        found = [key for key, text in normalized.items() if " " + name + " " in text]
        if found:
            matches.append(
                {
                    "entity_key": str(item["cik_str"]),
                    "metadata_title": item["title"],
                    "source_keys": found,
                    "incidental_full_body_opened": False,
                }
            )
    boundary_path = PARENT / "exposure-exclusions.json"
    boundary = json.loads(boundary_path.read_bytes())
    old = set(boundary["exposed_entity_keys"])
    keys = old | {r["entity_key"] for r in rows} | {m["entity_key"] for m in matches}
    protected = protected_entities()
    boundary.update(
        parent_exclusions_sha256=sha(boundary_path.read_bytes()),
        exposed_entity_keys=sorted(keys),
        local_document_count=len(manifest.documents),
        local_report_families=len({d.family for d in manifest.documents}),
        new_independent_subtotal_name_matches=matches,
        new_independent_subtotal_entity_keys=sorted(keys - old),
        unresolved_search_names=sorted(
            set(boundary.get("unresolved_search_names", []))
            | {"Alcatel-Lucent", "Inseego", "Jefferies", "AMF Tjänstepension", "AMF Fonder"}
        ),
        scan_complete=False,
        sealed_roster_modified=False,
        boundary="两家非保护发行人开发勾稽来源及保守旁及排除；不进入R10名单，不增加标签或恢复未见资格。",
    )
    save(BASE / "exposure-exclusions.json", boundary)
    result = {
        "parent_manifest_sha256": sha(parent_path.read_bytes()),
        "source_files": len(rows),
        "financial_originals": 2,
        "filing_wrappers": 1,
        "directory_pages": 2,
        "dataset_documents": len(manifest.documents),
        "dataset_families": len({d.family for d in manifest.documents}),
        "exclusions": len(keys),
        "new_exclusions": len(keys - old),
        "protected_incidental_intersection": sorted(keys & protected),
        "issuer_protected_intersection": sorted({r["entity_key"] for r in rows} & protected),
        "http_requests_in_acquisition": len(rows),
        "automatic_retries": 0,
        "new_gold": 0,
        "database_writes": 0,
        "model_calls": 0,
    }
    save(BASE / "summary.json", result)
    print(json.dumps(result))


if __name__ == "__main__":
    ledger(acquire())
