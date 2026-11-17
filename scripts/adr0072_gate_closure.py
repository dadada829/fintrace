"""Task-owned isolated G1/G2 evidence. Never changes the default database or production config."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.config.settings import EnvSettings
from scripts.acquisition_workflow_probe import candidate

OUT = ROOT / "docs/implementation/2026-11-17-adr0072-gate-closure"
PRIVATE = ROOT / "backend/var/adr0072-gates-20261117"
DATABASE = "fintrace_acq_gates_20261117"


def save(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def initialize() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    PRIVATE.mkdir(parents=True, exist_ok=True)
    url = make_url(EnvSettings().database_url).set(drivername="postgresql+psycopg")
    if url.database == DATABASE:
        raise ValueError("Default connection must not be the task-owned target")
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            if conn.scalar(
                text("SELECT 1 FROM pg_database WHERE datname=:name"),
                {"name": DATABASE},
            ):
                raise ValueError("Task database already exists; inspect receipts before resuming")
            conn.execute(text(f'CREATE DATABASE "{DATABASE}" TEMPLATE template0'))
    finally:
        admin.dispose()
    engine = create_engine(url.set(database=DATABASE))
    try:
        with engine.connect() as conn:
            config = Config(str(ROOT / "backend/alembic.ini"))
            config.set_main_option("script_location", str(ROOT / "backend/migrations"))
            config.attributes["connection"] = conn
            command.upgrade(config, "head")
            conn.commit()
            revisions = list(conn.scalars(text("SELECT version_num FROM alembic_version")))
    finally:
        engine.dispose()
    source = ROOT / "backend/var/acquisition-20261108/source-deployment-v2.json"
    save(
        OUT / "database-record-v1.json",
        {
            "database": DATABASE,
            "created_at": datetime.now(UTC).isoformat(),
            "purpose": "ADR0072 G1/G2 isolated candidate; production disabled",
            "migration_revisions": revisions,
            "source": str(source.relative_to(ROOT)).replace("\\", "/"),
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "production": False,
        },
    )
    save(
        OUT / "candidate-roster-v1.json",
        {
            "version": "adr0072-gate-closure-roster-v1",
            "registered_at": datetime.now(UTC).isoformat(),
            "candidate": candidate(),
            "source_manifest_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "independence_search": {
                "scopes": [
                    "backend/tests",
                    "scripts",
                    "docs/implementation",
                    "docs/evaluation",
                ],
                "method": (
                    "rg exact six-digit word boundary or exact issuer name; "
                    "no matches for reserved issuers"
                ),
                "limitations": (
                    "Does not include inaccessible caches or external exposu"
                    "re. Protected material was not read."
                ),
            },
            "samples": [
                {
                    "namespace": "cn-sse",
                    "code": "600519",
                    "year": 2023,
                    "role": "development",
                },
                {
                    "namespace": "cn-szse",
                    "code": "000725",
                    "year": 2024,
                    "role": "development; retained first failure from 2026-11-16",
                },
                {
                    "namespace": "cn-bse",
                    "code": "835185",
                    "year": 2024,
                    "role": "development",
                },
                {
                    "namespace": "cn-sse",
                    "code": "603993",
                    "year": 2024,
                    "role": "reserved independent first measurement",
                },
                {
                    "namespace": "cn-szse",
                    "code": "002648",
                    "year": 2024,
                    "role": "reserved independent first measurement",
                },
                {
                    "namespace": "cn-bse",
                    "code": "430047",
                    "year": 2024,
                    "role": "reserved independent first measurement",
                },
            ],
            "retained_history": {
                "previous_registration": (
                    "../2026-11-16-adr0072-gate-closure/szse-independent-registration-v1.json"
                ),
                "previous_raw_result": (
                    "backend/var/acquisition-20261108/workflow-000725-g1-v1/consumer-v1.json"
                ),
                "first_measurement_failed": True,
                "request_narrative_mismatch": True,
                "rule_tuning_promotes_000725_to_development": True,
                "previous_results_not_combined_as_same_candidate_success": True,
            },
            "production_enabled": False,
        },
    )
    print("Created and migrated task-owned database; registered frozen six-issuer roster.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["initialize", "acquire"])
    args = parser.parse_args()
    if args.operation == "initialize":
        initialize()
        return
    roster = json.loads((OUT / "candidate-roster-v1.json").read_bytes())
    if roster["candidate"] != candidate():
        raise ValueError("Frozen candidate changed before batch acquisition")
    for sample in roster["samples"]:
        if sample["code"] == "000725":
            continue  # Already resumed separately; never overwrite its receipts.
        code = sample["code"]
        output = PRIVATE / code
        if output.exists():
            raise ValueError(f"Existing sample output {code}; inspect before any replay")
        command_line = [
            sys.executable,
            str(ROOT / "scripts/acquisition_workflow_probe.py"),
            "--manifest",
            str(ROOT / "backend/var/acquisition-20261108/source-deployment-v2.json"),
            "--sha256",
            roster["source_manifest_sha256"],
            "--database-record",
            str(OUT / "database-record-v1.json"),
            "--output",
            str(output),
            "--namespace",
            sample["namespace"],
            "--code",
            code,
            "--year",
            str(sample["year"]),
            "--sample-role",
            sample["role"],
        ]
        print(f"Starting registered acquisition {code}", flush=True)
        with (
            (PRIVATE / f"{code}-acquisition-v1.log").open("x", encoding="utf-8") as stdout,
            (PRIVATE / f"{code}-acquisition-v1.err").open("x", encoding="utf-8") as stderr,
        ):
            result = subprocess.run(
                command_line, cwd=ROOT, stdout=stdout, stderr=stderr, check=False
            )
        save(
            OUT / f"{code}-process-v1.json",
            {"code": code, "exit_code": result.returncode},
        )
        print(f"Acquisition {code} exited {result.returncode}", flush=True)
        if result.returncode:
            break


if __name__ == "__main__":
    main()
