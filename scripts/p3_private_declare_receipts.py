"""负责人侧：把负例探针收据摘要写进逐条负例文件的 corpus_predicate_receipt_sha256。

仅声明判定为 verified 的收据；拒绝覆盖已有声明；事务式执行（先全量暂存校验、
再原子替换、完成后复验 control 内容与复核绑定未变）；原始 21 个文件先备份。
stdout 与记录只含计数、control_id 与哈希，不含问句、答案或正文。
工程侧不代签——机器判定不足的条目走负责人 semantic-review 后另行声明。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from scripts.p3_gold_contract import NegativeControl, canonical_sha256, content_sha256
from scripts.p3_split_gold import write_new

DECLARATION_FIELD = "corpus_predicate_receipt_sha256"


class PrivateDeclarationError(ValueError):
    """固定安全错误码；CLI 只回显码，不回显凭证或私有内容。"""

    def __init__(self, code: str):
        if code not in {
            "private_declaration_receipts_invalid",
            "private_declaration_item_unreadable",
            "private_declaration_already_declared_never_overwrite",
            "private_declaration_control_binding_drift",
            "private_declaration_unverified_receipt_never_declare",
            "private_declaration_stage_failed",
            "private_declaration_post_verify_failed",
            "private_declaration_workspace_invalid",
            "private_output_exists_never_overwrite",
        }:
            raise ValueError("invalid_private_declaration_error_code")
        self.code = code
        super().__init__(code)


def load_receipts(path: Path) -> dict[str, dict[str, Any]]:
    data = json.loads(path.read_bytes())
    records = data["records"] if isinstance(data, dict) else data
    result: dict[str, dict[str, Any]] = {}
    for record in records:
        control_id = record.get("control_id")
        digest = record.get("receipt_sha256")
        if not control_id or not digest:
            raise PrivateDeclarationError("private_declaration_receipts_invalid")
        result[control_id] = record
    return result


def scan_items(workspace: Path) -> dict[str, tuple[Path, dict[str, Any], NegativeControl]]:
    """control_id -> (文件路径, 原始条目, 解析后的 control)。"""
    items: dict[str, tuple[Path, dict[str, Any], NegativeControl]] = {}
    for path in sorted(workspace.glob("owner-negative-*.json")):
        try:
            item = json.loads(path.read_bytes())
            control = NegativeControl.model_validate(item["control"])
        except (OSError, KeyError, ValueError) as exc:
            raise PrivateDeclarationError("private_declaration_item_unreadable") from exc
        if control.control_id in items:
            raise PrivateDeclarationError("private_declaration_workspace_invalid")
        items[control.control_id] = (path, item, control)
    if not items:
        raise PrivateDeclarationError("private_declaration_workspace_invalid")
    return items


def declare(output: Path, workspace: Path, receipts_path: Path) -> dict[str, Any]:
    receipts = load_receipts(receipts_path)
    items = scan_items(workspace)
    verified = {
        control_id: record
        for control_id, record in receipts.items()
        if record.get("verdict") == "verified"
    }
    unverified = sorted(set(receipts) - set(verified))
    unknown = sorted(set(verified) - set(items))
    plan: list[tuple[Path, dict[str, Any], str, str]] = []
    already: list[str] = []
    for control_id in sorted(set(verified) & set(items)):
        path, item, control = items[control_id]
        record = verified[control_id]
        if item.get(DECLARATION_FIELD) is not None:
            already.append(control_id)
            continue
        control_sha256 = canonical_sha256(control.model_dump(mode="json"))
        if record.get("control_sha256") != control_sha256:
            raise PrivateDeclarationError("private_declaration_control_binding_drift")
        staged = dict(item)
        staged[DECLARATION_FIELD] = record["receipt_sha256"]
        plan.append((path, staged, control_id, control_sha256))
    backup = output / "backup"
    staged_dir = output / "staged"
    backup.mkdir(parents=True)
    staged_dir.mkdir(parents=True)
    replaced: list[dict[str, Any]] = []
    try:
        for path, staged, _control_id, _control_sha256 in plan:
            original = path.read_bytes()
            (backup / path.name).write_bytes(original)
            (staged_dir / path.name).write_bytes(
                (json.dumps(staged, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            )
        for path, staged, control_id, control_sha256 in plan:
            # 临时文件必须落在目标目录内（同一文件系统）：os.replace 不能跨设备。
            # 模式随原文件（私有条目 0600）——容器 umask 会把它变成 0644。
            body = (json.dumps(staged, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            mode = stat.S_IMODE(path.stat().st_mode)
            tmp = path.with_name(path.name + ".declare-tmp")
            tmp.write_bytes(body)
            tmp.chmod(mode)
            os.replace(tmp, path)
            replaced.append(
                {
                    "control_id": control_id,
                    "file": path.name,
                    "control_sha256": control_sha256,
                    "declared": staged[DECLARATION_FIELD],
                }
            )
        # 完成后复验：control 内容与复核绑定必须原样。
        for record in replaced:
            path = workspace / record["file"]
            item = json.loads(path.read_bytes())
            control = NegativeControl.model_validate(item["control"])
            if canonical_sha256(control.model_dump(mode="json")) != record["control_sha256"]:
                raise PrivateDeclarationError("private_declaration_post_verify_failed")
            review = item.get("review") or {}
            if review.get("content_sha256") != record["control_sha256"]:
                raise PrivateDeclarationError("private_declaration_post_verify_failed")
    except Exception:
        for record in replaced:  # 尽力恢复，禁止半程状态。
            source = backup / record["file"]
            if source.is_file():
                shutil.copyfile(source, workspace / record["file"])
        raise
    result = {
        "status": "private_predicate_receipts_declared",
        "declared": len(replaced),
        "already_declared": len(already),
        "unverified_never_declared": unverified,
        "unknown_receipts_skipped": unknown,
        "workspace": workspace.name,
        "receipts_sha256": content_sha256(receipts_path.read_bytes()),
        "backup": "backup/",
        "engineering_read": False,
        "formal_acceptance": False,
    }
    write_new(output / "declaration.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--receipts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise PrivateDeclarationError("private_output_exists_never_overwrite")
        args.output.mkdir(parents=True)
        result = declare(args.output, args.workspace, args.receipts)
    except Exception as exc:  # noqa: BLE001 — 不回显凭证或私有内容。
        print(
            json.dumps(
                {
                    "status": "private_declaration_failed",
                    "error_type": type(exc).__name__,
                    "error_code": exc.code
                    if isinstance(exc, PrivateDeclarationError)
                    else "unclassified",
                    "engineering_read": False,
                    "formal_acceptance": False,
                }
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
