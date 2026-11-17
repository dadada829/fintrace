"""Signed operator handoffs from a restricted read-only publication environment."""

from __future__ import annotations

import base64
import hashlib
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from time import sleep
from typing import Literal
from uuid import UUID, uuid4

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.preparation.catalog import Candidate

MAX_MANIFEST_BYTES = 16 * 1024 * 1024
MAX_MANIFEST_ENTRIES = 10_000


class HandoffPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: Literal["readonly-handoff-v1"] = "readonly-handoff-v1"
    batch_id: str = Field(min_length=1, max_length=128)
    preparation_id: UUID
    acquisition_id: UUID
    acquisition_request_id: UUID
    doc_id: UUID
    file_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    fact_job_id: UUID
    producer_version: str = Field(min_length=1, max_length=64)
    producer_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_snapshot_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    readonly_binding_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    candidate: Candidate
    issued_at: AwareDatetime


class SignedHandoff(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    payload: HandoffPayload
    signature: str = Field(min_length=80, max_length=100)


def canonical_payload(payload: HandoffPayload) -> bytes:
    return json.dumps(
        payload.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def public_key_fingerprint(public_key_b64: str | None) -> str | None:
    if public_key_b64 is None:
        return None
    key = base64.b64decode(public_key_b64, validate=True)
    if len(key) != 32:
        raise ValueError("交接 Ed25519 公钥必须为 32 字节")
    return hashlib.sha256(key).hexdigest()


def sign_payload(payload: HandoffPayload, private_key_b64: str) -> SignedHandoff:
    raw = base64.b64decode(private_key_b64, validate=True)
    if len(raw) != 32:
        raise ValueError("交接 Ed25519 私钥必须为 Base64 编码的 32 字节种子")
    signature = Ed25519PrivateKey.from_private_bytes(raw).sign(canonical_payload(payload))
    return SignedHandoff(payload=payload, signature=base64.b64encode(signature).decode("ascii"))


def verify_entry(entry: SignedHandoff, public_key_b64: str) -> None:
    key = base64.b64decode(public_key_b64, validate=True)
    if len(key) != 32:
        raise ValueError("交接 Ed25519 公钥必须为 32 字节")
    signature = base64.b64decode(entry.signature, validate=True)
    try:
        Ed25519PublicKey.from_public_bytes(key).verify(signature, canonical_payload(entry.payload))
    except InvalidSignature as exc:
        raise ValueError("只读交接签名无效") from exc


def read_manifest(path: Path, public_key_b64: str) -> tuple[SignedHandoff, ...]:
    if not path.exists():
        return ()
    raw = path.read_bytes()
    if len(raw) > MAX_MANIFEST_BYTES:
        raise ValueError("只读交接清单超过大小上限")
    entries: list[SignedHandoff] = []
    seen: set[UUID] = set()
    for line_number, line in enumerate(raw.splitlines(), start=1):
        if not line.strip():
            continue
        if len(entries) >= MAX_MANIFEST_ENTRIES:
            raise ValueError("只读交接清单超过条目上限")
        try:
            entry = SignedHandoff.model_validate_json(line)
            verify_entry(entry, public_key_b64)
        except Exception as exc:
            raise ValueError(f"只读交接清单第 {line_number} 行无效") from exc
        preparation_id = entry.payload.preparation_id
        if preparation_id in seen:
            raise ValueError("同一准备任务存在重复或冲突的只读交接条目")
        seen.add(preparation_id)
        entries.append(entry)
    return tuple(entries)


@contextmanager
def _manifest_lock(path: Path) -> Iterator[None]:
    lock_path = path.with_name(f".{path.name}.lock")
    with lock_path.open("a+b") as lock_file:
        lock_file.seek(0, os.SEEK_END)
        if lock_file.tell() == 0:
            lock_file.write(b"0")
            lock_file.flush()
        lock_file.seek(0)
        if os.name == "nt":
            import msvcrt

            while True:
                try:
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
                    break
                except OSError:
                    sleep(0.1)
        else:
            import fcntl

            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)  # type: ignore[attr-defined]
        try:
            yield
        finally:
            lock_file.seek(0)
            if os.name == "nt":
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)  # type: ignore[attr-defined]


def append_signed_entry(path: Path, entry: SignedHandoff, public_key_b64: str) -> None:
    """Append atomically so interrupted operator publication cannot leave a partial line."""
    path.parent.mkdir(parents=True, exist_ok=True)
    verify_entry(entry, public_key_b64)
    with _manifest_lock(path):
        existing = path.read_bytes() if path.exists() else b""
        if len(existing) > MAX_MANIFEST_BYTES:
            raise ValueError("只读交接清单超过大小上限")
        if existing and not existing.endswith(b"\n"):
            raise ValueError("现有只读交接清单末行不完整")
        old_entries = read_manifest(path, public_key_b64)
        if len(old_entries) >= MAX_MANIFEST_ENTRIES:
            raise ValueError("只读交接清单超过条目上限")
        if any(old.payload.preparation_id == entry.payload.preparation_id for old in old_entries):
            raise ValueError("该准备任务已有只读交接条目")
        line = entry.model_dump_json().encode("utf-8") + b"\n"
        if len(existing) + len(line) > MAX_MANIFEST_BYTES:
            raise ValueError("只读交接清单超过大小上限")
        temporary = path.with_name(f".{path.name}.{uuid4()}.tmp")
        temporary.write_bytes(existing + line)
        temporary.replace(path)
