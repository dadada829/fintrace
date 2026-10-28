"""只取得固定三案年报的章程／投票协议索引，不批准运行画像。"""

# ruff: noqa: E402, T201
from __future__ import annotations

import gzip
import hashlib
import importlib.util
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
PREVIOUS = ROOT / "docs/review/2026-10-27-p5-r10-control-resume-evidence"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


helper = module("control_review_proxy_helper", PREVIOUS / "build.py").old_module()
from scripts.p1_fetch_samples import UA


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def save(name, data):
    helper.save(BASE / name, data)


class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.href = None
        self.label = []
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href")
            self.label = []

    def handle_data(self, data):
        if self.href:
            self.label.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            self.rows.append({"href": self.href, "label": " ".join(self.label).strip()})
            self.href = None


def plan():
    helper.guard()
    source = (
        ROOT / "docs/review/2026-10-26-p5-r10-profile-preparation-evidence/filing-metadata.json"
    )
    metadata = load(source)
    result = []
    for ticker in ("OKTA", "S", "RBRK"):
        row = metadata[ticker]["annual"]
        cik = helper.ROSTER[ticker]
        expected = (
            f"https://www.sec.gov/Archives/edgar/data/{cik}/"
            f"{row['accession'].replace('-', '')}/{row['primary_document']}"
        )
        if (
            row["url"] != expected
            or row["filing_date"] > "2026-10-18"
            or row["report_date"] != "2026-01-31"
            or row["form"] != "10-K"
            or not re.fullmatch(r"[A-Za-z0-9_-]+\.htm", row["primary_document"])
        ):
            raise ValueError("原件与固定年报版本不符")
        result.append(
            {
                **row,
                "ticker": ticker,
                "entity_key": cik,
                "key": f"{ticker.lower()}-annual-index",
                "purpose": "locate_current_charter_and_voting_agreement_exhibits",
                "metadata_file_sha256": sha(source.read_bytes()),
            }
        )
    return result


def complete_html(raw):
    lower = raw.strip().lower()
    if lower.startswith(b"<document>"):
        return bool(re.search(rb"</html>\s*</text>\s*</document>$", lower))
    return lower.endswith(b"</html>")


def fetch(row, plan_name="source-plan.json"):
    if plan_name not in {
        "source-plan.json",
        "exhibit-plan.json",
        "charter-recovery-plan.json",
    } or row not in load(BASE / plan_name):
        raise ValueError("不在登记来源计划")
    expected_prefix = f"https://www.sec.gov/Archives/edgar/data/{helper.ROSTER[row['ticker']]}/"
    if not row["url"].startswith(expected_prefix) or not re.fullmatch(
        r"[0-9]{18}/[A-Za-z0-9_-]+\.htm", row["url"][len(expected_prefix) :]
    ):
        raise ValueError("固定HTTPS发行人归档路径越界")
    path = BASE / f"{row['key']}-receipt.json"
    archive = BASE / f"{row['key']}.htm.gz"
    if path.exists():
        receipt = load(path)
        if any(receipt[k] != row[k] for k in row):
            raise ValueError("来源身份变化")
        if (
            receipt["complete_original"]
            and sha(gzip.decompress(archive.read_bytes())) != receipt["sha256"]
        ):
            raise ValueError("缓存原件摘要变化")
        return receipt
    receipt = {
        **row,
        "attempted_at": datetime.now(UTC).isoformat(),
        "attempts": 1,
        "automatic_retries": 0,
        "complete_original": False,
        "runtime_ingested": False,
        "profile_approved": False,
    }
    # 上面的固定HTTPS主体路径及冻结计划双重白名单限制请求目标。
    request = urllib.request.Request(row["url"], headers={"User-Agent": UA})  # noqa: S310
    try:
        with urllib.request.build_opener(helper.NoRedirect()).open(request, timeout=30) as response:
            raw = response.read(12000001)
            receipt.update(status=response.status, bytes=len(raw), sha256=sha(raw))
            with archive.open("xb") as stream:
                stream.write(gzip.compress(raw, mtime=0))
            if len(raw) > 12000000 or response.geturl() != row["url"]:
                raise ValueError("来源超过上限或重定向")
            text = helper.document_text(raw)
            receipt["text_sha256"] = sha(text.encode())
            if (
                not complete_html(raw)
                or (plan_name == "source-plan.json" and not re.search(r"FORM\s+10-K", text, re.I))
                or helper.NAMES[row["ticker"]].lower() not in text.lower()
            ):
                raise ValueError("不完整或非固定主体年报")
            receipt.update(
                status=response.status,
                bytes=len(raw),
                sha256=sha(raw),
                text_sha256=sha(text.encode()),
                complete_original=True,
            )
    except urllib.error.HTTPError as exc:
        receipt.update(status=exc.code, error_type="HTTPError")
    except urllib.error.URLError as exc:
        receipt.update(status="transport_failed", error_type=type(exc.reason).__name__)
    except ValueError as exc:
        receipt.update(validation_failed=True, error=str(exc))
    save(path.name, receipt)
    return receipt


