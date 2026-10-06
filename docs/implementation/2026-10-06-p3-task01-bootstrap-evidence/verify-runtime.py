"""Read-only state and executable contract checks; credentials never enter evidence."""

import json
import os
import subprocess
import sys
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
private = dotenv_values(ROOT / "backend/var/p3-eval/runtime.env")
url = make_url(private["FINTRACE_P3_READ_DATABASE_URL"])
state = {}
for database in ("fintrace_eval", "fintrace_p3_public_pilot"):
    dsn = url.set(drivername="postgresql", database=database).render_as_string(hide_password=False)
    with psycopg.connect(dsn, connect_timeout=10) as conn:
        counts = {}
        for table, query in (
            ("documents", "SELECT count(*) FROM documents"),
            ("facts", "SELECT count(*) FROM facts"),
            ("chunks", "SELECT count(*) FROM chunks"),
            ("chunk_embeddings", "SELECT count(*) FROM chunk_embeddings"),
        ):
            counts[table] = conn.execute(query).fetchone()[0]
        counts["revision"] = conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]
        counts["transaction_read_only"] = conn.execute("SHOW transaction_read_only").fetchone()[0]
        state[database] = counts
(HERE / "final-database-state.json").write_bytes((json.dumps(state, indent=2) + "\n").encode())
print(json.dumps(state))

env = dict(os.environ)
env["FINTRACE_GATE_DATABASE_URL"] = private["FINTRACE_P3_READ_DATABASE_URL"]
checks = (
    ("g1-readonly-final", ["scripts/p3_eval_instance_gate.py", "--expect-revision", "20261005_1200_p3_blocks_anchor"], 0),
    ("gold-cli", ["scripts/p3_validate_gold.py", "backend/tests/fixtures/p3/public-gold-v1.json", "--access-manifest", "backend/tests/fixtures/p3/public-gold-v1.access.json", "--output", str(HERE / "gold-validation.json")], 0),
    ("gold-formal-rejected", ["scripts/p3_validate_gold.py", "backend/tests/fixtures/p3/public-gold-v1.json", "--access-manifest", "backend/tests/fixtures/p3/public-gold-v1.access.json", "--formal", "--require-bindings", "--output", str(HERE / "gold-formal-rejected.json")], 2),
    ("protocol-draft-rejected", ["scripts/p3_protocol_contract.py", "docs/evaluation/p3/lexical-ab-gates-v1.json", "--output", str(HERE / "protocol-draft-rejected.json")], 2),
    ("gold-final-tests", ["-m", "pytest", "tests/test_p3_gold_contract.py"], 0),
)
failures = []
for name, arguments, expected in checks:
    cwd = ROOT / "backend" if name == "gold-final-tests" else ROOT
    result = subprocess.run([sys.executable, *arguments], cwd=cwd, env=env, capture_output=True)
    (HERE / f"{name}.log").write_bytes(result.stdout + b"\n--- stderr ---\n" + result.stderr)
    record = {"name": name, "exit_code": result.returncode, "expected_exit_code": expected}
    (HERE / f"{name}-execution.json").write_bytes((json.dumps(record) + "\n").encode())
    print(json.dumps(record))
    if result.returncode != expected:
        failures.append(name)
sys.exit(bool(failures))
