"""从冻结核心 gold 派生全开发集，保留新报告用于首次正式验收。"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from io import TextIOWrapper
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from scripts.p2_gold_contract import GoldManifest, load_manifest
from scripts.p2_prepare_core_data import digest, write_json


def development(source: GoldManifest) -> GoldManifest:
    if source.purpose != "core" or source.dataset_id != "p2-gold-v1":
        raise ValueError("只从固定核心候审包派生开发验收，不改变核心分母")
    documents = [d for d in source.documents if d.split == "development"]
    if not documents or any(not d.previously_consumed for d in documents):
        raise ValueError("开发验收只能使用已有生产消费记录的报告")
    members = {d.document_id for d in documents}
    return GoldManifest(
        schema_version=source.schema_version,
        dataset_id="p2-core-development-v1",
        purpose="pilot",
        frozen_at=datetime.now(UTC).isoformat(),
        documents=documents,
        facts=[f for f in source.facts if f.document_id in members],
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    source, source_hash = load_manifest(args.core)
    manifest = development(source)
    manifest.verify_artifacts(ROOT)
    args.out_dir.mkdir(parents=True, exist_ok=False)
    target = args.out_dir / "manifest.json"
    with target.open("x", encoding="utf-8", newline="\n") as out:
        out.write(manifest.model_dump_json(indent=2) + "\n")
    evidence = {
        "schema_version": "p2-core-development-binding-v1",
        "core_manifest_sha256": source_hash,
        "development_manifest_sha256": digest(target),
        "status": "development_only_no_human_approval",
        "documents": [d.document_id for d in manifest.documents],
        "sealed_holdout": [d.document_id for d in source.documents if d.split == "holdout"],
        "facts": len(manifest.facts),
        "per_document": dict(Counter(f.document_id for f in manifest.facts)),
        "policy": "全部既有开发成员与标签原样派生；不运行新 holdout；不作为 P2 关闭证据",
    }
    write_json(args.out_dir / "binding.json", evidence)
    print(json.dumps(evidence, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    cast(TextIOWrapper, sys.stdout).reconfigure(encoding="utf-8")
    raise SystemExit(main())
