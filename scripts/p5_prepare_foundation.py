"""P5.1：只读导出公开副本，或完全离线重放契约/盘点；不初始化模型客户端。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import dotenv_values
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.diligence import contracts, datasets, protocol
from app.diligence.contracts import AnalysisScope, DecimalPolicy, SnapshotArtifact
from app.diligence.datasets import DatasetManifest
from app.diligence.inventory import initial_label_feasibility, inspect_snapshot
from app.diligence.protocol import ResourcePolicy
from app.diligence.snapshot import read_snapshot
from app.rules.catalog import rule_catalog
from app.runs.isolation import EnvironmentBinding


def _write(path: Path, payload: bytes) -> None:
    """同一路径重放必须内容一致；失败不得覆盖既有证据。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError(f"输出已存在且内容冲突：{path.name}")
        return
    with path.open("xb") as stream:
        stream.write(payload)


def _json(value: Any) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode()


async def prepare(args: argparse.Namespace) -> dict[str, Any]:
    resources = ResourcePolicy.model_validate_json(args.resources.read_bytes())
    dataset = DatasetManifest.model_validate_json(args.dataset_manifest.read_bytes())
    originals: tuple[tuple[str, bytes], ...] = ()
    if args.snapshot:
        resources.check("snapshot_bytes", args.snapshot.stat().st_size)
        artifact = SnapshotArtifact.model_validate_json(args.snapshot.read_bytes())
        candidate_count = len(artifact.snapshot.facts) + len(artifact.snapshot.gaps)
    else:
        if not args.copy_dir or not args.scope or not args.decimal_policy:
            raise ValueError("导出需要 --copy-dir、--scope、--decimal-policy")
        analysis = AnalysisScope.model_validate_json(args.scope.read_bytes())
        decimal_policy = DecimalPolicy.model_validate_json(args.decimal_policy.read_bytes())
        binding = EnvironmentBinding.model_validate_json(
            (args.copy_dir / "reader-binding.json").read_bytes()
        )
        copied = json.loads((args.copy_dir / "copy.json").read_bytes())
        draft = json.loads((args.copy_dir / "retrieval-manifest.draft.json").read_bytes())
        if draft["reader"] != binding.model_dump(mode="json") or not {
            str(d.doc_id) for d in analysis.documents
        } <= set(draft["allowed_doc_ids"]):
            raise ValueError("来源清单绑定或文档范围不一致")
        private = (ROOT / copied["credentials_file"]).resolve(strict=True)
        if not private.is_relative_to((ROOT / "backend/var/p4-reader").resolve()):
            raise ValueError("凭据必须位于已登记副本的私有目录")
        dsn = dotenv_values(private).get("FINTRACE_RUNS_RETRIEVAL_DATABASE_URL")
        if not dsn:
            raise ValueError("缺少只读副本凭据；禁止回退到共享环境")
        engine = create_async_engine(
            dsn,
            connect_args={
                "server_settings": {
                    "search_path": ",".join(binding.search_path),
                    "default_transaction_read_only": "on",
                }
            },
        )
        try:
            result = await read_snapshot(
                async_sessionmaker(engine, expire_on_commit=False, autoflush=False),
                binding=binding,
                analysis=analysis,
                parser_version=draft["parser_version"],
                decimal_policy=decimal_policy,
                resources=resources,
            )
            artifact, originals, candidate_count = (
                result.artifact,
                result.originals,
                result.candidate_count,
            )
        finally:
            await engine.dispose()
    # 数据集声明与实际冻结文档必须一致，不能导出未登记文档或将已读内容称为未见。
    by_doc = {d.doc_id: d for d in dataset.documents}
    for doc in artifact.snapshot.analysis.documents:
        declared = by_doc.get(doc.doc_id)
        if (
            declared is None
            or declared.file_sha256 != doc.file_sha256
            or declared.split == "holdout"
        ):
            raise ValueError("开发导出文档必须已登记且不能消费 holdout")
    resources.check("documents", len(artifact.snapshot.analysis.documents))
    resources.check("facts", len(artifact.snapshot.facts) + len(artifact.snapshot.gaps))
    resources.check(
        "text_bytes", sum(len(f.source.raw_text.encode()) for f in artifact.snapshot.facts)
    )
    coverage = inspect_snapshot(artifact.snapshot)
    files = {
        "snapshot.json": _json(artifact.model_dump(mode="json")),
        "coverage.json": _json([r.model_dump(mode="json") for r in coverage]),
        "rules.json": _json([r.model_dump(mode="json") for r in rule_catalog()]),
        "labels.json": _json([r.model_dump(mode="json") for r in initial_label_feasibility()]),
        "dataset.json": _json(dataset.model_dump(mode="json")),
        "resources.json": _json(resources.model_dump(mode="json")),
    }
    resources.check("snapshot_bytes", len(files["snapshot.json"]))
    for module in (contracts, datasets, protocol):
        for name, model in vars(module).items():
            if (
                isinstance(model, type)
                and issubclass(model, contracts.FrozenContract)
                and model.__module__ == module.__name__
            ):
                files[f"schemas/{name}.json"] = _json(model.model_json_schema(mode="serialization"))
    for file_hash, source in originals:
        files[f"sources/{file_hash}.bin"] = source
    manifest = {
        "schema_version": "p5-foundation-preparation-v1",
        "snapshot_sha256": artifact.snapshot_sha256,
        "resource_policy_sha256": resources.sha256,
        "dataset_sha256": dataset.sha256,
        "candidate_facts": candidate_count,
        "qualified_facts": len(artifact.snapshot.facts),
        "rejected_facts": len(artifact.snapshot.gaps),
        "rule_definitions": len(coverage),
        "rules_with_inputs": sum(r.input_ready for r in coverage),
        "rules_implemented": 0,
        "dataset_readiness_gaps": dataset.readiness_gaps(),
        "reviewed_gold_labels": 0,
        "model_api_calls": 0,
        "private_holdout_read": False,
        "files": {
            name: hashlib.sha256(payload).hexdigest() for name, payload in sorted(files.items())
        },
    }
    for name, payload in files.items():
        _write(args.output / name, payload)
    _write(args.output / "manifest.json", _json(manifest))
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, help="冻结快照离线重放，不连接数据库")
    parser.add_argument("--copy-dir", type=Path)
    parser.add_argument("--scope", type=Path)
    parser.add_argument("--decimal-policy", type=Path)
    parser.add_argument("--resources", type=Path, required=True)
    parser.add_argument("--dataset-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.snapshot and any((args.copy_dir, args.scope, args.decimal_policy)):
        parser.error("离线重放与数据库导出参数互斥")
    result = asyncio.run(prepare(args))
    print(json.dumps({k: v for k, v in result.items() if k != "files"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
