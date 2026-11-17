"""Record the complete identity-fix denominator, including unknown source transfers."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.acquisition_workflow_probe import candidate
from scripts.adr0072_gate_closure import OUT, PRIVATE, save


def read(path):
    return json.loads(path.read_bytes())


def main():
    roster = read(OUT / "candidate-roster-v3.json")
    if roster["candidate"] != candidate():
        raise ValueError("Frozen identity candidate changed")
    measurements = []
    for sample in roster["samples"]:
        reports = [
            read(path) for path in (PRIVATE / ("v3-" + sample["code"])).glob("result-*.json")
        ]
        if len(reports) != 1:
            raise ValueError("Missing or multiple raw measurements; inspect explicitly")
        report = reports[0]
        measurements.append(
            {
                "sample": sample,
                "acquisition_id": report["acquisition_id"],
                "stage": report["stage"],
                "reason": report["reason"],
                "run_status": report["run_status"],
                "counts": report.get("counts"),
                "model_requests": report["model_requests"],
                "new_http_requests": report["new_http_requests"],
                "source_usage": report["source_usage_after"],
                "directory_usage": report.get("directory_usage"),
                "steps": report["steps"],
                "binding": report.get("binding"),
            }
        )
    checks = []
    for name in ("gate-identity-v3-unit.xml", "gate-identity-v3-integration.xml"):
        suite = (
            ElementTree.parse(  # noqa: S314 - local pytest output
                ROOT / "backend/var/acquisition-20261108" / name
            )
            .getroot()
            .find("testsuite")
        )
        checks.append({"name": name, **suite.attrib})
    result = {
        "candidate": roster["candidate"],
        "measurements": measurements,
        "completed": sum(m["stage"] == "completed" for m in measurements),
        "denominator": len(measurements),
        "retained_original_failures": "gate-result-v1.json and v2 raw outputs",
        "checks": checks,
        "real_identity_recheck": read(OUT / "identity-readback-v3.json"),
        "g1_closed": False,
        "g1_open": [
            "three independent first measurements incomplete after staging-capacity rejection",
            "unknown transfers retain observed bytes and are not automatically resent",
            (
                "CMOC company-section heading merged with prior definiti"
                "on in persisted P1; identity remains unproven"
            ),
            (
                "real same-byte distinct-announcement and historical-byt"
                "e qualification matrix incomplete"
            ),
        ],
        "g2_accepted_candidate": "candidate-roster-v1.json; separate historical isolated result",
        "six_checks_acceptance_claimed": False,
        "production_enabled": False,
    }
    save(OUT / "identity-gate-result-v3.json", result)
    print(
        json.dumps(
            {
                "completed": result["completed"],
                "denominator": len(measurements),
                "g1_closed": False,
            }
        )
    )


if __name__ == "__main__":
    main()