def exhibit_links(receipt):
    if not receipt["complete_original"]:
        return []
    raw = gzip.decompress((BASE / f"{receipt['key']}.htm.gz").read_bytes())
    if sha(raw) != receipt["sha256"]:
        raise ValueError("原件摘要变化")
    decoded, warnings = helper._decode_html(raw)
    if warnings:
        raise ValueError("解码降级")
    links = Links()
    links.feed(decoded)
    links.close()
    return [
        {**link, "url": urljoin(receipt["url"], link["href"])}
        for link in links.rows
        if not link["href"].startswith("#")
        and re.search(
            r"certificate|charter|irrevocable|voting agreement|voting proxy|bylaws",
            link["label"],
            re.I,
        )
    ]


def charter_plan():
    helper.guard()
    links = load(BASE / "exhibit-links.json")
    definitions = {
        "OKTA": (
            "2017-03-13",
            "3.1 Amended and Restated Certificate of Incorporation. "
            "Exhibit 3.2 to Form S-1 filed on March 13, 2017",
        ),
        "S": (
            "2024-06-28",
            "3.1 Amended and Restated Certificate of Incorporation of "
            "SentinelOne, Inc. 8-K 001-40531 3.1 June 28, 2024",
        ),
        "RBRK": (
            "2024-04-29",
            "3.1 Amended and Restated Certificate of Incorporation of "
            "Rubrik, Inc. 8-K 001-42028 3.1 4/29/2024",
        ),
    }
    result = []
    for parent in load(BASE / "acquisition.json"):
        ticker = parent["ticker"]
        selected = [
            link
            for row in links
            if row["ticker"] == ticker
            for link in row["links"]
            if "Certificate of Incorporation" in link["label"]
        ]
        if len(selected) != 1:
            raise ValueError("章程版本未唯一定位")
        link = selected[0]
        date, exact = definitions[ticker]
        raw = gzip.decompress((BASE / f"{parent['key']}.htm.gz").read_bytes())
        if sha(raw) != parent["sha256"]:
            raise ValueError("年报索引摘要不符")
        text = helper.document_text(raw)
        start = text.find(exact)
        if start < 0 or not link["url"].startswith(
            f"https://www.sec.gov/Archives/edgar/data/{helper.ROSTER[ticker]}/"
        ):
            raise ValueError("引用行或固定主体链接不符")
        result.append(
            {
                "ticker": ticker,
                "entity_key": helper.ROSTER[ticker],
                "key": f"{ticker.lower()}-referenced-charter",
                "kind": "referenced_charter",
                "url": link["url"],
                "filing_date": date,
                "parent_key": parent["key"],
                "parent_sha256": parent["sha256"],
                "parent_text_sha256": parent["text_sha256"],
                "parent_reference_witness": {
                    "start": start,
                    "end": start + len(exact),
                    "exact": exact,
                },
                "charter_effectiveness_adjudicated": False,
            }
        )
    return result


if __name__ == "__main__":
    if sys.argv[1:] == ["charters"]:
        rows = charter_plan()
        save("exhibit-plan.json", rows)
        result = []
        for row in rows:
            receipt = fetch(row, "exhibit-plan.json")
            result.append(receipt)
            print(
                json.dumps(
                    {
                        "key": row["key"],
                        "status": receipt["status"],
                        "complete_original": receipt["complete_original"],
                    }
                ),
                flush=True,
            )
        save("charter-acquisition.json", result)
        raise SystemExit(0)
    rows = plan()
    save("source-plan.json", rows)
    receipts = []
    links = []
    for row in rows:
        receipt = fetch(row)
        receipts.append(receipt)
        links.append(
            {
                "ticker": row["ticker"],
                "parent_sha256": receipt.get("sha256"),
                "links": exhibit_links(receipt),
            }
        )
        print(
            json.dumps(
                {
                    "key": row["key"],
                    "status": receipt["status"],
                    "complete_original": receipt["complete_original"],
                }
            ),
            flush=True,
        )
    save("acquisition.json", receipts)
    save("exhibit-links.json", links)
