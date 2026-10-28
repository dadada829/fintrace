"""按固定发行人页面补主财报原件公开依据；不把ARS转换为另一份PDF日期。"""

from __future__ import annotations

import copy
import gzip
import hashlib
import json
import runpy
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.diligence.datasets import DatasetManifest
from app.diligence.inputs import DiligenceInputs
from scripts.p1_fetch_samples import UA

BASE = ROOT / "docs/review/2026-10-29-p5-r10-primary-publication-evidence"
PAGES = {
    "S": "https://investors.sentinelone.com/financial-info/sec-filings/sec-filings-details/default.aspx?FilingId=19268849",
    "RBRK": "https://ir.rubrik.com/financials/sec-filings/sec-filings-details/default.aspx?FilingId=19268700",
    "OKTA": "https://investor.okta.com/financials/annual-reports/default.aspx",
}


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.words = []
        self.records = {}
        self.active = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        identifier = attributes.get("id", "")
        for suffix, field in (("_lblForm", "form"), ("_lblDate", "date")):
            if tag == "span" and identifier.endswith(suffix):
                self.active = (identifier[: -len(suffix)], field)
        suffix = "_hrefItemPdfDownload"
        if tag == "a" and identifier.endswith(suffix):
            self.records.setdefault(identifier[: -len(suffix)], {})["pdf"] = attributes.get("href")
        if tag == "a":
            for key, value in attrs:
                if key == "href":
                    self.links.append(value)

    def handle_data(self, value):
        self.words.append(value)
        if self.active is not None:
            key, field = self.active
            row = self.records.setdefault(key, {})
            row[field] = row.get(field, "") + value.strip()

    def handle_endtag(self, tag):
        if tag == "span":
            self.active = None


def publication(page, page_url, pdf_url):
    matching = [
        r
        for r in page.records.values()
        if r.get("form") == "10-K" and urljoin(page_url, r.get("pdf", "")) == pdf_url
    ]
    dates = {r.get("date") for r in matching}
    if len(dates) > 1:
        raise ValueError("同一PDF存在相互冲突的申报日期")
    if dates == {"03/19/2026"}:
        return "2026-03-19"
    return None


def acquire():
    BASE.mkdir(exist_ok=True)
    plan = json.loads(
        (
            ROOT
            / "docs/review/2026-10-28-p5-r10-profile-source-contract-evidence"
            / "annual-publication-plan.json"
        ).read_bytes()
    )
    specs = {r["ticker"]: r["primary_financial_source"] for r in plan}
    records = []
    for ticker, url in PAGES.items():
        destination = BASE / f"{ticker.lower()}-issuer-page.html.gz"
        if destination.exists():
            raw = gzip.decompress(destination.read_bytes())
        else:
            request = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(request, timeout=45) as response:
                raw = response.read(4 * 1024 * 1024 + 1)
                if len(raw) > 4 * 1024 * 1024:
                    raise ValueError("发行人页面超限")
            destination.write_bytes(gzip.compress(raw, mtime=0))
        page = Page()
        page.feed(raw.decode("utf-8-sig"))
        source = specs[ticker]
        original = (ROOT / source["local_path"]).read_bytes()
        if (
            hashlib.sha256(original).hexdigest() != source["sha256"]
            or len(original) != source["bytes"]
        ):
            raise ValueError("原财务PDF字节漂移")
        exact_link = source["url"] in {urljoin(url, link) for link in page.links}
        published = publication(page, url, source["url"])
        dated = published is not None
        records.append(
            {
                "ticker": ticker,
                "page_url": url,
                "archive": str(destination.relative_to(ROOT)),
                "page_sha256": hashlib.sha256(raw).hexdigest(),
                "page_bytes": len(raw),
                "selected_pdf_url": source["url"],
                "selected_pdf_sha256": source["sha256"],
                "exact_pdf_link_present": exact_link,
                "filing_date_witness": dated,
                "published_on": published,
                "filing_detail_records": page.records,
                "links": [x for x in page.links if x and ".pdf" in x.lower()],
            }
        )
    output = BASE / "issuer-page-results-v2.json"
    text = json.dumps(records, ensure_ascii=False, indent=2) + "\n"
    if output.exists() and output.read_text(encoding="utf-8") != text:
        raise ValueError("不能覆盖发行人页面结果")
    output.write_text(text, encoding="utf-8")
    print(
        json.dumps(
            [
                {
                    k: r[k]
                    for k in (
                        "ticker",
                        "exact_pdf_link_present",
                        "filing_date_witness",
                        "published_on",
                    )
                }
                for r in records
            ]
        )
    )


