"""固定四案代理日至冻结日的申报元数据及精确8-K原件；不批准控制集团。"""

import gzip
import hashlib
import importlib.util
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
PRIVATE = ROOT / "backend/var/p5-r10-control-events-20261027"
PREVIOUS = ROOT / "docs/review/2026-10-27-p5-r10-control-resume-evidence"
CUTOFF = "2026-10-18"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from scripts.p1_fetch_samples import UA


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


helper = module("control_event_previous", PREVIOUS / "build.py").old_module()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(name, data):
    helper.save(BASE / name, data)


def load(name):
    return json.loads((BASE / name).read_bytes())


def filing_url(ticker, accession, primary):
    if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession) or not re.fullmatch(
        r"[A-Za-z0-9_.-]+\.html?", primary
    ):
        raise ValueError("申报号或文件名越界")
    return f"https://www.sec.gov/Archives/edgar/data/{int(helper.ROSTER[ticker])}/{accession.replace('-', '')}/{primary}"


def metadata():
    helper.guard()
    previous = (
        ROOT
        / "docs/review/2026-10-25-p5-r10-comparability-evidence/structured-sources.json"
    )
    structured = json.loads(previous.read_bytes())
    records = []
    for ticker, cik in helper.ROSTER.items():
        archive = BASE / f"{ticker.lower()}-submissions.json.gz"
        if ticker in ("OKTA", "CRWD"):
            source = next(
                r
                for r in structured
                if r["ticker"] == ticker and r["kind"] == "metadata"
            )
            source_path = ROOT / source["local_path"]
            expected_sha = source["sha256"]
        else:
            source_path = (
                ROOT
                / f"backend/var/p5-r10-profile-preparation-20261026/submissions-{cik}.json"
            )
            receipt_path = (
                ROOT
                / f"docs/review/2026-10-26-p5-r10-profile-preparation-evidence/metadata-{ticker.lower()}.json"
            )
            receipt = json.loads(receipt_path.read_bytes())
            expected_sha = receipt["sha256"]
        raw = (
            gzip.decompress(archive.read_bytes())
            if archive.exists()
            else source_path.read_bytes()
        )
        if sha(raw) != expected_sha:
            raise ValueError("历史元数据摘要变化")
        if not archive.exists():
            archive.write_bytes(gzip.compress(raw, mtime=0))
        payload = json.loads(raw)
        if int(payload["cik"]) != int(cik):
            raise ValueError("元数据主体错误")
        recent = payload["filings"]["recent"]
        sizes = {len(v) for v in recent.values()}
        if len(sizes) != 1:
            raise ValueError("申报列长度不一致")
        proxy = json.loads(
            (PREVIOUS / f"{ticker.lower()}-acquisition.json").read_bytes()
        )
        start = proxy["filing_date"]
        if min(recent["filingDate"]) > start:
            raise ValueError("recent元数据未覆盖代理日起点，须补历史分片")
        rows = []
        for index, form in enumerate(recent["form"]):
            filed = recent["filingDate"][index]
            if not start <= filed <= CUTOFF:
                continue
            row = {key: values[index] for key, values in recent.items()}
            row["metadata_index"] = index
            row["body_opened"] = False
            rows.append(row)
        events = []
        for row in rows:
            if row["form"] not in ("8-K", "8-K/A"):
                continue
            items = set(filter(None, row["items"].split(",")))
            event = dict(row)
            event["review_reasons"] = sorted(
                items & {"1.01", "3.02", "5.01", "5.02", "5.03", "5.07"}
            )
            event["selected_for_body"] = bool(items & {"3.02", "5.01", "5.03", "5.07"})
            event["url"] = filing_url(
                ticker, row["accessionNumber"], row["primaryDocument"]
            )
            events.append(event)
        records.append(
            {
                "ticker": ticker,
                "entity_key": cik,
                "metadata_sha256": sha(raw),
                "proxy_date": start,
                "cutoff": CUTOFF,
                "recent_first_date": min(recent["filingDate"]),
                "recent_last_date": max(recent["filingDate"]),
                "historical_files_needed_for_interval": False,
                "filing_rows": rows,
                "eight_k_events": events,
                "section_5_01_metadata_rows": sum(
                    "5.01" in e["items"].split(",") for e in events
                ),
                "ownership_filings": [
                    r
                    for r in rows
                    if re.fullmatch(r"(?:SC|SCHEDULE) 13[DG](?:/A)?", r["form"])
                ],
                "absence_is_control_clearance": False,
            }
        )
    save("metadata-coverage.json", records)
    return records


