"""仅下载并封存独立文档；不导入生产解析器、不据验收结果改动 holdout。"""

from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from p1_fetch_samples import UA

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "backend/var/samples/p1-unseen"
SOURCES = {
    "meta-2024": "https://www.sec.gov/Archives/edgar/data/1326801/000132680125000017/meta-20241231.htm",
    "wmt-2025": "https://www.sec.gov/Archives/edgar/data/104169/000010416925000021/wmt-20250131.htm",
    "cost-2025": "https://www.sec.gov/Archives/edgar/data/909832/000090983225000101/cost-20250831.htm",
}
MIRRORS = {
    "cost-2025": "https://d18rn0p25nwr6d.cloudfront.net/CIK-0000909832/43af4132-72c7-4bb8-803f-06b8f0e13093.html",
}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for key, original in SOURCES.items():
        path = OUT / f"{key}.htm"
        sidecar = OUT / f"{key}.json"
        if path.exists() and sidecar.exists():
            row = json.loads(sidecar.read_text(encoding="utf-8"))
            if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                raise ValueError("封存文档 hash 不一致")
            rows.append(row)
            continue
        downloaded = None
        for url in dict.fromkeys([original, MIRRORS.get(key, original)]):
            try:
                request = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(request, timeout=120) as response:
                    data = response.read()
                if len(data) < 100_000 or b"<table" not in data.lower():
                    raise ValueError("响应不是完整申报 HTML")
                downloaded = (url, data)
                break
            except (OSError, ValueError) as exc:
                print(
                    json.dumps({"key": key, "source": url, "error": str(exc)}),
                    flush=True,
                )
            time.sleep(0.5)
        if downloaded is None:
            return 1
        url, data = downloaded
        row = {
            "key": key,
            "path": str(path.relative_to(ROOT)).replace("\\", "/"),
            "source_url": original,
            "download_url": url,
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
            "frozen_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "split": "holdout",
            "production_parser_consumed": False,
            "expected_statements": ["balance_sheet", "income_statement", "cash_flow"],
        }
        path.write_bytes(data)
        sidecar.write_text(json.dumps(row, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
        time.sleep(0.5)
    manifest = {
        "name": "p1-unseen-v1",
        "documents": rows,
        "policy": "不得用于本轮调参；失败保留，不能换样本",
    }
    target = ROOT / "backend/tests/fixtures/p1/holdout-v1.json"
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("sealed_manifest=" + str(target))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
