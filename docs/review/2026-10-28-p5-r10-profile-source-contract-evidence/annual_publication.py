"""将原财务PDF与固定SEC ARS原件逐字比对，不把同年或同标题当作同字节。"""

# ruff: noqa: E402, T201
import gzip
import hashlib
import json
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/p5-profile-source-dates-20261028"
EVENTS = ROOT / "docs/review/2026-10-27-p5-r10-control-events-evidence"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from scripts.p1_fetch_samples import UA
from scripts.p5_prepare_positive_audits import protected_entities

CIKS = {"S": "1583708", "OKTA": "1660134", "CRWD": "1535527", "RBRK": "1943896"}


def load(path):
    return json.loads(path.read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def plan():
    if set(CIKS.values()) & protected_entities():
        raise ValueError("不得读取保护主体原件")
    peer = ROOT / "docs/review/2026-10-25-p5-r10-peer-admission-evidence/source-spec.json"
    specs = {case["source"]["ticker"]: case["source"] for case in load(peer)["cases"]}
    specs["RBRK"] = load(
        ROOT / "docs/review/2026-10-25-p5-r10-admission-evidence/source-spec.json"
    )["source"]
    parent = load(EVENTS / "evidence-manifest.json")
    result = []
    for ticker, cik in CIKS.items():
        name = ticker.lower() + "-submissions.json.gz"
        zipped = (EVENTS / name).read_bytes()
        if sha(zipped) != parent[name]:
            raise ValueError("已冻结SEC元数据变化")
        recent = json.loads(gzip.decompress(zipped))["filings"]["recent"]
        matches = [
            {key: recent[key][i] for key in ("form", "filingDate", "accessionNumber", "primaryDocument")}
            for i, form in enumerate(recent["form"])
            if form == "ARS" and "2026-01-01" <= recent["filingDate"][i] <= "2026-10-18"
        ]
        if len(matches) != 1:
            raise ValueError("年度ARS元数据不是唯一候选")
        row = matches[0]
        raw = (ROOT / specs[ticker]["local_path"]).read_bytes()
        if sha(raw) != specs[ticker]["sha256"]:
            raise ValueError("原财务PDF摘要变化")
        result.append({
            "ticker": ticker, "entity_key": cik, **row,
            "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/"
            + row["accessionNumber"].replace("-", "") + "/" + row["primaryDocument"],
            "metadata_archive_sha256": sha(zipped), "primary_financial_source": specs[ticker],
        })
    return result


def acquire():
    PRIVATE.mkdir(parents=True, exist_ok=True)
    rows = plan()
    path = BASE / "annual-publication-plan.json"
    raw = (json.dumps(rows, ensure_ascii=False, indent=2) + "\n").encode()
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("ARS计划变化")
    else:
        path.write_bytes(raw)
    for row in rows:
        receipt_path = BASE / (row["ticker"].lower() + "-ars-receipt.json")
        if receipt_path.exists():
            previous = load(receipt_path)
            if any(previous[key] != value for key, value in row.items()):
                raise ValueError("已有尝试与原计划不符")
            continue
        if row["url"] == row["primary_financial_source"]["url"]:
            data = (ROOT / row["primary_financial_source"]["local_path"]).read_bytes()
            status, final, reused = None, row["url"], True
        else:
            # 固定SEC主机及经核验CIK／元数据文件名，不接受外部URL。
            request = urllib.request.Request(row["url"], headers={"User-Agent": UA})  # noqa: S310
            try:
                with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
                    declared = response.headers.get("Content-Length")
                    if declared and int(declared) != row["primary_financial_source"]["bytes"]:
                        receipt_path.write_text(json.dumps({
                            **row, "status": response.status, "complete_original": False,
                            "header_content_length": int(declared), "body_downloaded": False,
                            "same_primary_financial_bytes": None, "primary_binary_publication_bound": False,
                            "primary_available_on": None, "automatic_retries": 0,
                            "scope": "响应声明大小不同，未下载正文或声称完整原件／SHA",
                        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                        continue
                    data = response.read(32 * 1024 * 1024 + 1)
                    status, final, reused = response.status, response.url, False
            except urllib.error.URLError as error:
                receipt_path.write_text(json.dumps({
                    **row, "status": None, "complete_original": False,
                    "transport_error": str(error.reason), "body_downloaded": False,
                    "primary_binary_publication_bound": False, "primary_available_on": None,
                    "automatic_retries": 0,
                }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                continue
            if len(data) > 32 * 1024 * 1024:
                raise ValueError("ARS超过32MiB上界")
            with (PRIVATE / (row["ticker"].lower() + "-ars.pdf")).open("xb") as stream:
                stream.write(data)
        if final != row["url"] or not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
            raise ValueError("不是完整固定ARS原件")
        same = sha(data) == row["primary_financial_source"]["sha256"]
        receipt = {
            **row, "status": status, "reused_existing_raw": reused,
            "bytes": len(data), "sha256": sha(data), "complete_original": True,
            "same_primary_financial_bytes": same,
            "primary_binary_publication_bound": same,
            "primary_available_on": row["filingDate"] if same else None,
            "captured_at": datetime.now(UTC).isoformat(), "automatic_retries": 0,
        }
        receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"ticker": row["ticker"], "same_primary_bytes": same, "bytes": len(data)}))


if __name__ == "__main__":
    acquire()
