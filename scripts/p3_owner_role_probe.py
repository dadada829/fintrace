"""负责人 POSIX 公开 pilot：实际不同 UID、交付权限、并发先消费后读；不读真实 Holdout。"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.p3_gold_contract import canonical_sha256, content_sha256, load_gold
from scripts.p3_quote_contract import load_frozen_contract
from scripts.p3_seal_contract import AccessLedger, private_path
from scripts.p3_seal_holdout import candidate_input, event, publish


def posix_call(name: str, *args: object) -> Any:
    function = getattr(os, name, None)
    if not callable(function):
        raise PermissionError("POSIX 身份切换函数不可用")
    return function(*args)


def role_access(uid: int, gid: int, paths: list[Path]) -> list[bool]:
    """子进程实际丢弃附加组及 UID，父进程权限不会随探针改变。"""
    reader, writer = os.pipe()
    process = posix_call("fork")
    if process == 0:
        try:
            os.close(reader)
            posix_call("setgroups", [])
            posix_call("setgid", gid)
            posix_call("setuid", uid)
            result = [os.access(path, os.R_OK) for path in paths]
            os.write(writer, json.dumps(result).encode())
            os._exit(0)
        except OSError:
            os._exit(1)
    os.close(writer)
    with os.fdopen(reader, "rb") as stream:
        raw = stream.read()
    _, status = os.waitpid(process, 0)
    if status != 0:
        raise PermissionError("实际角色切换失败")
    values = json.loads(raw)
    if (
        not isinstance(values, list)
        or len(values) != len(paths)
        or any(type(value) is not bool for value in values)
    ):
        raise ValueError("角色探针收据不符")
    return values


def roles() -> dict[str, tuple[int, int]]:
    if os.name != "posix" or getattr(os, "geteuid", lambda: -1)() != 0:
        raise PermissionError("只能由独立负责人在 POSIX root 下执行公开 pilot")
    pwd = importlib.import_module("pwd")
    values = {
        name: pwd.getpwnam(name)
        for name in ("fintrace-engineer", "fintrace-runner", "fintrace-scorer")
    }
    if len({row.pw_uid for row in values.values()}) != 3 or any(
        row.pw_uid == 0 for row in values.values()
    ):
        raise PermissionError("角色 UID 必须独立且非 root")
    return {name: (int(row.pw_uid), int(row.pw_gid)) for name, row in values.items()}


def probe(root: Path) -> dict:
    accounts = roles()  # 在打开任何 Gold 前验证真实账号。
    if (
        not root.is_absolute()
        or root == Path("/")
        or any(p.is_symlink() for p in (root, *root.parents))
    ):
        raise PermissionError("pilot 专用根路径不符")
    info = root.stat()
    if info.st_uid != 0 or info.st_mode & 0o077:
        raise PermissionError("pilot 根须为负责人所有的 700")
    ledger_dir = private_path(root, "ledger")
    ledger_dir.mkdir(mode=0o700)  # 拒绝重建已有账本。
    ledger = AccessLedger(ledger_dir / "access.sqlite")
    ledger.create("pilot")
    batch = private_path(root, "batches/public-pilot")
    for path in (root / "batches", batch, batch / "control", batch / "runner", batch / "scorer"):
        path.mkdir(mode=0o700)
    quote_proof = load_frozen_contract()
    gold_path = ROOT / "backend/tests/fixtures/p3/public-gold-v2.json"
    gold, _ = load_gold(
        gold_path,
        ROOT / "backend/tests/fixtures/p3/public-gold-v2.access.json",
        operator="engineer",
    )
    if any(doc.exposure != "seen" or doc.split == "holdout" for doc in gold.documents):
        raise ValueError("本探针只允许已见公开数据")
    gold_bytes = gold_path.read_bytes()
    requests = (
        json.dumps(candidate_input(gold).model_dump(mode="json"), ensure_ascii=False) + "\n"
    ).encode()
    binding = {
        "batch_id": "public-pilot",
        "snapshot_sha256": content_sha256(gold_bytes),
        "holdout_report_keys": sorted(
            {
                canonical_sha256(["public_seen_pilot", doc.document_id, doc.source_sha256])
                for doc in gold.documents
            }
        ),
    }
    ledger.append(event(binding, "preparation_access"))
    ledger.append(event(binding, "inputs_sealed", artifact=content_sha256(gold_bytes)))
    candidate_file, score_file = batch / "runner/input.json", batch / "scorer/input.json"
    control_file = batch / "control/public-gold.json"
    control_file.write_bytes(gold_bytes)
    os.chmod(control_file, 0o600)
    before = {
        name: role_access(*principal, [candidate_file, score_file, control_file, ledger.path])
        for name, principal in accounts.items()
    }
    run = canonical_sha256({"purpose": "public-role-pilot", "requests": content_sha256(requests)})

    def consume(_: int) -> bool:
        try:
            ledger.append(event(binding, "candidate_consumed", run=run))
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        consumed = sum(pool.map(consume, range(16)))
    if consumed != 1:
        raise ValueError("并发首次消费不是一次")
    publish(root, batch, "runner", requests, accounts["fintrace-runner"][0])
    output = (
        json.dumps({"purpose": "public-pilot-no-ranker", "requests": len(gold.cases)}) + "\n"
    ).encode()
    outputs_file = batch / "control/outputs.json"
    outputs_file.write_bytes(output)
    os.chmod(outputs_file, 0o600)
    ledger.append(event(binding, "outputs_sealed", artifact=content_sha256(output), run=run))
    after_candidate = {
        name: role_access(*principal, [candidate_file, score_file, control_file, ledger.path])
        for name, principal in accounts.items()
    }
    ledger.append(event(binding, "scoring_access", run=run))
    sealed_output = outputs_file.read_bytes()
    if content_sha256(sealed_output) != ledger.sealed_output_sha256("public-pilot"):
        raise ValueError("评分输出封存绑定不符")
    scoring = (
        json.dumps(
            {
                "gold": json.loads(control_file.read_bytes()),
                "candidate_outputs": json.loads(sealed_output),
            },
            ensure_ascii=False,
        )
        + "\n"
    ).encode()
    publish(root, batch, "scorer", scoring, accounts["fintrace-scorer"][0])
    after_score = {
        name: role_access(*principal, [candidate_file, score_file, control_file, ledger.path])
        for name, principal in accounts.items()
    }
    expected = {
        "fintrace-engineer": [False, False, False, False],
        "fintrace-runner": [True, False, False, False],
        "fintrace-scorer": [False, True, False, False],
    }
    if (
        any(any(value) for value in before.values())
        or after_score != expected
        or after_candidate["fintrace-scorer"][1]
    ):
        raise PermissionError("真实 UID 文件隔离不符")
    return {
        "schema_version": "p3-owner-role-pilot-receipt-v1",
        "purpose": "public_seen_pilot",
        "role_uids": {name: principal[0] for name, principal in accounts.items()},
        "before": before,
        "after_candidate": after_candidate,
        "after_score": after_score,
        "concurrent_attempts": 16,
        "committed_consumptions": consumed,
        "ledger": ledger.receipt(),
        "quote_contract": quote_proof,
        "formal_holdout_consumptions": 0,
        "host_isolation_verified": False,
        "task4_formal_ready": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = probe(args.root)
    except (OSError, ValueError, KeyError) as error:
        print(
            json.dumps(
                {
                    "status": "owner_pilot_denied",
                    "error_type": type(error).__name__,
                    "task4_formal_ready": False,
                }
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
