"""审计链的数据库读取与完整校验入口（ADR-0057 D8）。

校验器只信任独立锚点目录里的 genesis/公钥/最新 receipt；数据库只能提供
待验证的链记录。锚点缺失或落后时明确返回 `internal_only`，不能把链内
自洽报告成完整防篡改通过。
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.gating.audit import (
    AnchorUnavailableError,
    AuditRow,
    load_anchor_receipt,
    load_public_key,
    load_trusted_genesis,
    verify_rows,
)
from app.gating.sql import GENESIS_PREV_HASH


async def _load_rows(
    factory: async_sessionmaker[AsyncSession], chain_id: str, *, max_events: int
) -> tuple[list[AuditRow], bool]:
    statement = text(
        """
        SELECT chain_id, seq, event_type, principal_id,
               CAST(run_id AS text) AS run_id,
               CAST(call_id AS text) AS call_id,
               CAST(approval_id AS text) AS approval_id,
               payload, payload::text AS payload_text,
               prev_hash, hash, canonicalization_version
          FROM audit_logs
         WHERE chain_id = :chain
         ORDER BY seq
         LIMIT :limit
        """
    )
    async with factory() as session:
        rows = (
            (await session.execute(statement, {"chain": chain_id, "limit": max_events + 1}))
            .mappings()
            .all()
        )
    truncated = len(rows) > max_events
    if truncated:
        rows = rows[:max_events]
    return (
        [
            AuditRow(
                chain_id=str(row["chain_id"]),
                seq=int(row["seq"]),
                event_type=str(row["event_type"]),
                principal_id=row["principal_id"],
                run_id=row["run_id"],
                call_id=row["call_id"],
                approval_id=row["approval_id"],
                payload=dict(row["payload"] or {}),
                payload_text=str(row["payload_text"]),
                prev_hash=str(row["prev_hash"]),
                hash=str(row["hash"]),
                canonicalization_version=str(row["canonicalization_version"]),
            )
            for row in rows
        ],
        truncated,
    )


async def verify_audit_chain(
    factory: async_sessionmaker[AsyncSession],
    *,
    chain_id: str,
    anchor_dir: str,
    public_key_file: str | None,
    max_events: int = 10_000,
) -> dict[str, Any]:
    rows, truncated = await _load_rows(factory, chain_id, max_events=max_events)
    if not rows:
        return {
            "status": "failed",
            "chain_id": chain_id,
            "errors": ["审计链为空"],
            "verified_events": 0,
        }
    anchor = None
    public_key: str | None = None
    expected_genesis: str | None = None
    warnings: list[str] = []
    try:
        anchor = load_anchor_receipt(anchor_dir)
        if public_key_file:
            public_key = load_public_key(public_key_file)
        expected_genesis = load_trusted_genesis(anchor_dir, chain_id=chain_id)
    except AnchorUnavailableError as exc:
        warnings.append(str(exc))
        anchor = None
    if expected_genesis is None:
        # 没有独立 genesis 时只能做链内一致性检查；用数据库首行作为参考，
        # 但必须在结果里明确说明这不是完整防篡改证明。
        expected_genesis = rows[0].hash if rows[0].seq == 0 else GENESIS_PREV_HASH
        warnings.append("缺少独立 genesis 配置：只能验证链内一致性")
    verification = verify_rows(
        rows,
        expected_chain_id=chain_id,
        expected_genesis_hash=expected_genesis,
        anchor=anchor,
        public_key_b64=public_key,
    )
    if truncated:
        verification.warnings.append(
            f"链记录超过校验上限 {max_events}：本次只验证前 {max_events} 条"
        )
        if verification.status == "complete":
            verification.status = "incomplete"
    for warning in warnings:
        if warning not in verification.warnings:
            verification.warnings.append(warning)
    payload = verification.as_dict()
    payload.update(
        {
            "chain_id": chain_id,
            "trusted_anchor": anchor is not None,
            "anchor_key_id": anchor.key_id if anchor else None,
            "truncated": truncated,
        }
    )
    return payload


__all__ = ["verify_audit_chain"]
