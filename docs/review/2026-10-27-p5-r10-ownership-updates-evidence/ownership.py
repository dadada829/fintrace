"""固定主体持股申报XML与持股基准日后的前置8-K；不把报告人视作发行人。"""

import gzip
import json
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
EVENTS = ROOT / "docs/review/2026-10-27-p5-r10-control-events-evidence"
PRIVATE = ROOT / "backend/var/p5-r10-ownership-updates-20261027"
sys.path[:0] = [str(EVENTS), str(ROOT / "backend"), str(ROOT)]
import collect

STARTS = {
    "OKTA": "2026-04-01",
    "CRWD": "2026-04-03",
    "S": "2026-04-30",
    "RBRK": "2026-03-31",
}


def save(name, data):
    collect.helper.save(BASE / name, data)


def plan():
    collect.helper.guard()
    date_witnesses = json.loads(
        (collect.PREVIOUS / "availability-witnesses.json").read_bytes()
    )
    if any(
        date_witnesses[ticker]["ownership_record_publication_dates"][0]["date"] != start
        for ticker, start in STARTS.items()
    ):
        raise ValueError("持股基准日起点不符已有来源")
    result, coverage = [], []
    for ticker, cik in collect.helper.ROSTER.items():
        raw = gzip.decompress(
            (EVENTS / f"{ticker.lower()}-submissions.json.gz").read_bytes()
        )
        prior = next(
            r for r in collect.load("metadata-coverage.json") if r["ticker"] == ticker
        )
        if collect.sha(raw) != prior["metadata_sha256"]:
            raise ValueError("元数据摘要变化")
        recent = json.loads(raw)["filings"]["recent"]
        if min(recent["filingDate"]) > STARTS[ticker]:
            raise ValueError("元数据未覆盖持股起点")
        rows = [
            {key: values[i] for key, values in recent.items()}
            for i in range(len(recent["form"]))
            if STARTS[ticker] <= recent["filingDate"][i] <= collect.CUTOFF
        ]
        coverage.append(
            {
                "ticker": ticker,
                "entity_key": cik,
                "start": STARTS[ticker],
                "proxy_date": prior["proxy_date"],
                "cutoff": collect.CUTOFF,
                "metadata_sha256": collect.sha(raw),
                "filing_rows": rows,
            }
        )
        for row in rows:
            ownership = bool(
                re.fullmatch(r"(?:SC|SCHEDULE) 13[DG](?:/A)?", row["form"])
            )
            early_event = (
                row["form"] in ("8-K", "8-K/A")
                and row["filingDate"] < prior["proxy_date"]
            )
            if not ownership and not early_event:
                continue
            accession = row["accessionNumber"]
            if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession):
                raise ValueError("申报号异常")
            if ownership:
                if row["primaryDocument"] != "xslSCHEDULE_13G_X02/primary_doc.xml":
                    raise ValueError("持股XML版本不在本轮许可名单")
                filer = str(int(accession[:10]))
                url = f"https://www.sec.gov/Archives/edgar/data/{filer}/{accession.replace('-', '')}/primary_doc.xml"
            else:
                filer = cik
                url = collect.filing_url(ticker, accession, row["primaryDocument"])
            result.append(
                {
                    "key": f"{ticker.lower()}-{accession}",
                    "ticker": ticker,
                    "entity_key": cik,
                    "archive_filer_key": filer,
                    "accession": accession,
                    "filing_date": row["filingDate"],
                    "form": row["form"],
                    "primary_document": row["primaryDocument"],
                    "kind": "ownership_xml" if ownership else "8-K",
                    "url": url,
                }
            )
    save("source-plan.json", result)
    save("expanded-metadata-coverage.json", coverage)
    return result


