"""只补固定发行人的官方申报元数据；不读取新增代理正文或据此批准画像。"""

# 固定根目录先进入搜索路径；标准输出仅含状态，不输出原始响应。
# ruff: noqa: E402, T201

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import urlparse

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
PRIVATE = ROOT / "backend/var/p5-r10-profile-preparation-20261026"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
from scripts.p3_public_corpus import inventory

ROSTER = {"S": "1583708", "RBRK": "1943896", "CRWD": "1535527", "OKTA": "1660134"}
DATASET = ROOT / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/dataset-with-r12-timing.json"
CUTOFF = date(2026, 10, 18)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("冻结元数据变化：" + path.name)
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def guard():
    _, registry = inventory()
    protected = {
        d.entity_key
        for d in registry.roster.documents
        if registry.index()[d.document_id].split == "holdout"
    }
    dataset = load(DATASET)
    for cik in ROSTER.values():
        if cik in protected or not any(
            d["family"] == f"SEC-{cik}-fy2026" and d["split"] == "dev" and d["content_exposed"]
            for d in dataset["documents"]
        ):
            raise ValueError("主体未获固定开发曝光资格")


class FixedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlparse(newurl)
        if (
            parsed.scheme != "https"
            or parsed.netloc != "data.sec.gov"
            or not parsed.path.startswith("/submissions/CIK")
        ):
            raise ValueError("元数据重定向越界")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(ticker):
    cik = ROSTER[ticker]
    path = PRIVATE / f"submissions-{cik}.json"
    receipt = BASE / f"metadata-{ticker.lower()}.json"
    if receipt.exists():
        record = load(receipt)
        if record["status"] == 200 and sha(path.read_bytes()) != record["sha256"]:
            raise ValueError("缓存元数据摘要不符")
        return record
    url = f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json"
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Fintrace development source audit", "Accept": "application/json"},
    )
    record = {
        "ticker": ticker,
        "entity_key": cik,
        "url": url,
        "kind": "filing_metadata_only",
        "attempted_at": datetime.now(UTC).isoformat(),
        "body_exposure": False,
    }
    try:
        # 固定 HTTPS SEC 元数据入口；只请求一次，不重试、不读取其他主体。
        with urllib.request.build_opener(FixedRedirect()).open(request, timeout=30) as response:
            raw = response.read(2000001)
            if len(raw) > 2000000:
                raise ValueError("元数据超过固定 2MB 上限")
            payload = json.loads(raw)
            if int(payload["cik"]) != int(cik):
                raise ValueError("官方元数据 CIK 不符")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(raw)
            record.update(
                status=response.status,
                bytes=len(raw),
                sha256=sha(raw),
                local_path=path.relative_to(ROOT).as_posix(),
            )
    except urllib.error.HTTPError as exc:
        record.update(status=exc.code, error_type="HTTPError")
    except urllib.error.URLError as exc:
        record.update(status="transport_failed", error_type=type(exc.reason).__name__)
    save(receipt, record)
    return record


def select_rows(payload, cik):
    if int(payload["cik"]) != int(cik):
        raise ValueError("元数据主体不符")
    recent = payload["filings"]["recent"]
    annual, proxies = [], []
    for index, form in enumerate(recent["form"]):
        filed = date.fromisoformat(recent["filingDate"][index])
        if filed > CUTOFF:
            continue
        if not (form == "10-K" and recent["reportDate"][index] == "2026-01-31") and not (
            form == "DEF 14A" and date(2026, 2, 1) <= filed
        ):
            continue
        accession = recent["accessionNumber"][index]
        primary = recent["primaryDocument"][index]
        if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession) or not re.fullmatch(
            r"[A-Za-z0-9_.-]+\.html?", primary
        ):
            raise ValueError("申报号或主文件路径不受支持")
        record = {
            "form": form,
            "filing_date": str(filed),
            "report_date": recent["reportDate"][index],
            "accession": accession,
            "primary_document": primary,
            "url": (
                f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/"
                f"{accession.replace('-', '')}/{primary}"
            ),
        }
        (annual if form == "10-K" else proxies).append(record)
    if len(annual) != 1:
        raise ValueError("准确年报申报未唯一匹配，不能猜可得日")
    return {"annual": annual[0], "proxy_candidates": proxies, "proxy_body_opened": False}


if __name__ == "__main__":
    guard()
    records = {}
    for ticker in ("S", "RBRK"):
        receipt = fetch(ticker)
        if receipt["status"] == 200:
            records[ticker] = select_rows(load(ROOT / receipt["local_path"]), ROSTER[ticker])
        else:
            records[ticker] = {"metadata_unavailable": True, "receipt": receipt}
    prior = ROOT / "docs/review/2026-10-25-p5-r10-comparability-evidence/structured-sources.json"
    for ticker in ("CRWD", "OKTA"):
        source = next(r for r in load(prior) if r["ticker"] == ticker and r["kind"] == "metadata")
        raw = (ROOT / source["local_path"]).read_bytes()
        if sha(raw) != source["sha256"]:
            raise ValueError("既有元数据字节变化")
        records[ticker] = select_rows(json.loads(raw), ROSTER[ticker])
        records[ticker]["reused_metadata_sha256"] = source["sha256"]
    save(BASE / "filing-metadata.json", records)
    print("固定四案元数据定位完成；未取得代理正文，未批准画像")
