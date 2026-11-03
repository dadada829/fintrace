"""Acquire preregistered full annual originals; keep errors and refuse overwrites."""

import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[3]
HEADERS = {"User-Agent": "FinTrace development source review research contact research@example.invalid"}


def acquire(source):
    with httpx.Client(headers=HEADERS, timeout=60, follow_redirects=True) as client:
        response = client.get(f"https://data.sec.gov/submissions/CIK{int(source['cik']):010d}.json")
        response.raise_for_status()
        recent = response.json()["filings"]["recent"]
        rows = [
            {key: recent[key][index] for key in ("accessionNumber", "primaryDocument", "reportDate")}
            for index, form in enumerate(recent["form"])
            if form in {"10-K", "20-F"} and recent["reportDate"][index].startswith("2024")
        ]
        if not rows:
            return {**source, "error": "No 2024 original in recent submissions"}
        filing = rows[0]
        accession = filing["accessionNumber"].replace("-", "")
        filename = filing["primaryDocument"]
        archive = f"https://cdn.yahoofinance.com/prod/sec-filings/{int(source['cik']):010d}/{accession}/{filename}"
        original = client.get(archive)
        original.raise_for_status()
        raw = original.content
        if len(raw) < 100000 or b"<html" not in raw.lower():
            raise ValueError("Not a full native HTML original")
        path = Path(f"backend/var/samples/other-b23/{source['ticker']}-2024.htm")
        absolute = ROOT / path
        assert not absolute.exists(), "Preserve existing originals"
        absolute.write_bytes(raw)
        return {
            **source, "document_id": source["ticker"] + "-2024", "path": path.as_posix(),
            "accession": accession, "filename": filename, "report_date": filing["reportDate"],
            "official_url": f"https://www.sec.gov/Archives/edgar/data/{source['cik']}/{accession}/{filename}",
            "archive_url": archive, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
            "transport": "Full native archive; no official cryptographic hash comparison",
        }


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("batch", type=Path)
    base = cli.parse_args().batch
    assert not (base / "acquisition.json").exists()
    assert not (base / "registration.json").exists()
    sources = json.loads((base / "preregistration.json").read_bytes())["issuers"]
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(acquire, source): source for source in sources}
        for future in concurrent.futures.as_completed(futures):
            try:
                result = future.result()
            except Exception as error:
                result = {**futures[future], "error": str(error)}
            results.append(result)
            print({key: result[key] for key in ("ticker", "bytes", "error") if key in result}, flush=True)
    (base / "acquisition.json").write_text(json.dumps(results, indent=2) + "\n")
    (base / "registration.json").write_text(json.dumps({
        "sample_role": "Independent public annual originals; preregistered before target review, not formal unseen",
        "independent_sources": [source for source in results if "sha256" in source],
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
