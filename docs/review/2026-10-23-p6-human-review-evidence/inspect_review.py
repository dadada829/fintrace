"""只读回收本人签核结果；不创建、修订或撤回决定。"""

import hashlib
import json
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

ROOT = Path.cwd()
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

private = json.loads((WORK / "private.json").read_text(encoding="utf-8"))
meta = private["metadata"]
engine = create_engine(
    private["database_url"].replace("+asyncpg", "+psycopg"), hide_parameters=True
)
with engine.connect() as conn:
    head = (
        conn.execute(
            text("SELECT version,decision_id FROM report_authorities WHERE report_key=:key"),
            {"key": meta["report_key"]},
        )
        .mappings()
        .one()
    )
    rows = (
        conn.execute(
            text(
                "SELECT decision_id,report_key,version,decision,actor_id,bytes_sha256,"
                "grant_version,serialization_version,policy_version FROM report_signoffs "
                "WHERE report_key=:key ORDER BY version"
            ),
            {"key": meta["report_key"]},
        )
        .mappings()
        .all()
    )
    assert head["version"] == len(rows)
    for version, row in enumerate(rows, 1):
        assert row["version"] == version and row["actor_id"] == meta["principal_id"]
        assert row["bytes_sha256"] == meta["bytes_sha256"] and row["grant_version"] == 1
    if rows:
        assert head["decision_id"] == rows[-1]["decision_id"]
    else:
        assert head["decision_id"] is None
    counts = {
        name: conn.scalar(text("SELECT count(*) FROM " + name))
        for name in ("tool_calls", "approvals", "budget_ledger")
    }
    assert all(value == 0 for value in counts.values())
    outcome = {
        "schema": "p6-human-review-readonly-status-v1",
        "status": "decision_recorded" if rows else "awaiting_human_review",
        "source_run_id": meta["source_run_id"],
        "report_key": meta["report_key"],
        "bytes_sha256": meta["bytes_sha256"],
        "byte_size": meta["byte_size"],
        "signoff_version": head["version"],
        "decisions": [dict(row) for row in rows],
        "counts": counts,
        "production_enabled": False,
        "read_only": True,
    }
engine.dispose()
assert hashlib.sha256((WORK / "published.json").read_bytes()).hexdigest() == meta["bytes_sha256"]
print(json.dumps(outcome, ensure_ascii=False, default=str, indent=2))
