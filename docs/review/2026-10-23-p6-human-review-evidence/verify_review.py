"""校验实际回环 HTTP/权限；所有签核 POST 仅使用无效令牌。"""

import hashlib
import json
import sys
import uuid
from pathlib import Path

import httpx
from sqlalchemy import create_engine, text

ROOT = Path.cwd()
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
from app.runs.canonical import canonical_json

private = json.loads((WORK / "private.json").read_text(encoding="utf-8"))
state = json.loads((WORK / "server-state.json").read_text(encoding="utf-8"))
meta = private["metadata"]
base = f"http://127.0.0.1:{state['port']}"
route = "/api/v1/governance/reports/" + meta["source_run_id"]
headers = {"Authorization": "Bearer " + private["token"]}
checks = {}
with httpx.Client(base_url=base, timeout=30, trust_env=False) as client:
    page = client.get("/api/v1/governance/reports/ui")
    assert page.status_code == 200 and page.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
    checks["page_csp_no_store"] = page.status_code
    response = client.get(route, headers=headers)
    assert response.status_code == 200, response.status_code
    content = response.json()["data"]
    data = canonical_json(content["payload"]).encode()
    assert data == (WORK / "published.json").read_bytes()
    assert len(data) == meta["byte_size"]
    assert hashlib.sha256(data).hexdigest() == content["bytes_sha256"] == meta["bytes_sha256"]
    assert content["version"] == 0 and content["decision_id"] is None
    checks["authorized_full_content"] = response.status_code
    for label, request in [
        ("missing_token", lambda: client.get(route)),
        ("invalid_token", lambda: client.get(route, headers={"Authorization": "Bearer invalid"})),
        (
            "unknown_report",
            lambda: client.get("/api/v1/governance/reports/" + str(uuid.uuid4()), headers=headers),
        ),
        ("export_not_mounted", lambda: client.get(route + "/exports/" + "0" * 64, headers=headers)),
        (
            "request_creation_not_mounted",
            lambda: client.post("/api/v1/governance/requests", json={}, headers=headers),
        ),
        (
            "legacy_content_not_mounted",
            lambda: client.get(
                "/api/v1/runs/" + meta["source_run_id"] + "/report", headers=headers
            ),
        ),
        ("docs_not_mounted", lambda: client.get("/docs")),
        ("schema_not_mounted", lambda: client.get("/openapi.json")),
    ]:
        result = request()
        expected = 401 if label in {"missing_token", "invalid_token"} else 404
        assert result.status_code == expected, (label, result.status_code)
        checks[label] = result.status_code
    body = {
        "request_id": str(uuid.uuid4()),
        "expected_version": 0,
        "published_sha256": meta["published_sha256"],
        "bytes_sha256": meta["bytes_sha256"],
        "decision": "approve",
        "reason": "无认证请求必须拒绝；不可产生决定",
    }
    result = client.post(
        route + "/signoffs", json=body, headers={"Authorization": "Bearer invalid"}
    )
    assert result.status_code == 401
    checks["invalid_token_signoff_rejected"] = result.status_code

engine = create_engine(
    private["database_url"].replace("+asyncpg", "+psycopg"), hide_parameters=True
)
with engine.connect() as conn:
    counts = {
        name: conn.scalar(text("SELECT count(*) FROM " + name))
        for name in ("report_signoffs", "tool_calls", "approvals", "budget_ledger")
    }
    assert all(value == 0 for value in counts.values())
    perms = conn.scalar(
        text("SELECT permissions FROM governance_principals WHERE principal_id=:id"),
        {"id": meta["principal_id"]},
    )
    rights = conn.scalar(
        text("SELECT rights FROM report_grants WHERE principal_id=:id"),
        {"id": meta["principal_id"]},
    )
    assert set(perms) == {"view_report_content", "sign_report_content"}
    assert set(rights) == {"read", "signoff"}
    role = conn.execute(
        text(
            "SELECT rolsuper,rolcreaterole,rolcreatedb,rolreplication,rolbypassrls "
            "FROM pg_roles WHERE rolname=current_user"
        )
    ).one()
    assert not any(role)
    checks["no_role_memberships"] = conn.scalar(
        text(
            "SELECT count(*) FROM pg_auth_members WHERE member="
            "(SELECT oid FROM pg_roles WHERE rolname=current_user)"
        )
    )
    assert checks["no_role_memberships"] == 0
    audit_privileges = conn.execute(
        text(
            "SELECT has_table_privilege(current_user,'audit_logs','INSERT'),"
            "has_table_privilege(current_user,'audit_logs','UPDATE'),"
            "has_table_privilege(current_user,'audit_logs','DELETE')"
        )
    ).one()
    assert not any(audit_privileges)
    checks["direct_audit_writes_denied"] = True
engine.dispose()
proof = {
    "schema": "p6-local-human-review-http-proof-v1",
    "status": "passed",
    "checks": checks,
    "source_run_id": meta["source_run_id"],
    "published_sha256": meta["published_sha256"],
    "bytes_sha256": meta["bytes_sha256"],
    "byte_size": len(data),
    "signoff_version": 0,
    "human_decision": None,
    "counts": counts,
    "production_enabled": False,
    "principal_permissions": perms,
    "report_rights": rights,
    "actual_http": True,
}
with (WORK / "http-proof.json").open("x", encoding="utf-8") as file:
    json.dump(proof, file, ensure_ascii=False, indent=2)
    file.write("\n")
print(
    json.dumps(
        {"status": "passed", "checks": len(checks), "byte_size": len(data), "counts": counts}
    )
)
