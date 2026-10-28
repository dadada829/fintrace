"""依据已取得的SEC元数据获取SAP两份固定20-F，无重试、不生产事实。"""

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
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from scripts.p1_fetch_samples import UA
from scripts.p5_prepare_positive_audits import protected_entities


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def plan():
    if "1000184" in protected_entities():
        raise ValueError("不得读取保护主体正文")
    raw = gzip.decompress((BASE / "sap-submissions.json.gz").read_bytes())
    receipt = json.loads((BASE / "metadata-receipt.json").read_bytes())
    metadata = json.loads(raw)
    if (
        sha(raw) != receipt["sha256"]
        or len(raw) != receipt["bytes"]
        or metadata["cik"] != "0001000184"
    ):
        raise ValueError("主体及元数据摘要不符")
    recent = metadata["filings"]["recent"]
    selected = json.loads((BASE / "selected-metadata.json").read_bytes())
    result = []
    for row in selected:
        i = recent["accessionNumber"].index(row["accessionNumber"])
        if any(recent[key][i] != value for key, value in row.items()):
            raise ValueError("所选元数据不是原索引行")
        if row["form"] != "20-F" or row["filingDate"] > "2026-10-18":
            raise ValueError("不是截止日前完整年度20-F")
        result.append(
            {
                **row,
                "key": "sap-" + row["reportDate"][:4],
                "entity_key": "1000184",
                "url": "https://www.sec.gov/Archives/edgar/data/1000184/"
                + row["accessionNumber"].replace("-", "")
                + "/"
                + row["primaryDocument"],
            }
        )
    if {row["key"] for row in result} != {"sap-2025", "sap-2024"}:
        raise ValueError("本批只允许两份固定原件")
    return result


if __name__ == "__main__":
    for row in plan():
        path = BASE / (row["key"] + ".html.gz")
        receipt_path = BASE / (row["key"] + "-receipt.json")
        if path.exists() or receipt_path.exists():
            raise ValueError("已有尝试，不自动重试或覆盖")
        # URL完全由固定SEC主机、已核验CIK与元数据主文档字段组成。
        request = urllib.request.Request(row["url"], headers={"User-Agent": UA})  # noqa: S310
        try:
            with urllib.request.urlopen(request, timeout=25) as response:  # noqa: S310
                raw = response.read(32 * 1024 * 1024 + 1)
                status, final = response.status, response.url
        except urllib.error.HTTPError as error:
            raw, status, final = error.read(), error.code, error.url
        if len(raw) > 32 * 1024 * 1024:
            raise ValueError("原件超出32MiB上界")
        with path.open("xb") as stream:
            stream.write(gzip.compress(raw, mtime=0))
        receipt = {
            **row,
            "status": status,
            "final_url": final,
            "bytes": len(raw),
            "sha256": sha(raw),
            "complete_original": status == 200
            and final == row["url"]
            and b"</html>" in raw.lower(),
            "retrieved_at": datetime.now(UTC).isoformat(),
            "automatic_retries": 0,
        }
        with receipt_path.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
        print(
            json.dumps(
                {key: receipt[key] for key in ("key", "status", "bytes", "complete_original")}
            )
        )
