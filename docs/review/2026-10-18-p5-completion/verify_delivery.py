"""Read back frozen P5 engineering artifacts; no database or model connection required."""

import hashlib
import json
import socket
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

from app.diligence.analysis import DiligenceAnalysis, render_diligence, verify_diligence
from app.diligence.inputs import DiligenceInputs
from app.runs.canonical import canonical_args_sha256


def main():
    directory = Path(__file__).parent / "accepted"
    proof = json.loads((directory / "verification.json").read_text(encoding="utf-8"))
    candidate = json.loads((directory / "candidate-final.json").read_text(encoding="utf-8"))
    if canonical_args_sha256(candidate["manifest"]) != proof["candidate_sha256"]:
        raise ValueError("Frozen candidate identity differs")
    publication = Path(__file__).parent / "publication"
    changes = json.loads((publication / "format-changes.json").read_text(encoding="utf-8"))["changes"]
    for name, digest in candidate["manifest"]["files"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            change = changes.get(name)
            if not change or change["before_sha256"] != digest:
                raise ValueError(f"Source changed: {name}")
            if hashlib.sha256((publication / change["original"]).read_bytes()).hexdigest() != digest:
                raise ValueError(f"Original source changed: {name}")
            if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != change["after_sha256"]:
                raise ValueError(f"Publication source changed: {name}")
    for name, digest in proof["evidence_files"].items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Evidence changed: {name}")
    for name, count in (("unit-final", 342), ("postgres", 100)):
        suites = ET.parse(directory / "checks" / f"{name}.xml").findall(".//testsuite")
        if sum(int(s.get("tests", 0)) for s in suites) != count or any(
            int(s.get("errors", 0)) + int(s.get("failures", 0)) + int(s.get("skipped", 0))
            for s in suites
        ):
            raise ValueError("Engineering check result differs")
    with patch.object(socket.socket, "connect", side_effect=AssertionError("TCP forbidden")):
        inputs = DiligenceInputs.model_validate_json((directory / "offline/inputs.json").read_bytes())
        report = DiligenceAnalysis.model_validate_json((directory / "offline/report.json").read_bytes())
        verify_diligence(report, inputs)
        rendered = render_diligence(report)
        if rendered.markdown != (directory / "offline/report.md").read_text(encoding="utf-8"):
            raise ValueError("Rendered report differs")
    if proof["quality"]["status"] != "blocked" or proof["owned_schema_cleanup"]["remaining"]:
        raise ValueError("Delivery boundary differs")
    print(json.dumps({"source_files": len(candidate["manifest"]["files"]), "unit": 342,
                      "postgres": 100, "unbound": rendered.unbound_occurrences,
                      "quality": "blocked", "real_model_send_attempts": 0,
                      "publication_format_changes": len(changes)}))


if __name__ == "__main__":
    main()
