"""只读核对本人决定、请求摘要和审计链；无任何决定/工具写入。"""

import asyncio
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path.cwd()
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
from app.gating.verification import verify_audit_chain
from app.observability.redaction import redact_value
from app.runs.canonical import canonical_json

private = json.loads((WORK / "private.json").read_text(encoding="utf-8"))
state = json.loads((WORK / "server-state.json").read_text(encoding="utf-8"))
meta = private["metadata"]
with httpx.Client(timeout=30, trust_env=False) as client:
    response = client.get(
        f"http://127.0.0.1:{state['port']}/api/v1/governance/reports/{meta['source_run_id']}",
        headers={"Authorization": "Bearer " + private["token"]},
    )
    assert response.status_code == 200
    content = response.json()["data"]
    assert content["bytes_sha256"] == meta["bytes_sha256"]
    assert (
        hashlib.sha256(canonical_json(content["payload"]).encode()).hexdigest()
        == meta["bytes_sha256"]
    )
engine = create_engine(
    private["database_url"].replace("+asyncpg", "+psycopg"), hide_parameters=True
)
with engine.connect() as conn:
    row = (
        conn.execute(
            text("SELECT * FROM report_signoffs WHERE decision_id=:id"),
            {"id": content["decision_id"]},
        )
        .mappings()
        .one()
    )
    assert row["version"] == content["version"] == 1 and row["decision"] == "approve"
    assert row["report_key"] == meta["report_key"] and row["actor_id"] == meta["principal_id"]
    assert row["bytes_sha256"] == meta["bytes_sha256"] and row["grant_version"] == 1
    assert row["reason"].strip()
    request = {
        "run_id": meta["source_run_id"],
        "version": 0,
        "published_sha256": meta["published_sha256"],
        "bytes_sha256": meta["bytes_sha256"],
        "decision": row["decision"],
        "reason": row["reason"],
        "operator_withdraw": False,
    }
    assert hashlib.sha256(canonical_json(request).encode()).hexdigest() == row["request_sha256"]
    assert (
        conn.scalar(
            text("SELECT authorization_version FROM governance_principals WHERE principal_id=:id"),
            {"id": meta["principal_id"]},
        )
        == row["actor_authorization_version"]
    )
    event = (
        conn.execute(
            text(
                "SELECT seq,event_type,principal_id,run_id,payload,hash FROM audit_logs "
                "WHERE event_type='report.signoff_decided'"
            )
        )
        .mappings()
        .one()
    )
    expected = {
        name: str(row[name]) if name == "decision_id" else row[name]
        for name in (
            "decision_id",
            "report_key",
            "version",
            "decision",
            "actor_id",
            "bytes_sha256",
            "serialization_version",
            "policy_version",
        )
    }
    audit_expected = redact_value(expected) | {
        "_audit_context": {
            "principal_id": row["actor_id"],
            "run_id": meta["source_run_id"],
            "call_id": None,
            "approval_id": None,
        }
    }
    assert event["payload"] == audit_expected and str(event["run_id"]) == meta["source_run_id"]
    assert event["principal_id"] == row["actor_id"]
    counts = {
        name: conn.scalar(text("SELECT count(*) FROM " + name))
        for name in ("report_signoffs", "tool_calls", "approvals", "budget_ledger")
    }
    assert counts == {"report_signoffs": 1, "tool_calls": 0, "approvals": 0, "budget_ledger": 0}
    proof = {
        "schema": "p6-actual-human-decision-proof-v1",
        "status": "passed",
        "observed_at": datetime.now(UTC).isoformat(),
        "source_run_id": meta["source_run_id"],
        "artifact_id": meta["artifact_id"],
        "bytes_sha256": meta["bytes_sha256"],
        "byte_size": meta["byte_size"],
        "decision": expected,
        "actor_authorization_version": row["actor_authorization_version"],
        "grant_version": row["grant_version"],
        "request_id": str(row["request_id"]),
        "request_sha256": row["request_sha256"],
        "request_digest_verified": True,
        "reason_sha256": hashlib.sha256(row["reason"].encode()).hexdigest(),
        "reason_utf8_bytes": len(row["reason"].encode()),
        "audit_event_seq": event["seq"],
        "audit_event_sha256": event["hash"],
        "counts": counts,
        "production_enabled": False,
        "read_only": True,
    }
engine.dispose()


async def verify():
    engine = create_async_engine(private["database_url"], hide_parameters=True)
    try:
        return await verify_audit_chain(
            async_sessionmaker(engine, expire_on_commit=False),
            chain_id="governance",
            anchor_dir=str(WORK / "anchor-unused"),
            public_key_file=None,
        )
    finally:
        await engine.dispose()


audit = asyncio.run(verify())
assert audit["status"] == "internal_only" and not audit["errors"]
assert audit["trusted_anchor"] is False and audit["truncated"] is False
proof["audit_verification"] = audit
with (WORK / "human-decision-proof.json").open("x", encoding="utf-8") as file:
    json.dump(proof, file, ensure_ascii=False, indent=2)
    file.write("\n")
print(
    json.dumps(
        {
            "status": "passed",
            "decision": row["decision"],
            "version": row["version"],
            "audit_status": audit["status"],
            "counts": counts,
        }
    )
)
