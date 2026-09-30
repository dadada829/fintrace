"""抓取既有三家公司早期 SEC 原始申报，扩充未参与调参的泛化集。"""

import asyncio
import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from scripts.p1_fetch_samples import UA


async def main() -> int:
    targets = [("aapl", "320193", 3), ("msft", "789019", 2), ("jpm", "19617", 2)]
    succeeded = 0
    failures = []
    async with httpx.AsyncClient(timeout=45, headers={"User-Agent": UA}) as client:
        for company, cik, count in targets:
            payload = await client.get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json")
            payload.raise_for_status()
            filings = payload.json()["filings"]
            recent = filings["recent"]
            annual = [
                {key: records[index] for key, records in recent.items()}
                for index, form in enumerate(recent["form"])
                if form == "10-K" and recent["reportDate"][index][:4] <= "2024"
            ]
            for old in filings.get("files", []):
                if len(annual) >= count:
                    break
                if old.get("filingFrom", "")[:4] > "2025":
                    continue
                older = await client.get("https://data.sec.gov/submissions/" + old["name"])
                older.raise_for_status()
                records = older.json()
                annual.extend(
                    {key: values[index] for key, values in records.items()}
                    for index, form in enumerate(records["form"])
                    if form == "10-K" and records["reportDate"][index][:4] <= "2024"
                )
            selected = sorted(annual, key=lambda row: row["reportDate"], reverse=True)[:count]
            for row in selected:
                accession = row["accessionNumber"]
                primary = row["primaryDocument"]
                end = row["reportDate"]
                url = (
                    f"https://www.sec.gov/Archives/edgar/data/{cik}/"
                    f"{accession.replace('-', '')}/{primary}"
                )
                target = ROOT / f"backend/var/samples/holdout/{company}-{end}.htm"
                if not target.exists():
                    response = await client.get(url)
                    if response.status_code != 200:
                        failures.append(f"{company}/{end}: HTTP {response.status_code}")
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(response.content)
                succeeded += 1
                metadata = {
                    "cik": cik,
                    "accession": accession,
                    "report_end": end,
                    "source_url": url,
                }
                target.with_suffix(".json").write_text(json.dumps(metadata), encoding="utf-8")
                print(
                    "真实泛化申报:",
                    target.name,
                    accession,
                    "字节",
                    target.stat().st_size,
                )
    print("下载/缓存:", succeeded, "失败:", failures)
    return int(succeeded != 7)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
