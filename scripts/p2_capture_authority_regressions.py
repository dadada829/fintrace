"""捕获完整开发失败中实际抢先被采用的 SEC 表，验证来源排序修复。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from app.ingest.html_authority import section_authority
from app.ingest.parser import parse_document
from scripts.p2_development_tables import encoded
from scripts.p2_gold_contract import load_manifest
from scripts.p2_gold_eval import IDENTITY


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    manifest, digest = load_manifest(ROOT / "docs/reviews/p2-development-v1/manifest.json")
    details = json.loads((ROOT / "docs/reviews/p2-development-v1/details.json").read_bytes())
    cases = {c["case_id"]: c for c in details["cases"]}
    records = []
    other_tables = {}
    section_contexts = {}
    for document in manifest.documents:
        if document.market != "SEC":
            continue
        if not document.previously_consumed or document.split != "development":
            raise ValueError("不得消费未见保留报告")
        parsed = parse_document(
            document.artifact.read(ROOT), filename=Path(document.artifact.path).name
        )
        tables = {t.ordinal: t for t in parsed.tables}
        context = ""
        contexts = {}
        for block in parsed.blocks:
            if section_authority(block.text or "") is not None:
                context = block.text
            if block.source_table_ordinal is not None:
                contexts[block.source_table_ordinal] = context
        for gold in manifest.facts:
            if (
                gold.document_id != document.document_id
                or cases[gold.case_id]["status"] != "mismatch"
            ):
                continue
            expected = gold.model_dump()
            actual = next(
                (
                    f
                    for f in details["actual_facts"]
                    if f["document_id"] == document.document_id
                    and all(f[k] == expected[k] for k in IDENTITY)
                ),
                None,
            )
            if actual is None or actual["source"]["table_ordinal"] in {
                s.table_ordinal for s in gold.sources
            }:
                continue
            primary = tables[gold.sources[0].table_ordinal]
            other = tables[actual["source"]["table_ordinal"]]
            records.append(
                {
                    "case_id": gold.case_id,
                    "document_id": document.document_id,
                    "baseline_actual": actual,
                    "primary_ordinal": primary.ordinal,
                    "other_key": f"{document.document_id}:{other.ordinal}",
                }
            )
            other_tables[f"{document.document_id}:{other.ordinal}"] = encoded(asdict(other))
            section_contexts[f"{document.document_id}:{other.ordinal}"] = contexts.get(
                other.ordinal
            )
    target = args.out_dir / "authority-comparisons.json"
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(
            json.dumps(
                {
                    "manifest_sha256": digest,
                    "cases": records,
                    "other_tables": other_tables,
                    "section_contexts": section_contexts,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )
    ledger = args.out_dir / "ledger.json"
    records_hash = json.loads(ledger.read_bytes()) if ledger.exists() else []
    records_hash.append(
        {"file": target.name, "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
    )
    ledger.write_text(
        json.dumps(records_hash, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        json.dumps(
            {
                "captured_cases": len(records),
                "artifact": target.as_posix(),
                "manifest_sha256": digest,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
