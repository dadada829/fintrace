"""将首次失败时捕获的开发主表与原页词元封存为修复回归，不修改核心 gold。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from scripts.p2_gold_contract import load_manifest


def main() -> int:
    import pymupdf

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    manifest, digest = load_manifest(ROOT / "docs/reviews/p2-development-v1/manifest.json")
    members = {d.document_id: d for d in manifest.documents}
    args.out_dir.mkdir(parents=True, exist_ok=False)
    ledger = []
    for path in sorted(args.baseline.glob("*.json")):
        record = json.loads(path.read_bytes())
        document = members[path.stem]
        if record["manifest_sha256"] != digest or record["document"] != document.model_dump():
            raise ValueError("捕获的主表不是该冻结开发集的原文")
        record["baseline_artifact_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        if document.source_kind == "native_pdf":
            with pymupdf.open(stream=document.artifact.read(ROOT), filetype="pdf") as pdf:
                pages = {
                    s.page
                    for f in manifest.facts
                    if f.document_id == document.document_id
                    for s in f.sources
                }
                record["original_pages"] = {
                    str(page): {
                        "page_dict": pdf[page - 1].get_text("dict"),
                        "words": pdf[page - 1].get_text("words"),
                    }
                    for page in pages
                    if page is not None
                }
                if document.document_id == "ashare-002594-2024":
                    record["report_currency_original"] = {"page": 158, "text": pdf[157].get_text()}
        target = args.out_dir / path.name
        target.write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        ledger.append(
            {"file": path.name, "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
        )
    (args.out_dir / "ledger.json").write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps({"manifest_sha256": digest, "frozen": ledger}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