def parse_xml(raw, expected_cik):
    if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)", raw, re.IGNORECASE):
        raise ValueError("拒绝DTD或实体声明")
    root = ET.fromstring(raw)
    for node in root.iter():
        node.tag = node.tag.rsplit("}", 1)[-1]
    issuer_cik = root.findtext("formData/coverPageHeader/issuerInfo/issuerCik")
    if issuer_cik is None or int(issuer_cik) != int(expected_cik):
        raise ValueError("申报主体不是固定发行人")
    return root


def fetch(row):
    if (
        row not in json.loads((BASE / "source-plan.json").read_bytes())
        or row["filing_date"] > collect.CUTOFF
    ):
        raise ValueError("来源不在冻结采集计划内")
    key = row["key"]
    path = BASE / f"{key}-receipt.json"
    archive = BASE / (
        key + (".xml.gz" if row["kind"] == "ownership_xml" else ".htm.gz")
    )
    if path.exists():
        receipt = json.loads(path.read_bytes())
        if any(receipt[k] != row[k] for k in row):
            raise ValueError("缓存来源版本不同")
        if (
            receipt.get("complete_original")
            and collect.sha(gzip.decompress(archive.read_bytes())) != receipt["sha256"]
        ):
            raise ValueError("原件缓存摘要变化")
        return receipt
    receipt = dict(
        row,
        captured_at=datetime.now(UTC).isoformat(),
        attempts=1,
        automatic_retries=0,
        complete_original=False,
        runtime_ingested=False,
        profile_approved=False,
        user_agent_sha256=collect.sha(collect.UA.encode()),
    )
    seed = PRIVATE / "s-20260813-receipt.json"
    try:
        if key == "s-0001167557-26-000216" and seed.exists():
            previous = json.loads(seed.read_bytes())
            raw = (PRIVATE / "s-20260813.xml").read_bytes()
            if (
                previous["url"] != row["url"]
                or previous["sha256"] != collect.sha(raw)
                or previous["final_url"] != row["url"]
            ):
                raise ValueError("已取得XML种子版本不同")
            receipt.update(
                status=previous["status"],
                captured_at=previous["attempted_at"],
                reused_seed_receipt_sha256=collect.sha(seed.read_bytes()),
            )
            save("initial-xml-acquisition.json", previous)
        else:
            request = urllib.request.Request(
                row["url"],
                headers={"User-Agent": collect.UA, "Accept-Encoding": "identity"},
            )
            with urllib.request.build_opener(collect.helper.NoRedirect()).open(
                request, timeout=30
            ) as response:
                raw = response.read(2000001)
                receipt["status"] = response.status
        if len(raw) > 2000000:
            raise ValueError("原件超过2MB")
        if row["kind"] == "ownership_xml":
            root = parse_xml(raw, row["entity_key"])
            if int(
                root.findtext("headerData/filerInfo/filer/filerCredentials/cik")
            ) != int(row["archive_filer_key"]):
                raise ValueError("申报报告人路径不符")
            if root.findtext("headerData/submissionType") != row["form"]:
                raise ValueError("表单不符")
        else:
            text = collect.helper.document_text(raw)
            if (
                b"</html>" not in raw.lower()
                or collect.helper.NAMES[row["ticker"]].lower() not in text.lower()
            ):
                raise ValueError("8-K不完整或主体不符")
        archive.write_bytes(gzip.compress(raw, mtime=0))
        receipt.update(complete_original=True, bytes=len(raw), sha256=collect.sha(raw))
    except urllib.error.HTTPError as exc:
        receipt.update(status=exc.code, error_type=type(exc).__name__)
    except (OSError, ValueError, ET.ParseError) as exc:
        receipt.update(status="error", error_type=type(exc).__name__)
    save(path.name, receipt)
    return receipt


def main():
    rows = plan()
    receipts = [fetch(row) for row in rows]
    save("acquisition.json", receipts)
    print(
        json.dumps(
            {
                "selected": len(rows),
                "complete": sum(r["complete_original"] for r in receipts),
                "statuses": {r["key"]: r["status"] for r in receipts},
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
