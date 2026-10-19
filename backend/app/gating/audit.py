"""P6 审计 hash 链与外部锚点校验（ADR-0057 D8）。

三条边界必须同时成立，缺一不可：

1. **链内一致性**：每条记录 hash 覆盖固定域标识、链 ID、规范化版本、序号、
   前序 hash、事件类型和 `payload::text`；
2. **genesis 独立可信**：期望的 chain/genesis hash 来自独立锚点配置，不能由
   被查数据库自己指定“最新锚点”或新 genesis；
3. **外部签名覆盖范围**：只有已签名锚点之前的范围能证明未被整体重写/截断；
   尾部未锚定部分只能报 `internal_only`，不能冒充完整防篡改通过。

本模块不访问数据库以外的信任源；数据库读取与 HTTP 结果在 `service.py`。
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from app.gating.sql import (
    AUDIT_CANONICALIZATION_VERSION,
    AUDIT_DOMAIN,
    GENESIS_PREV_HASH,
)

#: 单条锚点/receipt 文件的字节上限；在 json.loads 前检查。
MAX_ANCHOR_BYTES = 1_048_576
MAX_ANCHOR_RECEIPTS = 100_000


class AuditError(RuntimeError):
    """审计链读取/校验失败（不是 HTTP 技术故障）。"""


class AuditTamperedError(AuditError):
    """链内 hash、前序链接或锚点签名不一致。"""


class AnchorUnavailableError(AuditError):
    """独立锚点缺失、不可读或落后；只能报告链内一致性。"""


def audit_material_text(
    *,
    chain_id: str,
    canonicalization_version: str,
    seq: int,
    prev_hash: str,
    event_type: str,
    payload_text: str,
) -> str:
    """与 `ft_audit_material` 完全一致的 Python 实现（校验器用）。

    `payload_text` 必须是数据库 `payload::text` 的原样输出，而不是 Python
    重新序列化的 JSON —— 两套 JSON 规范化协议一旦漂移，校验器会把真实链
    误报为篡改，或者反过来接受被改写的 payload。
    """
    material = "\x1f".join(
        (
            AUDIT_DOMAIN,
            chain_id,
            canonicalization_version,
            str(seq),
            prev_hash,
            event_type,
            payload_text,
        )
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class AuditRow:
    chain_id: str
    seq: int
    event_type: str
    principal_id: str | None
    run_id: str | None
    call_id: str | None
    approval_id: str | None
    payload: Mapping[str, Any]
    payload_text: str
    prev_hash: str
    hash: str
    canonicalization_version: str

    @property
    def expected_hash(self) -> str:
        return audit_material_text(
            chain_id=self.chain_id,
            canonicalization_version=self.canonicalization_version,
            seq=self.seq,
            prev_hash=self.prev_hash,
            event_type=self.event_type,
            payload_text=self.payload_text,
        )


@dataclass
class ChainVerification:
    status: str  # complete / internal_only / incomplete / failed
    verified_events: int = 0
    anchored_seq: int | None = None
    head_seq: int = 0
    head_hash: str = ""
    unanchored_tail: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "verified_events": self.verified_events,
            "anchored_seq": self.anchored_seq,
            "head_seq": self.head_seq,
            "head_hash": self.head_hash,
            "unanchored_tail": self.unanchored_tail,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class AnchorReceipt:
    schema: str
    chain_id: str
    chain_seq: int
    chain_hash: str
    prev_chain_hash: str
    prev_receipt_hash: str | None
    key_id: str
    signed_at: str
    signature_b64: str

    @property
    def signed_payload(self) -> bytes:
        body = {
            "schema": self.schema,
            "chain_id": self.chain_id,
            "chain_seq": self.chain_seq,
            "chain_hash": self.chain_hash,
            "prev_chain_hash": self.prev_chain_hash,
            "prev_receipt_hash": self.prev_receipt_hash,
            "key_id": self.key_id,
            "signed_at": self.signed_at,
        }
        return json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )

    @property
    def receipt_hash(self) -> str:
        return hashlib.sha256(self.signed_payload).hexdigest()


def verify_rows(
    rows: Iterable[AuditRow],
    *,
    expected_chain_id: str,
    expected_genesis_hash: str,
    anchor: AnchorReceipt | None = None,
    public_key_b64: str | None = None,
) -> ChainVerification:
    """校验从 genesis 起的链内一致性，并在有锚点时验证签名覆盖范围。"""
    ordered = sorted(rows, key=lambda row: row.seq)
    result = ChainVerification(status="internal_only")
    if not ordered:
        result.status = "failed"
        result.errors.append("审计链为空，缺少 genesis")
        return result

    genesis = ordered[0]
    if genesis.seq != 0:
        result.status = "failed"
        result.errors.append("审计链缺少 seq=0 的 genesis")
        return result
    if genesis.chain_id != expected_chain_id:
        result.status = "failed"
        result.errors.append("审计链 ID 与独立配置不一致")
        return result
    if genesis.event_type != "genesis" or genesis.prev_hash != GENESIS_PREV_HASH:
        result.status = "failed"
        result.errors.append("genesis 事件/前序 hash 非法")
        return result
    if genesis.expected_hash != genesis.hash:
        result.status = "failed"
        result.errors.append("genesis hash 不一致（seq=0）")
        return result
    if genesis.hash != expected_genesis_hash:
        result.status = "failed"
        result.errors.append("genesis 与独立可信配置不一致：可能整链替换")
        return result

    previous = genesis
    unbound_identities = 0
    for row in ordered[1:]:
        if row.seq != previous.seq + 1:
            result.status = "failed"
            result.errors.append(f"审计链序号不连续：{previous.seq} -> {row.seq}")
            return result
        if row.chain_id != expected_chain_id:
            result.status = "failed"
            result.errors.append(f"seq={row.seq} 的链 ID 不一致")
            return result
        if row.prev_hash != previous.hash:
            result.status = "failed"
            result.errors.append(f"seq={row.seq} 的前序 hash 不匹配")
            return result
        if row.expected_hash != row.hash:
            result.status = "failed"
            result.errors.append(f"seq={row.seq} 的内容 hash 不匹配（内容被修改）")
            return result
        # 从实际参与 hash 的文本取绑定，不能相信独立传入的 payload 投影。
        try:
            payload = json.loads(row.payload_text)
        except ValueError:
            result.status = "failed"
            result.errors.append(f"seq={row.seq} 的审计 payload 非法")
            return result
        if not isinstance(payload, dict):
            result.status = "failed"
            result.errors.append(f"seq={row.seq} 的审计 payload 不是对象")
            return result
        if "_audit_context" not in payload:
            unbound_identities += 1
        elif payload["_audit_context"] != {
            "principal_id": row.principal_id,
            "run_id": row.run_id,
            "call_id": row.call_id,
            "approval_id": row.approval_id,
        }:
            result.status = "failed"
            result.errors.append(f"seq={row.seq} 的审计归属与 hash 绑定不一致")
            return result
        previous = row

    head = ordered[-1]
    result.head_seq = head.seq
    result.head_hash = head.hash
    result.verified_events = len(ordered)
    result.anchored_seq = anchor.chain_seq if anchor is not None else None
    result.status = "internal_only"
    if unbound_identities:
        result.warnings.append(
            f"{unbound_identities} 条历史事件未绑定归属字段：不能证明操作者/执行/审批身份"
        )

    if anchor is None:
        result.warnings.append("缺少外部锚点：只能校验链内一致性")
        result.unanchored_tail = len(ordered)
        return result
    if public_key_b64 is None:
        result.status = "incomplete"
        result.errors.append("锚点存在但缺少可信公钥")
        return result
    if anchor.chain_id != expected_chain_id:
        result.status = "failed"
        result.errors.append("锚点链 ID 与预期不一致")
        return result
    if anchor.chain_seq > head.seq:
        result.status = "failed"
        result.errors.append("已锚定的链尾在数据库中被截断")
        return result
    anchored = next((row for row in ordered if row.seq == anchor.chain_seq), None)
    if anchored is None:
        result.status = "failed"
        result.errors.append("数据库缺少锚点覆盖的链记录")
        return result
    if anchored.hash != anchor.chain_hash:
        result.status = "failed"
        result.errors.append("锚点 hash 与数据库对应记录不一致")
        return result
    if not verify_anchor_signature(anchor, public_key_b64):
        result.status = "failed"
        result.errors.append("锚点签名验证失败")
        return result

    result.unanchored_tail = head.seq - anchor.chain_seq
    if result.unanchored_tail == 0:
        result.status = "complete"
    else:
        result.status = "internal_only"
        result.warnings.append(
            f"锚点之后尚有 {result.unanchored_tail} 条未签名事件：只验证链内一致性"
        )
    if unbound_identities:
        result.status = "incomplete"
    return result


# ---------------------------------------------------------------------------
# Ed25519（可选依赖；缺失时明确报 unavailable，不用无密钥 hash 冒充签名）
# ---------------------------------------------------------------------------


def _ed25519() -> tuple[type[Any], type[Any]]:
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PrivateKey,
            Ed25519PublicKey,
        )
    except ImportError as exc:  # pragma: no cover - 环境缺依赖
        raise AuditError(
            "缺少 cryptography：无法完成锚点签名/验证（不能用无密钥 hash 冒充签名）"
        ) from exc
    return Ed25519PrivateKey, Ed25519PublicKey


def generate_keypair() -> tuple[str, str]:
    """返回 (private_key_b64, public_key_b64)；私钥只交给独立锚定进程。"""
    private_cls, _ = _ed25519()
    key = private_cls.generate()
    from cryptography.hazmat.primitives import serialization

    private = key.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public = key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(private).decode("ascii"), base64.b64encode(public).decode("ascii")


def sign_anchor(
    *,
    chain_id: str,
    chain_seq: int,
    chain_hash: str,
    prev_chain_hash: str,
    prev_receipt_hash: str | None,
    key_id: str,
    private_key_b64: str,
    signed_at: str | None = None,
) -> AnchorReceipt:
    private_cls, _ = _ed25519()
    key = private_cls.from_private_bytes(base64.b64decode(private_key_b64, validate=True))
    receipt = AnchorReceipt(
        schema="p6-anchor-receipt-v1",
        chain_id=chain_id,
        chain_seq=chain_seq,
        chain_hash=chain_hash,
        prev_chain_hash=prev_chain_hash,
        prev_receipt_hash=prev_receipt_hash,
        key_id=key_id,
        signed_at=signed_at or datetime.now().astimezone().isoformat(),
        signature_b64="",
    )
    signature = key.sign(receipt.signed_payload)
    return AnchorReceipt(
        **{**receipt.__dict__, "signature_b64": base64.b64encode(signature).decode("ascii")}
    )


def verify_anchor_signature(receipt: AnchorReceipt, public_key_b64: str) -> bool:
    _, public_cls = _ed25519()
    try:
        key = public_cls.from_public_bytes(base64.b64decode(public_key_b64, validate=True))
        key.verify(
            base64.b64decode(receipt.signature_b64, validate=True),
            receipt.signed_payload,
        )
    except Exception:  # noqa: BLE001 - 任何签名解析/验证失败都按不可信处理
        return False
    return True


# ---------------------------------------------------------------------------
# 独立锚点目录（应用只读）
# ---------------------------------------------------------------------------


def _read_limited(path: Path) -> bytes:
    if not path.is_file():
        raise AnchorUnavailableError(f"锚点文件不存在：{path.name}")
    size = path.stat().st_size
    if size <= 0 or size > MAX_ANCHOR_BYTES:
        raise AnchorUnavailableError(f"锚点文件大小非法：{path.name}")
    return path.read_bytes()


def load_anchor_receipt(directory: str | Path) -> AnchorReceipt | None:
    """读取 `latest.json`；不存在返回 None（调用方必须报 internal_only）。"""
    path = Path(directory) / "latest.json"
    if not path.exists():
        return None
    try:
        body = json.loads(_read_limited(path))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise AnchorUnavailableError("锚点 latest.json 不可读或不是合法 JSON") from exc
    if not isinstance(body, dict):
        raise AnchorUnavailableError("锚点 latest.json 必须是对象")
    if body.get("schema") != "p6-anchor-receipt-v1":
        raise AnchorUnavailableError("锚点 receipt schema 不受信任")
    try:
        return AnchorReceipt(
            schema=str(body["schema"]),
            chain_id=str(body["chain_id"]),
            chain_seq=int(body["chain_seq"]),
            chain_hash=str(body["chain_hash"]),
            prev_chain_hash=str(body["prev_chain_hash"]),
            prev_receipt_hash=(
                str(body["prev_receipt_hash"]) if body.get("prev_receipt_hash") else None
            ),
            key_id=str(body["key_id"]),
            signed_at=str(body["signed_at"]),
            signature_b64=str(body["signature_b64"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise AnchorUnavailableError("锚点 latest.json 字段不完整") from exc


def load_public_key(path: str | Path) -> str | None:
    """读取独立配置里的可信公钥；公钥不能从被查数据库读取。"""
    file = Path(path)
    if not file.exists():
        return None
    try:
        body = json.loads(_read_limited(file))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise AnchorUnavailableError("锚点公钥文件不可读") from exc
    if not isinstance(body, dict) or not body.get("public_key_b64"):
        raise AnchorUnavailableError("锚点公钥文件缺少 public_key_b64")
    return str(body["public_key_b64"])


def load_trusted_genesis(directory: str | Path, *, chain_id: str) -> str | None:
    """读取部署时固定的 chain/genesis；不在数据库里自动信任新 genesis。"""
    path = Path(directory) / "genesis.json"
    if not path.exists():
        return None
    try:
        body = json.loads(_read_limited(path))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise AnchorUnavailableError("锚点 genesis.json 不可读") from exc
    if not isinstance(body, dict) or body.get("chain_id") != chain_id:
        raise AnchorUnavailableError("锚点 genesis 的 chain_id 与配置不一致")
    genesis = str(body.get("genesis_hash", ""))
    if len(genesis) != 64 or any(ch not in "0123456789abcdef" for ch in genesis):
        raise AnchorUnavailableError("锚点 genesis hash 格式非法")
    return genesis


def write_json_atomic(path: Path, payload: Mapping[str, Any]) -> None:
    """先写临时文件并 fsync，再原子替换；崩溃不留下半个 receipt。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    data = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    with temp.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


__all__ = [
    "AUDIT_CANONICALIZATION_VERSION",
    "AnchorReceipt",
    "AnchorUnavailableError",
    "AuditError",
    "AuditRow",
    "AuditTamperedError",
    "ChainVerification",
    "audit_material_text",
    "generate_keypair",
    "load_anchor_receipt",
    "load_public_key",
    "load_trusted_genesis",
    "sign_anchor",
    "verify_anchor_signature",
    "verify_rows",
    "write_json_atomic",
]
