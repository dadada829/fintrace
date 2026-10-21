"""独立 P6 审计锚定进程（ADR-0057 D8）。

应用/worker 对锚点目录只读；签名私钥只允许本进程访问。锚定进程在一致只读
快照中检查候选确实延伸了上次外部可信链头，再签名新序号/内容 hash/前序锚点
摘要；只检查“序号更大”不算，重写历史后加序号不能获签。

命令行：

    python -m app.gating.anchor init        # 生成密钥与独立 genesis
    python -m app.gating.anchor publish     # 发布一次
    python -m app.gating.anchor serve       # 按间隔发布

本进程只更新 `audit_heads.anchored_*` 与 `audit_anchor_jobs`，不驱动任何业务动作。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine

from app.config.manager import ConfigManager
from app.config.settings import EnvSettings, resolve_backend_path
from app.gating.audit import (
    AnchorReceipt,
    audit_material_text,
    generate_keypair,
    load_anchor_receipt,
    sign_anchor,
    write_json_atomic,
)
from app.gating.sql import GENESIS_PREV_HASH

PRIVATE_KEY_FILE = "anchor_private_key.json"
PUBLIC_KEY_FILE = "public_key.json"
GENESIS_FILE = "genesis.json"
LATEST_FILE = "latest.json"
RECEIPTS_DIR = "receipts"


class AnchorError(RuntimeError):
    pass


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _anchor_dir(config: ConfigManager) -> Path:
    return Path(resolve_backend_path(config.file.governance.audit_anchor_dir))


def _key_path(config: ConfigManager) -> Path:
    configured = config.file.governance.audit_private_key_file
    if not configured:
        return _anchor_dir(config) / PRIVATE_KEY_FILE
    private = Path(resolve_backend_path(configured)).resolve()
    public = _anchor_dir(config).resolve()
    if private.is_relative_to(public):
        raise AnchorError("隔离私钥不能位于公开锚点目录内")
    if private == _public_key_path(config).resolve():
        raise AnchorError("隔离私钥不能覆盖可信公钥")
    return private


def _public_key_path(config: ConfigManager) -> Path:
    configured = config.file.governance.audit_public_key_file
    return (
        Path(resolve_backend_path(configured))
        if configured
        else _anchor_dir(config) / PUBLIC_KEY_FILE
    )


def _sync_engine(config: ConfigManager) -> Engine:
    return create_engine(config.env.database_url.replace("+asyncpg", "+psycopg"))


def _read_rows(
    connection: Connection, chain_id: str, after: int, upto: int
) -> list[dict[str, Any]]:
    rows = (
        connection.execute(
            text(
                """
                SELECT seq, event_type, prev_hash, hash,
                       canonicalization_version, payload::text AS payload_text
                  FROM audit_logs
                 WHERE chain_id = :chain AND seq > :after AND seq <= :upto
                 ORDER BY seq
                """
            ),
            {"chain": chain_id, "after": after, "upto": upto},
        )
        .mappings()
        .all()
    )
    return [dict(row) for row in rows]


def _validate_extension(
    connection: Connection, chain_id: str, receipt: AnchorReceipt | None, upto: int
) -> None:
    after = receipt.chain_seq if receipt else 0
    rows = _read_rows(connection, chain_id, after=after, upto=upto)
    if not rows:
        return
    expected_prev = receipt.chain_hash if receipt else GENESIS_PREV_HASH
    expected_seq = after + 1
    if not receipt:
        # 没有锚点时，必须从 genesis 起验证整条链；调用方会传入 upto=head.seq。
        raise AnchorError("首次锚定必须从 genesis 起完整验证（本实现要求先记录 genesis 锚点）")
    for row in rows:
        if int(row["seq"]) != expected_seq:
            raise AnchorError("锚定候选链序号不连续")
        if str(row["prev_hash"]) != expected_prev:
            raise AnchorError("锚定候选链没有延伸上次外部可信链头")
        expected = audit_material_text(
            chain_id=chain_id,
            canonicalization_version=str(row["canonicalization_version"]),
            seq=int(row["seq"]),
            prev_hash=str(row["prev_hash"]),
            event_type=str(row["event_type"]),
            payload_text=str(row["payload_text"]),
        )
        if expected != str(row["hash"]):
            raise AnchorError("锚定候选链内容 hash 不一致")
        expected_prev = str(row["hash"])
        expected_seq += 1


def _load_private_key(config: ConfigManager) -> tuple[str, str]:
    path = _key_path(config)
    if not path.exists():
        raise AnchorError(f"签名私钥不存在：{path}")
    body = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(body, dict) or not body.get("private_key_b64") or not body.get("key_id"):
        raise AnchorError("签名私钥文件结构非法")
    return str(body["key_id"]), str(body["private_key_b64"])


def init_anchor(config: ConfigManager) -> dict[str, Any]:
    directory = _anchor_dir(config)
    directory.mkdir(parents=True, exist_ok=True)
    private_path = _key_path(config)
    if private_path.exists():
        raise AnchorError("签名私钥已存在；换钥必须走显式轮换流程，不能静默覆盖")
    key_id = f"anchor-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}"
    private_b64, public_b64 = generate_keypair()
    write_json_atomic(
        private_path,
        {"schema": "p6-anchor-private-v1", "key_id": key_id, "private_key_b64": private_b64},
    )
    with _sync_engine(config).connect() as connection:
        row = connection.execute(
            text("SELECT hash FROM audit_logs WHERE chain_id = :chain AND seq = 0"),
            {"chain": config.file.governance.audit_chain_id},
        ).first()
    if row is None:
        raise AnchorError("数据库缺少审计 genesis；请先执行 P6 迁移")
    write_json_atomic(
        _public_key_path(config),
        {
            "schema": "p6-anchor-public-v1",
            "key_id": key_id,
            "algorithm": "ed25519",
            "public_key_b64": public_b64,
        },
    )
    write_json_atomic(
        directory / GENESIS_FILE,
        {
            "schema": "p6-anchor-genesis-v1",
            "chain_id": config.file.governance.audit_chain_id,
            "genesis_hash": str(row[0]),
            "created_at": _now(),
        },
    )
    return {"key_id": key_id, "public_key_file": str(_public_key_path(config))}


def publish_once(config: ConfigManager) -> dict[str, Any]:
    chain_id = config.file.governance.audit_chain_id
    directory = _anchor_dir(config)
    key_id, private_b64 = _load_private_key(config)
    engine = _sync_engine(config)
    try:
        with engine.begin() as connection:
            connection.execute(text("SELECT set_config('fintrace.anchor_internal', 'on', true)"))
            head = connection.execute(
                text("SELECT seq, hash FROM audit_heads WHERE chain_id = :chain FOR UPDATE"),
                {"chain": chain_id},
            ).first()
            if head is None:
                raise AnchorError("审计链头不存在")
            head_seq, head_hash = int(head[0]), str(head[1])
            receipt = load_anchor_receipt(directory)
            if head_seq == 0:
                return {"status": "empty", "anchored_seq": 0}
            if receipt is not None:
                if receipt.chain_seq == head_seq:
                    if receipt.chain_hash != head_hash:
                        raise AnchorError("相同锚定序号出现不同 hash：停止发布并报警")
                    return {"status": "unchanged", "anchored_seq": receipt.chain_seq}
                if receipt.chain_seq > head_seq:
                    raise AnchorError("数据库链头早于外部锚点：疑似截断，停止发布")
                _validate_extension(connection, chain_id, receipt, head_seq)
                prev_chain_hash = receipt.chain_hash
                prev_receipt_hash = receipt.receipt_hash
            else:
                # 首个锚点：从 genesis 起完整验证到 head，再签名。
                rows = _read_rows(connection, chain_id, after=-1, upto=head_seq)
                if not rows or int(rows[0]["seq"]) != 0:
                    raise AnchorError("缺少 genesis，不能首次锚定")
                expected_prev = GENESIS_PREV_HASH
                for index, row in enumerate(rows):
                    if int(row["seq"]) != index:
                        raise AnchorError("首次锚定链序号不连续")
                    if str(row["prev_hash"]) != expected_prev:
                        raise AnchorError("首次锚定前序 hash 不连续")
                    material = audit_material_text(
                        chain_id=chain_id,
                        canonicalization_version=str(row["canonicalization_version"]),
                        seq=int(row["seq"]),
                        prev_hash=str(row["prev_hash"]),
                        event_type=str(row["event_type"]),
                        payload_text=str(row["payload_text"]),
                    )
                    if material != str(row["hash"]):
                        raise AnchorError("首次锚定链内容 hash 不一致")
                    expected_prev = str(row["hash"])
                prev_chain_hash = GENESIS_PREV_HASH
                prev_receipt_hash = None

            signed = sign_anchor(
                chain_id=chain_id,
                chain_seq=head_seq,
                chain_hash=head_hash,
                prev_chain_hash=prev_chain_hash,
                prev_receipt_hash=prev_receipt_hash,
                key_id=key_id,
                private_key_b64=private_b64,
                signed_at=_now(),
            )
            body = {
                "schema": signed.schema,
                "chain_id": signed.chain_id,
                "chain_seq": signed.chain_seq,
                "chain_hash": signed.chain_hash,
                "prev_chain_hash": signed.prev_chain_hash,
                "prev_receipt_hash": signed.prev_receipt_hash,
                "key_id": signed.key_id,
                "signed_at": signed.signed_at,
                "signature_b64": signed.signature_b64,
            }
            receipts_dir = directory / RECEIPTS_DIR
            write_json_atomic(receipts_dir / f"{head_seq:020d}.json", body)
            write_json_atomic(directory / LATEST_FILE, body)
            connection.execute(
                text(
                    """
                    UPDATE audit_heads
                       SET anchored_seq = :seq, anchored_hash = :hash,
                           updated_at = clock_timestamp()
                     WHERE chain_id = :chain
                    """
                ),
                {"seq": head_seq, "hash": head_hash, "chain": chain_id},
            )
            connection.execute(
                text(
                    """
                    UPDATE audit_anchor_jobs
                       SET status = 'signed', signed_at = clock_timestamp(),
                           receipt = CAST(:receipt AS jsonb)
                     WHERE chain_id = :chain AND seq <= :seq AND status = 'pending'
                    """
                ),
                {
                    "receipt": json.dumps(body, ensure_ascii=False, sort_keys=True),
                    "chain": chain_id,
                    "seq": head_seq,
                },
            )
            return {
                "status": "signed",
                "anchored_seq": head_seq,
                "anchored_hash": head_hash,
                "key_id": key_id,
                "receipt": str(directory / LATEST_FILE),
            }
    finally:
        engine.dispose()


def serve(config: ConfigManager, *, interval_s: float | None = None) -> None:
    interval = interval_s or config.file.governance.audit_anchor_interval_s
    while True:
        try:
            result = publish_once(config)
            print(  # noqa: T201 - 运维进程的标准输出是冻结的机器可读回执
                json.dumps(result, ensure_ascii=False, sort_keys=True), flush=True
            )
        except Exception as exc:  # noqa: BLE001 - 锚定失败保留待办，下一轮重试
            print(  # noqa: T201 - 失败回执也必须出现在运维进程标准输出
                json.dumps(
                    {"status": "failed", "error": type(exc).__name__, "message": str(exc)},
                    ensure_ascii=False,
                    sort_keys=True,
                ),
                flush=True,
            )
        time.sleep(interval)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="FinTrace P6 independent audit anchor")
    parser.add_argument("command", choices=("init", "publish", "serve"))
    parser.add_argument("--interval", type=float, default=None)
    args = parser.parse_args(argv)
    settings = EnvSettings()
    settings.validate_for_env()
    config = ConfigManager(settings)
    if args.command == "init":
        print(  # noqa: T201 - CLI 结果供受信任部署者读取
            json.dumps(init_anchor(config), ensure_ascii=False, sort_keys=True)
        )
    elif args.command == "publish":
        print(  # noqa: T201 - CLI 结果供受信任部署者读取
            json.dumps(publish_once(config), ensure_ascii=False, sort_keys=True)
        )
    else:
        serve(config, interval_s=args.interval)


if __name__ == "__main__":  # pragma: no cover - 进程入口
    main(sys.argv[1:])
