import asyncio
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "backend/pyproject.toml").is_file())
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from scripts.p1_candidate_fingerprint import fingerprint
from scripts.p2_gold_contract import load_manifest
from scripts.p2_gold_eval import evaluate

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
OUT.mkdir(parents=True, exist_ok=True)
source, gold_hash = load_manifest(ROOT / "backend/tests/fixtures/p2/p2-gold-v1-revision-2.json")
members = {"pg-2024", "pep-2024", "ashare-600887-2024"}
manifest = source.model_copy(update={
    "purpose": "pilot",
    "documents": [d.model_copy(update={"split": "development", "previously_consumed": True})
                  for d in source.documents if d.document_id in members],
    "facts": [f for f in source.facts if f.document_id in members],
})
code = fingerprint()
evaluator_hash = hashlib.sha256((ROOT / "scripts/p2_gold_eval.py").read_bytes()).hexdigest()
result = {"kind": "previously_consumed_three_report_diagnostic", "source_manifest_sha256": gold_hash,
          "production_sha256": code, "evaluator_sha256": evaluator_hash}
result = asyncio.run(evaluate(manifest, result))
assert fingerprint() == code
assert hashlib.sha256((ROOT / "scripts/p2_gold_eval.py").read_bytes()).hexdigest() == evaluator_hash
assert result["rollback_counts"]["before"] == result["rollback_counts"]["after"]
with (OUT / "three-report-details.json").open("x", encoding="utf-8", newline="\n") as output:
    json.dump(result, output, ensure_ascii=False, indent=2, default=str)
    output.write("\n")
summary = {
    "kind": result["kind"], "source_manifest_sha256": gold_hash,
    "production_sha256": code, "evaluator_sha256": evaluator_hash,
    "cases": dict(Counter(c["status"] for c in result["cases"])),
    "per_document": {d: dict(Counter(c["status"] for c in result["cases"] if c["document_id"] == d))
                     for d in sorted(members)},
    "official": dict(Counter(c["agreement"] for c in result["official_comparisons"])),
    "serious_errors": result["serious_errors"],
    "returned_facts": len(result["actual_facts"]),
    "source_errors": sum(bool(f["source_errors"]) for f in result["actual_facts"]),
    "replay_delta": {d["document_id"]: d["replay_delta"] for d in result["documents"]},
    "rollback_unchanged": True,
    "boundary": "已消费旧报告开发诊断；未运行新版保留集；不替代完整核心同候选正式验收",
}
with (OUT / "three-report-summary.json").open("x", encoding="utf-8", newline="\n") as output:
    json.dump(summary, output, ensure_ascii=False, indent=2)
    output.write("\n")
print(json.dumps(summary, ensure_ascii=False))