def build_candidate():
    previous = ROOT / "docs/review/2026-10-29-p5-r10-profile-availability-evidence"
    data = json.loads((previous / "inputs.json").read_bytes())
    evidence = json.loads((previous / "evidence-content.json").read_bytes())
    records = json.loads((BASE / "issuer-page-results-v2.json").read_bytes())
    by_hash = {r["selected_pdf_sha256"]: r for r in records}
    pairs = [
        (data["target"], data["target_profile"]),
        *[(p["snapshot"], p["profile"]) for p in data["peers"]],
    ]
    added = 0
    for _, profile in pairs:
        bundle = profile["evidence_bundle"]
        source = next(
            s for s in bundle["sources"] if s["requirement"]["key"] == bundle["primary_source_key"]
        )
        record = by_hash.get(source["requirement"]["file_sha256"])
        if record is None or record["published_on"] is None:
            continue
        raw = gzip.decompress((ROOT / record["archive"]).read_bytes())
        if hashlib.sha256(raw).hexdigest() != record["page_sha256"]:
            raise ValueError("发行人页面归档摘要不符")
        proof = json.dumps(record, ensure_ascii=False, sort_keys=True)
        digest = hashlib.sha256(proof.encode()).hexdigest()
        evidence[digest] = proof
        source.update(published_on=record["published_on"], publication_evidence_sha256=digest)
        added += 1
    inputs = DiligenceInputs.model_validate(data)
    ledger_base = (
        ROOT
        / "docs/review/2026-10-28-p5-subtotal-source-evidence/dataset-with-subtotal-sources.json"
    )
    ledger = json.loads(ledger_base.read_bytes())
    for record in records:
        financial = next(
            r for r in ledger["documents"] if r["file_sha256"] == record["selected_pdf_sha256"]
        )
        if any(r["file_sha256"] == record["page_sha256"] for r in ledger["documents"]):
            continue
        ledger["documents"].append(
            {
                "doc_id": str(uuid5(NAMESPACE_URL, "p5-publication-page:" + record["page_sha256"])),
                "file_sha256": record["page_sha256"],
                "family": financial["family"],
                "split": "dev",
                "roles": ["annotation"],
                "content_exposed": True,
                "public_source_url": record["page_url"],
                "license_basis": "发行人公开申报下载元数据；补公开日依据，不新增财务事实。",
                "dependency_keys": financial["dependency_keys"],
                "derived_from": [financial["doc_id"]],
            }
        )
    manifest = DatasetManifest.model_validate(ledger)
    summary = {
        "new_primary_dates": added,
        "known_primary_dates": sum(
            next(
                s
                for s in p["evidence_bundle"]["sources"]
                if s["requirement"]["key"] == p["evidence_bundle"]["primary_source_key"]
            ).get("published_on")
            is not None
            for _, p in pairs
        ),
        "remaining_runtime_profile_gaps": len(inputs.profile_gaps()),
        "input_sha256": inputs.sha256,
        "dataset_documents": len(manifest.documents),
        "dataset_families": len({d.family for d in manifest.documents}),
        "registered": False,
        "financial_approvals": 0,
        "new_gold": 0,
        "database_writes": 0,
        "model_calls": 0,
    }
    for name, value in (
        ("inputs.json", inputs.model_dump(mode="json")),
        ("evidence-content.json", evidence),
        ("dataset-with-publication-pages.json", manifest.model_dump(mode="json")),
        ("summary.json", summary),
    ):
        path = BASE / name
        text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        if path.exists() and path.read_text(encoding="utf-8") != text:
            raise ValueError("后继准备结果变化，不覆盖冻结证据")
        path.write_text(text, encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


def scan_exposure():
    module = runpy.run_path(
        str(ROOT / "docs/review/2026-10-28-p5-r11-lottery-source-evidence/build.py")
    )
    sources = []
    for row in json.loads((BASE / "issuer-page-results-v2.json").read_bytes()):
        page = Page()
        page.feed(gzip.decompress((ROOT / row["archive"]).read_bytes()).decode("utf-8-sig"))
        sources.append({"key": row["ticker"], "text": " ".join(page.words)})
    dataset = json.loads((BASE / "dataset-with-publication-pages.json").read_bytes())
    scanned, _ = module["exposure"](sources, dataset["documents"])
    parent = ROOT / "docs/review/2026-10-28-p5-subtotal-source-evidence/exposure-exclusions.json"
    prior = json.loads(parent.read_bytes())
    old = set(prior["exposed_entity_keys"])
    new = {r["entity_key"] for r in scanned["new_lottery_name_matches"]} - old
    result = copy.deepcopy(prior)
    result.update(
        parent_exclusions_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),
        exposed_entity_keys=sorted(old | new),
        local_document_count=len(dataset["documents"]),
        local_report_families=len({r["family"] for r in dataset["documents"]}),
        new_publication_name_matches=scanned["new_lottery_name_matches"],
        new_publication_incidental_entity_keys=sorted(new),
        new_original_files=3,
        boundary="仅增加发行人公开申报目录页及名称扫描；未读取旁及发行人正文，原冻结不变。",
    )
    output = BASE / "exposure-exclusions.json"
    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if output.exists() and output.read_text(encoding="utf-8") != text:
        raise ValueError("曝光边界结果变化")
    output.write_text(text, encoding="utf-8")
    print(
        json.dumps(
            {
                "exclusions": len(old | new),
                "new_incidental": sorted(new),
                "protected_intersection": sorted((old | new) & module["protected_entities"]()),
            }
        )
    )


if __name__ == "__main__":
    acquire()
    if "--build-candidate" in sys.argv:
        build_candidate()
        scan_exposure()
