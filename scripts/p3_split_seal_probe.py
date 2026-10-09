"""Task 4 可复跑探针：公开数据 + 临时 SQLite 并发，明确不验证/消费真实私有批次。"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.p3_gold_contract import content_sha256, read_json
from scripts.p3_seal_contract import AccessLedger, Boundary
from scripts.p3_seal_holdout import event
from scripts.p3_split_contract import DocumentPlan, SplitArtifact
from scripts.p3_split_gold import write_new


def probe(output: Path) -> dict:
    if output.exists():
        raise FileExistsError("探针证据使用新目录，不覆盖旧结果")
    output.mkdir(parents=True)
    docs = ROOT / "docs/evaluation/p3"
    plan = DocumentPlan.model_validate(read_json((docs / "document-split-v1.json").read_bytes()))
    artifact = SplitArtifact.model_validate(read_json((docs / "split-v1.json").read_bytes()))
    calls = [
        (
            "plan",
            [
                "scripts/p3_split_gold.py",
                "plan",
                "--roster",
                str(docs / "split-roster-v1.json"),
                "--output",
                str(output / "document-plan.json"),
            ],
            0,
        ),
        (
            "formal-audit",
            [
                "scripts/p3_split_gold.py",
                "audit",
                "--plan",
                str(output / "document-plan.json"),
                "--gold",
                "backend/tests/fixtures/p3/public-gold-v2.json",
                "--access-manifest",
                "backend/tests/fixtures/p3/public-gold-v2.access.json",
                "--formal",
                "--output",
                str(output / "split.json"),
            ],
            2,
        ),
    ]
    results = {}
    for name, args, expected in calls:
        run = subprocess.run(
            [sys.executable, *args], cwd=ROOT, capture_output=True, encoding="utf-8"
        )
        if run.returncode != expected:
            raise ValueError("公开探针退出码不符")
        write_new(output / f"{name}.json", json.loads(run.stdout))
        results[name] = {"exit_code": run.returncode, "expected": expected}
    if (output / "document-plan.json").read_bytes() != (
        docs / "document-split-v1.json"
    ).read_bytes() or (
        (output / "split.json").read_bytes() != (docs / "split-v1.json").read_bytes()
    ):
        raise ValueError("公开 split golden 字节漂移")
    source_keys = sorted(
        {
            d.report_key
            for d in plan.roster.documents
            if d.document_id in ("aapl-2025", "ashare-000001-2024")
        }
    )
    binding = {
        "batch_id": "public-seen-pilot",
        "snapshot_sha256": artifact.split_sha256,
        "holdout_report_keys": source_keys,
    }
    config = content_sha256(
        (ROOT / "backend/tests/fixtures/p3/match-candidates-v1.json").read_bytes()
    )
    with tempfile.TemporaryDirectory(prefix="fintrace-p3-pilot-") as temporary:
        ledger = AccessLedger(Path(temporary) / "access.sqlite")
        ledger.create("pilot")
        ledger.append(event(binding, "preparation_access"))
        anchor = ledger.append(event(binding, "inputs_sealed", artifact=artifact.split_sha256))

        def attempt(_: int) -> bool:
            try:
                ledger.append(event(binding, "candidate_consumed", run=config))
                return True
            except ValueError:
                return False

        with ThreadPoolExecutor(max_workers=8) as pool:
            successes = sum(pool.map(attempt, range(16)))
        if successes != 1:
            raise ValueError("并发首次访问未实现恰好一次提交")
        ledger.append(event(binding, "outputs_sealed", artifact=artifact.split_sha256, run=config))
        ledger.append(event(binding, "scoring_access", run=config))
        receipt = ledger.receipt(anchor)
        write_new(output / "pilot-access-receipt.json", receipt)
    boundary = Boundary(
        schema_version="p3-private-boundary-v1",
        owner_uid=0,
        runner_uid=2001,
        scorer_uid=2002,
        engineer_uids=[1001],
        privileged_engineering_access_absent_record_sha256=artifact.split_sha256,
    )
    write_new(output / "pilot-boundary.json", boundary.model_dump(mode="json"))
    # 当前 Windows 工程机应在正文打开前拒绝。这个拒绝不代表 Linux 私有环境部署成功。
    if sys.platform == "win32":
        run = subprocess.run(
            [
                sys.executable,
                "scripts/p3_seal_holdout.py",
                "seal",
                "--root",
                str(output),
                "--boundary",
                str(output / "pilot-boundary.json"),
                "--gold",
                str(output / "never-read.json"),
            ],
            cwd=ROOT,
            capture_output=True,
            encoding="utf-8",
        )
        denial = json.loads(run.stdout)
        if run.returncode != 1 or denial.get("error_type") != "PermissionError":
            raise ValueError("工程环境没有在私有正文读取前拒绝")
        write_new(output / "private-entry-denied.json", denial)
        results["private_entry"] = {"exit_code": 1, "expected": 1}
    result = {
        "status": "public_pilot_and_durable_ledger_verified",
        "commands": results,
        "unique_documents": artifact.audit["unique_documents"],
        "document_split_counts": {
            s: artifact.audit["matrix"][s]["documents"] for s in ("train", "dev", "holdout")
        },
        "registered_public_questions": len(artifact.questions),
        "required_groups": sum(len(q.evidence_spaces) for q in artifact.questions),
        "qualified_holdout_documents": artifact.audit["qualified_holdout_documents_declared"],
        "holdout_minimum": artifact.audit["holdout_minimum"],
        "concurrent_attempts": 16,
        "committed_candidate_events": successes,
        "pilot_receipt": receipt,
        "live_posix_private_environment_verified": False,
        "formal_holdout_consumptions": 0,
        "task4_formal_ready": False,
        "formal_acceptance": False,
    }
    write_new(output / "summary.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(probe(args.output_dir), ensure_ascii=False, indent=2))
