"""Freeze and measure an identity-fix candidate without mixing earlier results."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from sqlalchemy.engine import make_url

from app.config.settings import EnvSettings
from scripts.acquisition_workflow_probe import candidate
from scripts.adr0072_gate_closure import DATABASE, OUT, PRIVATE, save

SAMPLES = [
    {"code": "600519", "namespace": "cn-sse", "year": 2023, "role": "development"},
    {"code": "000725", "namespace": "cn-szse", "year": 2024, "role": "development"},
    {"code": "835185", "namespace": "cn-bse", "year": 2024, "role": "development"},
    {
        "code": "603993",
        "namespace": "cn-sse",
        "year": 2024,
        "role": "development; v1 failed",
    },
    {
        "code": "603598",
        "namespace": "cn-sse",
        "year": 2024,
        "role": "development; revisions",
    },
    {
        "code": "601100",
        "namespace": "cn-sse",
        "year": 2024,
        "role": "reserved independent",
    },
    {
        "code": "002032",
        "namespace": "cn-szse",
        "year": 2024,
        "role": "reserved independent",
    },
    {
        "code": "920116",
        "namespace": "cn-bse",
        "year": 2024,
        "role": "reserved independent",
    },
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["register", "run", "tests"])
    parser.add_argument("--version", type=int, choices=[2, 3, 4], default=4)
    parser.add_argument("--codes")
    args = parser.parse_args()
    version = f"v{args.version}"
    roster_path = OUT / f"candidate-roster-{version}.json"
    if args.operation == "register":
        save(
            roster_path,
            {
                "candidate": candidate(),
                "registered_at": datetime.now(UTC).isoformat(),
                "samples": SAMPLES,
                "independence_search": {
                    "scopes": [
                        "backend/tests",
                        "scripts",
                        "docs/implementation",
                        "docs/evaluation",
                    ],
                    "method": "rg exact code word boundary or issuer name before registering v2",
                    "reserved_matches": 0,
                    "limitations": (
                        "Local searched scopes only; no inaccessible/external history claim"
                    ),
                },
                "v1_results_preserved": True,
                "production_enabled": False,
            },
        )
        return
    if json.loads(roster_path.read_bytes())["candidate"] != candidate():
        raise ValueError("Frozen candidate changed")
    if args.operation == "tests":
        env = {
            **os.environ,
            "FINTRACE_DATABASE_URL": make_url(EnvSettings().database_url)
            .set(database=DATABASE)
            .render_as_string(hide_password=False),
            "PYTHONUTF8": "1",
        }
        process = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "tests/test_acquisition_contracts.py",
                "tests/test_acquisition_verification.py",
                "tests/test_acquisition_source.py",
                "tests/test_acquisition_control.py",
                "tests/test_acquisition_actions_integration.py",
                "tests/test_acquisition_control_integration.py",
                "tests/test_acquisition_consumption_integration.py",
                "-o",
                "addopts=",
                "-q",
                "--tb=short",
                f"--junitxml=var/acquisition-20261108/gate-identity-{version}-integration.xml",
            ],
            cwd=ROOT / "backend",
            env=env,
            check=False,
        )
        sys.exit(process.returncode)
    requested = set(args.codes.split(",")) if args.codes else {s["code"] for s in SAMPLES}
    if not requested <= {s["code"] for s in SAMPLES}:
        raise ValueError("Requested subset includes a company outside the frozen roster")
    for sample in SAMPLES:
        if sample["code"] not in requested:
            continue
        if (PRIVATE / f"stop-{version}-after-current").exists():
            print(
                "Stopped before next sample; completed receipts remain immutable.",
                flush=True,
            )
            break
        name = version + "-" + sample["code"]
        output = PRIVATE / name
        if output.exists():
            raise ValueError(f"Existing output {name}; inspect and resume explicitly")
        command = [
            sys.executable,
            str(ROOT / "scripts/acquisition_workflow_probe.py"),
            "--manifest",
            str(ROOT / "backend/var/acquisition-20261108/source-deployment-v2.json"),
            "--sha256",
            "5bc47328825013bb0c1e0b25bdf6f50e0a43abdb1cef6bd9f6ad61e8f17e2095",
            "--database-record",
            str(OUT / "database-record-v1.json"),
            "--output",
            str(output),
            "--namespace",
            sample["namespace"],
            "--code",
            sample["code"],
            "--year",
            str(sample["year"]),
            "--sample-role",
            sample["role"],
        ]
        print(f"Starting frozen {version} sample {sample['code']}", flush=True)
        with (
            (PRIVATE / f"{name}.log").open("x", encoding="utf-8") as stdout,
            (PRIVATE / f"{name}.err").open("x", encoding="utf-8") as stderr,
        ):
            result = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=False)
        save(OUT / f"{name}-process-v1.json", {"exit_code": result.returncode})
        print(
            f"Finished frozen {version} sample {sample['code']}: {result.returncode}",
            flush=True,
        )
        if result.returncode:
            raise ValueError(f"{version} sample {sample['code']} failed; raw result retained")


if __name__ == "__main__":
    main()
