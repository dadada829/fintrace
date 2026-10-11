"""公开重建完成后的串行向量、独立审计、绑定、负例前提与 202 真检索。"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from scripts.p3_gold_contract import content_sha256
from scripts.p3_public_runtime import ACTIVE
from scripts.p3_split_gold import write_new


def execute(
    directory: Path,
    script: str,
    arguments: list[str],
    *,
    preserve_incomplete_binding: bool = False,
) -> dict[str, Any]:
    command = [sys.executable, str(ROOT / "scripts" / script), *arguments]
    executed_sha256 = content_sha256((ROOT / "scripts" / script).read_bytes())
    log = directory / (script.removesuffix(".py") + ".log")
    print(json.dumps({"status": "stage_started", "script": script}), flush=True)
    with log.open("xb") as stream:
        result = subprocess.run(
            command,
            cwd=ROOT,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=False,
        )
    receipt = {
        "script": script,
        "arguments": arguments,
        "exit_code": result.returncode,
        "source_sha256": executed_sha256,
    }
    write_new(directory / (script.removesuffix(".py") + "-exit.json"), receipt)
    if content_sha256((ROOT / "scripts" / script).read_bytes()) != executed_sha256:
        raise ValueError("public_rebuild_child_source_changed_during_execution")
    print(
        json.dumps({"status": "stage_exited", "script": script, "exit_code": result.returncode}),
        flush=True,
    )
    if result.returncode == 2 and preserve_incomplete_binding:
        # 绑定工具用 2 表示已完成回读但有来源缺口；160 分母完整保留供工程预验收。
        bound = json.loads((directory / "binding/binding.json").read_bytes())
        if bound["status"] != "public_binding_incomplete" or bound["questions"] != 160:
            raise ValueError("public_rebuild_incomplete_binding_receipt_invalid")
    elif result.returncode:
        raise ValueError("public_rebuild_child_stage_failed")
    return receipt


def finish(
    directory: Path, *, preparation_only: bool = False, source_corrections: Path | None = None
) -> dict[str, Any]:
    if ACTIVE.name not in {
        "public-v2-20261011",
        "public-v3-sourcefix-20261011",
        "public-v4-complete-source-20261011",
    }:
        raise ValueError("public_rebuild_finish_requires_new_registered_runtime")
    ingestion_exit = json.loads((directory / "ingestion-exit.json").read_bytes())
    if ingestion_exit["exit_code"] != 0:
        raise ValueError("public_rebuild_ingestion_did_not_exit_successfully")
    ingested = json.loads((directory / "ingestion/ingestion.json").read_bytes())
    if ingested["status"] != "public_production_ingestion_complete" or ingested["documents"] != 24:
        raise ValueError("public_rebuild_production_incomplete")
    steps = []
    steps.append(
        execute(
            directory,
            "p3_public_vector_reuse.py",
            [
                "--ingestion",
                str(directory / "ingestion"),
                "--output",
                str(directory / "vector-reuse"),
            ],
        )
    )
    steps.append(
        execute(
            directory,
            "p3_public_vector_reuse_audit.py",
            [
                "--reuse",
                str(directory / "vector-reuse"),
                "--output",
                str(directory / "vector-audit.json"),
            ],
        )
    )
    steps.append(
        execute(
            directory,
            "p3_public_embeddings.py",
            ["--ingestion", str(directory / "ingestion"), "--output", str(directory / "embedding")],
        )
    )
    binding_arguments = ["--output", str(directory / "binding")]
    if source_corrections is not None:
        binding_arguments += ["--source-corrections", str(source_corrections)]
    steps.append(
        execute(
            directory,
            "p3_public_binding.py",
            binding_arguments,
            preserve_incomplete_binding=True,
        )
    )
    binding = directory / "binding"
    with (binding / "producer.json").open("xb") as stream:
        stream.write((directory / "ingestion/producer.json").read_bytes())
    hashes = {
        p.name: content_sha256(p.read_bytes()) for p in sorted(binding.iterdir()) if p.is_file()
    }
    write_new(binding / "files.sha256.json", hashes)
    negative_args = ["--output", str(directory / "negatives")]
    if ACTIVE.name in {"public-v3-sourcefix-20261011", "public-v4-complete-source-20261011"}:
        negative_args += [
            "--semantic-review",
            str(ROOT / "docs/review/2026-10-11-p3-five-negative-semantic-evidence"),
        ]
    steps.append(execute(directory, "p3_public_negatives.py", negative_args))
    if not preparation_only:
        steps.append(
            execute(
                directory,
                "p3_public_preaccept.py",
                ["--binding", str(binding), "--output", str(directory / "preaccept")],
            )
        )
    result = {
        "status": "public_rebuild_preparation_complete"
        if preparation_only
        else "public_rebuild_and_current_preaccept_complete",
        "steps": steps,
        "private_holdout_read": False,
        "formal_acceptance": False,
    }
    write_new(directory / ("preparation.json" if preparation_only else "finish.json"), result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--preparation-only", action="store_true", help="绑定后停止，供阶段提交")
    parser.add_argument("--source-corrections", type=Path)
    args = parser.parse_args()
    try:
        result = finish(
            args.directory,
            preparation_only=args.preparation_only,
            source_corrections=args.source_corrections,
        )
    except Exception as exc:  # noqa: BLE001 — 不回显数据库/模型凭证。
        print(
            json.dumps(
                {"status": "public_rebuild_finish_failed", "error_type": type(exc).__name__}
            ),
            flush=True,
        )
        return 1
    print(json.dumps({"status": result["status"]}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
