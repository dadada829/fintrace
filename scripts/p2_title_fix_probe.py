"""F-01 的完整 SEC 回归：复用已消费原报告与冻结事实，不构成 P2 整体验收。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.p2_gold_contract import GoldManifest, load_manifest, metrics
from scripts.p2_gold_eval import evaluate, evaluator_hash, fingerprint


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument(
        "--consumed-run",
        type=Path,
        default=ROOT / "backend/var/p2-eval/p2-gold-v3-formal-acceptance-2/details.json",
    )
    args = parser.parse_args()
    manifest, digest = load_manifest(ROOT / "docs/reviews/p2-core-labels-v3/manifest.json")
    consumed = {
        d["document_id"]: d["sha256"]
        for d in json.loads(args.consumed_run.read_bytes())["documents"]
    }
    documents = [d for d in manifest.documents if d.market == "SEC"]
    if len(documents) != 10 or any(
        consumed.get(d.document_id) != d.artifact.sha256 for d in documents
    ):
        raise ValueError("仅允许十份已封存消费过的 SEC 原报告")
    document_ids = {d.document_id for d in documents}
    selected = manifest.model_dump()
    selected.update(
        purpose="pilot",
        dataset_id="p2-f01-sec-regression-v1",
        documents=[
            {**d.model_dump(), "split": "development", "previously_consumed": True}
            for d in documents
        ],
        facts=[g.model_dump() for g in manifest.facts if g.document_id in document_ids],
    )
    regression = GoldManifest.model_validate(selected)
    regression.verify_artifacts(ROOT)
    candidate, evaluator = fingerprint(), evaluator_hash()
    approval = ROOT / "docs/reviews/p2-core-labels-v3/approval.json"
    approval_digest = hashlib.sha256(approval.read_bytes()).hexdigest()
    args.out_dir.mkdir(parents=True, exist_ok=False)
    result = asyncio.run(evaluate(regression, {}))
    regression.verify_artifacts(ROOT)
    if (
        candidate != fingerprint()
        or evaluator != evaluator_hash()
        or digest != load_manifest(ROOT / "docs/reviews/p2-core-labels-v3/manifest.json")[1]
        or approval_digest != hashlib.sha256(approval.read_bytes()).hexdigest()
    ):
        raise ValueError("运行期间代码或冻结输入发生变化")
    aggregate = metrics([c["status"] for c in result["cases"]])
    passed = (
        aggregate["counts"]["match"] == len(regression.facts)
        and not result["serious_errors"]
        and result["rollback_counts"]["before"] == result["rollback_counts"]["after"]
        and all(not any(d["replay_delta"].values()) for d in result["documents"])
    )
    summary = {
        "status": "regression_passed" if passed else "regression_failed",
        "purpose": "已消费 SEC 回归，不是正式 P2 关闭或未见保留集成绩",
        "production_sha256": candidate,
        "evaluator_sha256": evaluator,
        "source_manifest_sha256": digest,
        "approval_sha256": approval_digest,
        "documents": len(documents),
        "metrics": aggregate,
        "returned_facts": len(result["actual_facts"]),
        "source_errors": sum(bool(f["source_errors"]) for f in result["actual_facts"]),
        "serious_errors": result["serious_errors"],
        "official": [
            sum(c["agreement"] == "match" for c in result["official_comparisons"]),
            len(result["official_comparisons"]),
        ],
        "replay_zero_documents": sum(
            not any(d["replay_delta"].values()) for d in result["documents"]
        ),
        "rollback_equal": result["rollback_counts"]["before"] == result["rollback_counts"]["after"],
    }
    for name, value in (("summary", summary), ("details", result)):
        (args.out_dir / f"{name}.json").write_text(
            json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