def fetch(key, ticker, url, accession, filed, kind):
    receipt_file = BASE / f"{key}-receipt.json"
    if receipt_file.exists():
        receipt = json.loads(receipt_file.read_bytes())
        if (receipt["url"], receipt["accession"], receipt["filing_date"]) != (
            url,
            accession,
            filed,
        ):
            raise ValueError("缓存版本不符")
        if receipt.get("complete_original"):
            raw = gzip.decompress((BASE / f"{key}.htm.gz").read_bytes())
            if sha(raw) != receipt["sha256"] or b"</html>" not in raw.lower():
                raise ValueError("原件缓存摘要或完整性错误")
        return receipt
    if filed > CUTOFF:
        raise ValueError("禁止取冻结日之后的申报")
    expected = filing_url(ticker, accession, url.rsplit("/", 1)[-1])
    if url != expected:
        raise ValueError("路径不是固定主体和申报")
    receipt = {
        "key": key,
        "ticker": ticker,
        "entity_key": helper.ROSTER[ticker],
        "url": url,
        "accession": accession,
        "filing_date": filed,
        "kind": kind,
        "captured_at": datetime.now(UTC).isoformat(),
        "attempts": 1,
        "automatic_retries": 0,
        "user_agent_sha256": sha(UA.encode()),
        "complete_original": False,
        "runtime_ingested": False,
        "profile_approved": False,
    }
    try:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": UA,
                "Accept-Encoding": "identity",
                "Accept": "text/html",
            },
        )
        with urllib.request.build_opener(helper.NoRedirect()).open(
            request, timeout=30
        ) as response:
            raw = response.read(12000001)
            receipt["status"] = response.status
        if len(raw) > 12000000 or b"</html>" not in raw.lower():
            raise ValueError("原件不完整或超过12MB")
        text = helper.document_text(raw)
        if kind == "8-K" and (
            "8-K" not in text or helper.NAMES[ticker].lower() not in text.lower()
        ):
            raise ValueError("表单或主体不匹配")
        PRIVATE.mkdir(parents=True, exist_ok=True)
        (PRIVATE / f"{key}.htm").write_bytes(raw)
        (PRIVATE / f"{key}-text.txt").write_text(text, encoding="utf-8")
        (BASE / f"{key}.htm.gz").write_bytes(gzip.compress(raw, mtime=0))
        receipt.update(
            complete_original=True,
            bytes=len(raw),
            sha256=sha(raw),
            text_sha256=sha(text.encode()),
        )
    except urllib.error.HTTPError as exc:
        receipt.update(status=exc.code, error_type=type(exc).__name__)
    except (OSError, ValueError) as exc:
        receipt.update(status="error", error_type=type(exc).__name__)
    save(f"{key}-receipt.json", receipt)
    return receipt


def main():
    records = metadata()
    receipts = []
    for record in records:
        for event in record["eight_k_events"]:
            if event["selected_for_body"]:
                key = f"{record['ticker'].lower()}-{event['filingDate']}"
                receipts.append(
                    fetch(
                        key,
                        record["ticker"],
                        event["url"],
                        event["accessionNumber"],
                        event["filingDate"],
                        "8-K",
                    )
                )
    save("event-acquisition.json", receipts)
    governance = []
    for record in records:
        for event in record["eight_k_events"]:
            if "5.02" in event["review_reasons"] and not event["selected_for_body"]:
                key = f"{record['ticker'].lower()}-{event['filingDate']}"
                governance.append(
                    fetch(
                        key,
                        record["ticker"],
                        event["url"],
                        event["accessionNumber"],
                        event["filingDate"],
                        "8-K",
                    )
                )
    save("governance-acquisition.json", governance)
    parent = next(r for r in receipts if r["key"] == "crwd-2026-06-22")
    if parent["complete_original"]:
        raw = gzip.decompress((BASE / f"{parent['key']}.htm.gz").read_bytes())
        filename = "tm2618192d1_ex3-1.htm"
        if not re.search(rb'href="tm2618192d1_ex3-1\.htm"', raw, re.IGNORECASE):
            raise ValueError("父8-K未绑定正式章程附件")
        url = parent["url"].rsplit("/", 1)[0] + "/" + filename
        exhibit = fetch(
            "crwd-effective-charter",
            "CRWD",
            url,
            parent["accession"],
            parent["filing_date"],
            "EX-3.1",
        )
        save(
            "exhibit-acquisition.json",
            {
                "parent_sha256": parent["sha256"],
                "parent_key": parent["key"],
                "linked_filename": filename,
                "receipt": exhibit,
            },
        )
    print(
        json.dumps(
            {
                "metadata_issuers": len(records),
                "selected": len(receipts),
                "complete": sum(r["complete_original"] for r in receipts),
                "status": {r["key"]: r["status"] for r in receipts},
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
