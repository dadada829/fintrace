"""Task 4 公开入口：分文档先于 Gold 读取；engineer 不读取 sealed Holdout。"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.p3_gold_contract import canonical_sha256, content_sha256, load_gold, read_json
from scripts.p3_protocol_contract import ProtocolGates
from scripts.p3_quote_contract import load_frozen_contract
from scripts.p3_split_contract import (
    DocumentPlan,
    SplitArtifact,
    SplitRoster,
    audit_registry,
    make_document_plan,
    register_gold,
    split_readiness,
)


def write_new(path: Path, value: object) -> None:
    """只创建新版本；不覆盖输入、已冻结文件或符号链接。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    body = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())


def materialize(plan: DocumentPlan, gold_paths: list[Path], access_paths: list[Path]) -> dict:
    if not gold_paths or len(gold_paths) != len(access_paths):
        raise ValueError("每个 Gold 必须配一个访问 sidecar")
    plan = make_document_plan(plan.roster, plan.seed)
    # document plan 已在调用前构建/校验；不会根据抽取成功或题数重新分组。
    quote = load_frozen_contract()
    rows = []
    for path, access in zip(gold_paths, access_paths, strict=True):
        gold, digest = load_gold(path, access, operator="engineer")
        rows.extend(register_gold(plan, gold, digest))
    audit = audit_registry(plan, rows)
    result = {
        "schema_version": "p3-split-v1",
        "status": "draft_inputs_pending",
        "document_plan_sha256": plan.fingerprint,
        "document_plan": plan.model_dump(mode="json"),
        "quote_contract_sha256": quote["contract_sha256"],
        "questions": [row.model_dump(mode="json") for row in sorted(rows, key=lambda r: r.gold_id)],
        "audit": audit,
        "incomplete": split_readiness(plan, rows),
        "task4_formal_ready": False,
        "formal_acceptance": False,
    }
    result["split_sha256"] = canonical_sha256(result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("plan", help="只读来源元数据，先登记文档家族 split")
    create.add_argument("--roster", type=Path, required=True)
    create.add_argument("--seed", type=int, default=20261009)
    create.add_argument("--output", type=Path, required=True)
    audit = commands.add_parser("audit", help="登记公开 Train/Dev 题与各切片固定分母")
    audit.add_argument("--plan", type=Path, required=True)
    audit.add_argument("--gold", type=Path, action="append", required=True)
    audit.add_argument("--access-manifest", type=Path, action="append", required=True)
    audit.add_argument(
        "--protocol", type=Path, default=ROOT / "docs/evaluation/p3/lexical-ab-gates-v1.json"
    )
    audit.add_argument("--formal", action="store_true")
    audit.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.output.exists() or args.output.is_symlink():
            raise FileExistsError("输出必须使用新版本路径")
        if args.command == "plan":
            roster = SplitRoster.model_validate(read_json(args.roster.read_bytes()))
            plan = make_document_plan(roster, args.seed)
            write_new(args.output, plan.model_dump(mode="json"))
            result = {
                "status": "document_plan_registered",
                "document_plan_sha256": plan.fingerprint,
                "source_variants": len(roster.documents),
                "document_families": len(plan.groups),
                "formal_acceptance": False,
            }
            code = 0
        else:
            plan = DocumentPlan.model_validate(read_json(args.plan.read_bytes()))
            artifact = materialize(plan, args.gold, args.access_manifest)
            protocol_bytes = args.protocol.read_bytes()
            protocol = ProtocolGates.model_validate(read_json(protocol_bytes))
            artifact["protocol_sha256"] = content_sha256(protocol_bytes)
            artifact["protocol_ready"] = not protocol.readiness()
            artifact["incomplete"].append("live_private_isolation_not_verified")
            if not artifact["protocol_ready"]:
                artifact["incomplete"].append("protocol_adoption_pending")
            artifact.pop("split_sha256")
            artifact["split_sha256"] = canonical_sha256(artifact)
            artifact = SplitArtifact.model_validate(artifact).model_dump(mode="json")
            write_new(args.output, artifact)
            result = {
                "status": "input_incomplete" if args.formal else "draft_materialized",
                "split_sha256": artifact["split_sha256"],
                "audit": artifact["audit"],
                "incomplete": artifact["incomplete"],
                "task4_formal_ready": False,
                "formal_acceptance": False,
            }
            # 工程入口没有 OS/DB 私有隔离证明；永远不靠 --formal 升格密封资格。
            code = 2 if args.formal else 0
    except (OSError, ValueError, TypeError) as exc:
        result = {
            "status": "invalid_input",
            "error_type": type(exc).__name__,
            "formal_acceptance": False,
        }
        code = 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
