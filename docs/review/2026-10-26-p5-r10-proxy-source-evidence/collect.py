"""按唯一官方元数据取得四份代理原件；原件或失败均冻结，不重试。"""

# 固定模块目录先进入路径；标准输出仅含最终计数。
# ruff: noqa: E402, T201

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
from uuid import NAMESPACE_URL, uuid5

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
PRIVATE = ROOT / "backend/var/p5-r10-proxy-source-20261026"
PREP = ROOT / "docs/review/2026-10-26-p5-r10-profile-preparation-evidence"
sys.path[:0] = [str(PREP), str(ROOT / "backend"), str(ROOT)]
from collect_metadata import ROSTER, guard

from app.ingest.parser import _decode_html

NAMES = {"S": "SentinelOne", "RBRK": "Rubrik", "CRWD": "CrowdStrike", "OKTA": "Okta"}


class TextCollector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def document_text(raw):
    decoded, warnings = _decode_html(raw)
    if warnings:
        raise ValueError("HTML 解码出现警告，不能静默替换来源")
    parser = TextCollector()
    parser.feed(decoded)
    parser.close()
    return " ".join(" ".join(parser.parts).split())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("冻结代理收据变化：" + path.name)
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def checked_url(ticker, record):
    cik = ROSTER[ticker]
    if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", record["accession"]) or not re.fullmatch(
        r"[A-Za-z0-9_-]+\.htm", record["primary_document"]
    ):
        raise ValueError("代理文件名或申报号无效")
    expected = (
        f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/"
        f"{record['accession'].replace('-', '')}/{record['primary_document']}"
    )
    if record["form"] != "DEF 14A" or record["url"] != expected:
        raise ValueError("代理 URL 与唯一申报绑定不符")
    parsed = urlparse(expected)
    if parsed.scheme != "https" or parsed.netloc != "www.sec.gov" or "/../" in parsed.path:
        raise ValueError("代理路径越界")
    return expected


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("冻结代理 URL 不自动跟随重定向")


def collect(ticker, filing):
    url = checked_url(ticker, filing)
    receipt = BASE / f"{ticker.lower()}-receipt.json"
    if receipt.exists():
        value = load(receipt)
        if any(
            value.get(key) != expected
            for key, expected in {
                "ticker": ticker,
                "entity_key": ROSTER[ticker],
                "url": url,
                "accession": filing["accession"],
                "filing_date": filing["filing_date"],
                "form": "DEF 14A",
                "family": f"SEC-{ROSTER[ticker]}-fy2026",
                "split": "dev",
            }.items()
        ):
            raise ValueError("缓存收据与固定来源绑定不符")
        if (
            value.get("validated_complete_original")
            and sha((ROOT / value["local_path"]).read_bytes()) != value["sha256"]
        ):
            raise ValueError("缓存代理原件变化")
        return value
    record = {
        "ticker": ticker,
        "entity_key": ROSTER[ticker],
        "form": "DEF 14A",
        "url": url,
        "accession": filing["accession"],
        "filing_date": filing["filing_date"],
        "captured_at": datetime.now(UTC).isoformat(),
        "attempts": 1,
        "automatic_retries": 0,
        "family": f"SEC-{ROSTER[ticker]}-fy2026",
        "split": "dev",
        "validated_complete_original": False,
        "runtime_ingested": False,
        "profile_approved": False,
    }
    request = urllib.request.Request(  # noqa: S310 - checked_url 限定唯一 HTTPS SEC 来源
        url, headers={"User-Agent": "Fintrace development source audit"}
    )
    try:
        # 唯一已核验 HTTPS 公开归档；不执行脚本、不访问页面中的链接。
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
            raw = response.read(12000001)
            record["status"] = response.status
            if len(raw) > 12000000:
                raise ValueError("代理原件超过12MB上限")
            path = PRIVATE / f"{ticker.lower()}-def14a.htm"
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(raw)
            record.update(
                local_path=path.relative_to(ROOT).as_posix(), bytes=len(raw), sha256=sha(raw)
            )
            text = document_text(raw)
            if (
                not re.search(r"SCHEDULE\s*14A", text, re.I)
                or NAMES[ticker].lower() not in text.lower()
            ):
                raise ValueError("正文不能核实代理表单及发行人名称")
            record.update(
                validated_complete_original=True,
                content_exposed=True,
                exposure_document_id=str(uuid5(NAMESPACE_URL, url + ":" + sha(raw))),
                text_sha256=sha(text.encode()),
                characters=len(text),
                ownership_context_present=bool(
                    re.search(
                        r"beneficial ownership|security ownership|principal stockholders",
                        text,
                        re.I,
                    )
                ),
            )
    except urllib.error.HTTPError as exc:
        record.update(status=exc.code, error_type="HTTPError", content_exposed=False)
    except urllib.error.URLError as exc:
        record.update(
            status="transport_failed", error_type=type(exc.reason).__name__, content_exposed=False
        )
    except ValueError as exc:
        record.update(
            error_type="source_validation_failed",
            error=str(exc),
            content_exposed=bool(record.get("bytes")),
        )
    save(receipt, record)
    return record


if __name__ == "__main__":
    guard()
    records = []
    metadata = load(PREP / "filing-metadata.json")
    for ticker in ROSTER:
        filings = metadata[ticker]["proxy_candidates"]
        if len(filings) != 1:
            raise ValueError("候选不唯一，不能自行择优")
        records.append(collect(ticker, filings[0]))
    save(BASE / "acquisition.json", records)
    print(
        json.dumps(
            {
                "fixed_candidates": 4,
                "validated_originals": sum(r["validated_complete_original"] for r in records),
                "failed": sum(not r["validated_complete_original"] for r in records),
                "model_send_attempts": 0,
            },
            ensure_ascii=False,
        )
    )
