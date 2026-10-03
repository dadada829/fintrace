"""按原始字节封存完整开发集失败基线，不重新评分或改写原始结果。"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUTS = {
    "manifest.json": "backend/var/p2-data/core-development-v1/manifest.json",
    "binding.json": "backend/var/p2-data/core-development-v1/binding.json",
    "summary.json": "backend/var/p2-data/core-development-evaluation-v1/summary.json",
    "details.json": "backend/var/p2-data/core-development-evaluation-v1/details.json",
    "cases.csv": "backend/var/p2-data/core-development-evaluation-v1/cases.csv",
    "report.md": "backend/var/p2-data/core-development-evaluation-v1/report.md",
    "live-llm-failure.json": "backend/var/p2-data/live-llm-cashflow-failure-v1/result.json",
    "quarterly-original-inventory.json": "backend/var/p2-data/extension-original-inventory-v1.json",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=False)
    files = []
    for name, source in INPUTS.items():
        raw = (ROOT / source).read_bytes()
        target = args.out_dir / name
        target.write_bytes(raw)
        files.append({"file": name, "original": source, "sha256": hashlib.sha256(raw).hexdigest()})
    ledger = {
        "schema_version": "p2-development-evidence-v1",
        "policy": "开发集真实失败基线，仅封存原始字节，不作为核心关闭证据",
        "files": files,
    }
    (args.out_dir / "ledger.json").write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(ledger, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
