"""仅获取同一已曝光发行人的两份固定SEC补充原件，每个URL一次，无自动重试。"""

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

PLAN = [
    {
        "key": "consent-20231010",
        "entity_key": "1673481",
        "family": "SEC-1673481-fy2022",
        "url": "https://www.sec.gov/Archives/edgar/data/1673481/000149315223036817/ex23-2.htm",
        "scope": "审计师同意书，不能替代完整审计报告或证明保留意见具体基础",
    },
    {
        "key": "annual-fy2023",
        "entity_key": "1673481",
        "family": "SEC-1673481-fy2023",
        "url": "https://www.sec.gov/Archives/edgar/data/1673481/000149315224013038/form10-k.htm",
        "scope": "后续年度完整原件；仅筛查是否为同一原报告，不自动迁移旧Gold",
    },
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)


def guard():
    if "1673481" in protected_entities():
        raise ValueError("来源发行人与保护主体重合")
    exclusions = json.loads(
        (
            ROOT / "docs/review/2026-10-28-p5-r10-control-review-evidence/exposure-exclusions.json"
        ).read_bytes()
    )
    if '"1673481"' not in json.dumps(exclusions):
        raise ValueError("来源发行人尚未登记为已曝光开发主体")


if __name__ == "__main__":
    guard()
    write(BASE / "plan.json", (json.dumps(PLAN, ensure_ascii=False, indent=2) + "\n").encode())
    for row in PLAN:
        target = BASE / (row["key"] + ".html.gz")
        receipt_path = BASE / (row["key"] + "-receipt.json")
        if target.exists() or receipt_path.exists():
            raise ValueError("已有尝试，拒绝自动重试或覆盖")
        try:
            # URL只取本模块固定的两项SEC HTTPS清单，不接受外部输入。
            request = urllib.request.Request(row["url"], headers={"User-Agent": UA})  # noqa: S310
            with urllib.request.urlopen(request, timeout=25) as response:  # noqa: S310
                raw = response.read(16 * 1024 * 1024 + 1)
                status = response.status
                final_url = response.url
                content_type = response.headers.get("Content-Type")
        except urllib.error.HTTPError as error:
            raw = error.read()
            status, final_url = error.code, error.url
            content_type = error.headers.get("Content-Type")
        if len(raw) > 16 * 1024 * 1024:
            raise ValueError("原件超出本次登记字节上界")
        complete = status == 200 and final_url == row["url"] and b"</html>" in raw.lower()
        write(target, gzip.compress(raw, mtime=0))
        receipt = {
            **row,
            "response_status": status,
            "final_url": final_url,
            "content_type": content_type,
            "response_bytes": len(raw),
            "response_sha256": sha(raw),
            "complete_original": complete,
            "retrieved_at": datetime.now(UTC).isoformat(),
            "automatic_retries": 0,
        }
        write(receipt_path, (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode())
        print(json.dumps({"key": row["key"], "status": status, "complete": complete}))
