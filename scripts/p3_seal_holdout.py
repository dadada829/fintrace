"""Task 4 独立负责人入口；工程环境不得凭 --operator 冒充，标准输出只含匿名收据。"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from typing import Literal

from pydantic import Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.p3_gold_contract import (
    AccessManifest,
    Digest,
    GoldManifest,
    StrictModel,
    Text,
    canonical_sha256,
    content_sha256,
    load_gold,
    read_json,
)
from scripts.p3_protocol_contract import ProtocolGates
from scripts.p3_quote_contract import load_frozen_contract
from scripts.p3_seal_contract import (
    AccessEvent,
    AccessLedger,
    Boundary,
    private_path,
    require_owner,
)
from scripts.p3_split_contract import DocumentPlan, audit_registry, register_gold, split_readiness
from scripts.p3_split_gold import write_new


class RunBinding(StrictModel):
    schema_version: Literal["p3-private-run-binding-v1"]
    snapshot_sha256: Digest
    protocol_sha256: Digest
    corpus_sha256: Digest
    candidate_matrix_sha256: Digest
    processor_config_sha256: Digest
    validated_guard_receipt_sha256: Digest


class GuidelineReceipt(StrictModel):
    schema_version: Literal["p3-guideline-pilot-receipt-v1"]
    status: Literal["reviewed"]
    train_dev_questions: int = Field(ge=50)
    independently_reviewed_artifact_sha256: Digest


class GuardReceipt(StrictModel):
    schema_version: Literal["p3-private-live-guard-receipt-v1"]
    status: Literal["validated"]
    corpus_sha256: Digest
    processor_config_sha256: Digest
    read_only_snapshot_verified: Literal[True]
    live_probe_artifact_sha256: Digest


class CandidateQuery(StrictModel):
    gold_id: Text
    query: Text
    allowed_document_ids: list[Text] = Field(min_length=1)


class CandidateInput(StrictModel):
    schema_version: Literal["p3-private-candidate-input-v1"]
    requests: list[CandidateQuery] = Field(min_length=1)


def candidate_input(gold: GoldManifest) -> CandidateInput:
    rows = [
        CandidateQuery(
            gold_id=c.gold_id, query=c.query, allowed_document_ids=c.allowed_document_ids
        )
        for c in gold.cases
    ]
    rows.extend(
        CandidateQuery(gold_id=c.control_id, query=c.query, allowed_document_ids=c.document_ids)
        for c in gold.negative_controls
    )
    return CandidateInput(schema_version="p3-private-candidate-input-v1", requests=rows)


def policy_sha256(protocol: ProtocolGates) -> str:
    """政策与数据绑定分开：seal 自身摘要不能通过 protocol bindings 反向引用自己。"""

    def policy(value: object) -> object:
        if isinstance(value, dict):
            return {
                key: policy(item)
                for key, item in value.items()
                if key != "bindings" and not key.endswith("_sha256")
            }
        if isinstance(value, list):
            return [policy(item) for item in value]
        return value

    return canonical_sha256(policy(protocol.model_dump(mode="json")))


def owner_file(root: Path, path: Path) -> bytes:
    if any(
        p.is_symlink() for p in (path, *path.parents) if p.is_relative_to(root)
    ) or not path.resolve().is_relative_to(root):
        raise PermissionError("私有输入必须位于已登记根目录，禁止链接旁路")
    info = path.stat()
    if not path.is_file() or info.st_uid != 0 or info.st_mode & 0o077:
        raise PermissionError("私有文件必须负责人所有，group/other 不可访问")
    for parent in path.parents:
        if parent == root:
            break
        info = parent.stat()
        if info.st_uid != 0 or info.st_mode & 0o077:
            raise PermissionError("负责人私有输入的父目录权限不符")
    return path.read_bytes()


def event(
    binding: dict,
    kind: str,
    *,
    artifact: str | None = None,
    run: str | None = None,
    failure: str | None = None,
) -> AccessEvent:
    return AccessEvent.model_validate(
        {
            "batch_id": binding["batch_id"],
            "snapshot_sha256": binding["snapshot_sha256"],
            "holdout_report_keys": binding["holdout_report_keys"],
            "kind": kind,
            "actor": "preparer"
            if kind in ("preparation_access", "inputs_sealed")
            else "scorer"
            if kind == "scoring_access"
            else "broker",
            "artifact_sha256": artifact,
            "run_binding_sha256": run,
            "failure_code": failure,
        }
    )


def publish(namespace: Path, root: Path, name: str, data: bytes, uid: int) -> None:
    directory = private_path(root, name)
    # 中间文件始终留负责人 control 内；消费提交后才交付读权限。
    target = private_path(root, f"{name}/input.json")
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    chown = getattr(os, "chown", None)
    if not callable(chown):
        raise PermissionError("独立角色文件交付只支持登记的 POSIX 环境")
    chown(target, uid, -1)
    chown(directory, uid, -1)
    os.chmod(directory, 0o700)
    # 仅开放专用父目录的穿越位，不开放目录列表或内容；各角色子目录仍为 700。
    for parent in (root, root.parent, namespace):
        os.chmod(parent, 0o711)  # noqa: S103 -- 跨独立 UID 只需穿越，私有内容各自 700/600。


def seal(args: argparse.Namespace, root: Path, boundary: Boundary) -> dict:
    namespace = root
    if not args.batch_id or not re.fullmatch(r"[a-z0-9_-]{1,64}", args.batch_id):
        raise ValueError("批次 ID 须为不含路径分隔符的固定标识")
    global_control = private_path(namespace, "ledger")
    stored = Boundary.model_validate(
        read_json(owner_file(namespace, global_control / "boundary.json"))
    )
    if stored != boundary:
        raise ValueError("不能为新批次换工程/准备/候选/评分身份")
    ledger = AccessLedger(global_control / "access.sqlite")
    if ledger.receipt(args.expected_head)["purpose"] != "formal":
        raise ValueError("pilot 账本不能作为正式私有准备/消费历史")
    root = private_path(namespace, f"batches/{args.batch_id}")
    control = private_path(root, "control")
    if root.exists():
        raise FileExistsError("批次已存在；禁止覆盖账本、输入或凭证")
    protocol_bytes = args.protocol.read_bytes()
    protocol = ProtocolGates.model_validate(read_json(protocol_bytes))
    if protocol.readiness():
        raise ValueError("协议尚未采纳，不能启动正式私有准备")
    plan = DocumentPlan.model_validate(read_json(args.plan.read_bytes()))
    if any(doc.source_sha256 is None for doc in plan.roster.documents):
        raise ValueError("来源摘要未齐，禁止为补 hash 读取工程侧 Holdout")
    selected = {
        key for group in plan.groups if group.split == "holdout" for key in group.document_ids
    }
    if not selected or any(
        doc.qualification is None for doc in plan.roster.documents if doc.document_id in selected
    ):
        raise ValueError("负责人资格/许可/暴露/家族收据未齐")
    metadata_audit = audit_registry(plan, [])
    if metadata_audit["qualified_holdout_documents_declared"] < metadata_audit["holdout_minimum"]:
        raise ValueError("去重 roster 的真正未见文档比例不足 20%")
    # 独立准备必须在 50 条 Train/Dev 指南试点后；这里只接收负责人持有的收据。
    GuidelineReceipt.model_validate(read_json(args.guideline_receipt.read_bytes()))
    quote = load_frozen_contract()
    access_bytes = owner_file(namespace, args.access_manifest)
    access = AccessManifest.model_validate(read_json(access_bytes))
    if access.visibility != "sealed_holdout":
        raise ValueError("负责人私有输入须为 sealed_holdout sidecar")
    # 先检查文件所有者/权限而不读正文；prepare 事件须先于 load_gold。
    if args.gold.is_symlink() or not args.gold.resolve().is_relative_to(namespace):
        raise PermissionError("Holdout Gold 不在负责人私有根中")
    info = args.gold.stat()
    if info.st_uid != 0 or info.st_mode & 0o077:
        raise PermissionError("Holdout Gold 权限不符")
    snapshot = {
        "document_plan_sha256": plan.fingerprint,
        "protocol_sha256": policy_sha256(protocol),
        "protocol_file_at_preparation_sha256": content_sha256(protocol_bytes),
        "adoption_record_sha256": protocol.adoption.record_sha256,
        "gold_sha256": access.artifact_sha256,
        "boundary_sha256": canonical_sha256(boundary.model_dump(mode="json")),
        "guideline_receipt_sha256": content_sha256(args.guideline_receipt.read_bytes()),
        "quote_contract_sha256": quote["contract_sha256"],
    }
    binding = {
        "batch_id": args.batch_id,
        "snapshot_sha256": canonical_sha256(snapshot),
        "holdout_report_keys": sorted(
            {doc.report_key for doc in plan.roster.documents if doc.document_id in selected}
        ),
        **snapshot,
    }
    private_path(namespace, "batches").mkdir(mode=0o700, exist_ok=True)
    root.mkdir(mode=0o700)
    control.mkdir(mode=0o700)
    for name in ("runner", "scorer"):
        private_path(root, name).mkdir(mode=0o700)
    ledger.append(event(binding, "preparation_access"))
    try:
        gold, digest = load_gold(args.gold, args.access_manifest, operator="project_owner")
        if {doc.document_id for doc in gold.documents} != selected:
            raise ValueError("私有 Gold 与冻结 Holdout 文档范围不完全一致")
        rows = register_gold(plan, gold, digest)
        if len(args.public_gold) != len(args.public_access):
            raise ValueError("公开 Gold 与 sidecar 数量不一致")
        for path, sidecar in zip(args.public_gold, args.public_access, strict=True):
            public, public_hash = load_gold(path, sidecar, operator="engineer")
            rows.extend(register_gold(plan, public, public_hash))
        incomplete = split_readiness(plan, rows)
        if incomplete:
            raise ValueError("题型/切片/200 题/控制分母未齐，不能封存为正式批次")
        raw_gold = owner_file(namespace, args.gold)
        if content_sha256(raw_gold) != digest:
            raise ValueError("私有 Gold 在准备中漂移")
        write_new(control / "requests.json", candidate_input(gold).model_dump(mode="json"))
        write_new(control / "gold.json", read_json(raw_gold))
        write_new(control / "registry.json", [row.model_dump(mode="json") for row in rows])
        binding["requests_sha256"] = content_sha256((control / "requests.json").read_bytes())
        binding["sealed_gold_sha256"] = content_sha256((control / "gold.json").read_bytes())
        binding["audit"] = audit_registry(plan, rows)
        write_new(control / "batch.json", binding)
        write_new(control / "boundary.json", boundary.model_dump(mode="json"))
        ledger.append(
            event(
                binding,
                "inputs_sealed",
                artifact=content_sha256((control / "batch.json").read_bytes()),
            )
        )
    except (OSError, ValueError, TypeError):
        ledger.append(event(binding, "failed", failure="preparation_failed"))
        raise
    return {
        "status": "private_inputs_sealed",
        "audit": binding["audit"],
        "live_private_isolation_verified": False,
        "isolation_boundary": "local_uid_mode_checked_external_privileged_access_receipt_required",
        "receipt": ledger.receipt(),
        "formal_acceptance": False,
    }


def access(args: argparse.Namespace, root: Path, boundary: Boundary) -> dict:
    namespace = root
    global_control = private_path(namespace, "ledger")
    ledger = AccessLedger(global_control / "access.sqlite")
    if ledger.receipt(args.expected_head)["purpose"] != "formal":
        raise ValueError("pilot 账本不能开放正式候选/评分")
    if args.command == "receipt":
        return ledger.receipt(args.expected_head)
    if not args.batch_id or not re.fullmatch(r"[a-z0-9_-]{1,64}", args.batch_id):
        raise ValueError("缺合法批次 ID")
    root = private_path(namespace, f"batches/{args.batch_id}")
    control = private_path(root, "control")
    binding = read_json(owner_file(root, control / "batch.json"))
    if not isinstance(binding, dict):
        raise ValueError("批次封存记录损坏")
    stored = Boundary.model_validate(read_json(owner_file(root, control / "boundary.json")))
    if stored != boundary:
        raise ValueError("批次准备后不允许换角色")
    if args.command == "fail":
        ledger.append(event(binding, "failed", failure=args.reason))
        return ledger.receipt()
    run_bytes = owner_file(namespace, args.run_binding)
    run = RunBinding.model_validate(read_json(run_bytes))
    protocol_bytes = args.protocol.read_bytes()
    protocol = ProtocolGates.model_validate(read_json(protocol_bytes))
    if protocol.readiness(require_bindings=True) or (
        run.snapshot_sha256 != binding["snapshot_sha256"]
        or run.protocol_sha256 != binding["protocol_sha256"]
        or policy_sha256(protocol) != binding["protocol_sha256"]
        or protocol.adoption.record_sha256 != binding["adoption_record_sha256"]
        or protocol.bindings.sealed_input_manifest_sha256
        != content_sha256((control / "batch.json").read_bytes())
        or protocol.bindings.candidate_matrix_sha256 != run.candidate_matrix_sha256
        or protocol.bindings.producer_model_config_sha256 != run.processor_config_sha256
    ):
        raise ValueError("冻结协议/候选矩阵/生产 binding 未齐或漂移")
    guard = owner_file(namespace, args.guard_receipt)
    proof = GuardReceipt.model_validate(read_json(guard))
    if content_sha256(guard) != run.validated_guard_receipt_sha256 or (
        proof.corpus_sha256 != run.corpus_sha256
        or proof.processor_config_sha256 != run.processor_config_sha256
    ):
        raise ValueError("Task 6 实库 guard 收据未验证，不开放私有输入")
    run_hash = content_sha256(run_bytes)
    if args.command == "candidate":
        ledger.append(event(binding, "candidate_consumed", run=run_hash))
        data = owner_file(root, control / "requests.json")
        if content_sha256(data) != binding["requests_sha256"]:
            raise ValueError("候选请求输入漂移")
        CandidateInput.model_validate(read_json(data))
        publish(namespace, root, "runner", data, boundary.runner_uid)
    elif args.command == "outputs":
        path = private_path(root, "runner/outputs.json")
        if not path.is_file() or path.stat().st_uid != boundary.runner_uid:
            raise PermissionError("候选输出来源角色不符")
        data = path.read_bytes()
        # 封存副本留 control；评分不读可变的 runner 输出。
        descriptor = os.open(control / "outputs.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        ledger.append(event(binding, "outputs_sealed", artifact=content_sha256(data), run=run_hash))
    elif args.command == "score":
        ledger.append(event(binding, "scoring_access", run=run_hash))
        data = owner_file(root, control / "gold.json")
        if content_sha256(data) != binding["sealed_gold_sha256"]:
            raise ValueError("评分 Gold 漂移")
        outputs = owner_file(root, control / "outputs.json")
        if content_sha256(outputs) != ledger.sealed_output_sha256(binding["batch_id"]):
            raise ValueError("评分输出与同批次封存输出不符")
        score_input = {
            "schema_version": "p3-private-scoring-input-v1",
            "gold": read_json(data),
            "candidate_outputs": read_json(outputs),
        }
        body = (json.dumps(score_input, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        publish(namespace, root, "scorer", body, boundary.scorer_uid)
    return ledger.receipt()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=("init", "seal", "candidate", "outputs", "score", "fail", "receipt")
    )
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--boundary", type=Path, required=True)
    parser.add_argument(
        "--protocol", type=Path, default=ROOT / "docs/evaluation/p3/lexical-ab-gates-v1.json"
    )
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--gold", type=Path)
    parser.add_argument("--access-manifest", type=Path)
    parser.add_argument("--guideline-receipt", type=Path)
    parser.add_argument("--public-gold", type=Path, action="append", default=[])
    parser.add_argument("--public-access", type=Path, action="append", default=[])
    parser.add_argument("--batch-id", type=str)
    parser.add_argument("--run-binding", type=Path)
    parser.add_argument("--guard-receipt", type=Path)
    parser.add_argument(
        "--reason",
        choices=("preparation_failed", "candidate_failed", "scoring_failed", "evaluation_invalid"),
    )
    parser.add_argument("--expected-head")
    args = parser.parse_args()
    try:
        boundary = Boundary.model_validate(read_json(args.boundary.read_bytes()))
        root = require_owner(args.root, boundary)  # 在 Gold/请求/评分输入读取前拒绝工程环境。
        if args.command not in ("init", "receipt") and args.expected_head is None:
            raise ValueError("须绑定已对外封存的账本链头；不把新空账本冒充旧历史")
        if args.command == "seal" and any(
            getattr(args, name) is None
            for name in ("plan", "gold", "access_manifest", "guideline_receipt", "batch_id")
        ):
            raise ValueError("私有准备参数缺失")
        if args.command in ("candidate", "outputs", "score") and (
            args.run_binding is None or args.guard_receipt is None
        ):
            raise ValueError("正式访问缺候选冻结或 live guard 收据")
        if args.command == "init":
            directory = private_path(root, "ledger")
            directory.mkdir(mode=0o700)
            write_new(directory / "boundary.json", boundary.model_dump(mode="json"))
            ledger = AccessLedger(directory / "access.sqlite")
            ledger.create("formal")
            result = ledger.receipt()
        else:
            result = (
                seal(args, root, boundary)
                if args.command == "seal"
                else access(args, root, boundary)
            )
        code = 0
    except (OSError, ValueError, TypeError, AttributeError, sqlite3.Error) as exc:
        result = {
            "status": "private_entry_denied",
            "error_type": type(exc).__name__,
            "formal_acceptance": False,
        }
        code = 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
