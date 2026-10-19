"""从本次 JUnit 原始结果合并最终状态，重复用例采用最后一次有效结果。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree

DIRECTORY = Path(__file__).resolve().parent
ROOT = DIRECTORY.parents[2]
FINAL_XML = [
    "unit-final.xml",
    "integration-first.xml",
    "integration-followup.xml",
    "recovery-integration.xml",
    "recovery-transport-final.xml",
    "transport-integration-final.xml",
    "affected-valid.xml",
]


def summarize() -> dict:
    final = {}
    runs = []
    for name in FINAL_XML:
        root = ElementTree.parse(DIRECTORY / name).getroot()
        cases = root.findall(".//testcase")
        runs.append({"junit": name, "collected_results": len(cases)})
        for case in cases:
            key = (case.attrib["classname"], case.attrib["name"])
            status = "passed"
            for result in ("failure", "error", "skipped"):
                if case.find(result) is not None:
                    status = result
                    break
            final[key] = {"status": status, "evidence": name}

    groups = {"p6": {}, "migration_contract": {}, "affected_p4_p5": {}}
    for key, result in final.items():
        classname, _ = key
        group = (
            "p6" if "test_p6_" in classname
            else "migration_contract" if "test_migration_file_discipline" in classname
            else "affected_p4_p5"
        )
        statuses = groups[group]
        status = result["status"]
        statuses[status] = statuses.get(status, 0) + 1

    source_paths = [
        "backend/app/gating/identity.py", "backend/app/gating/approvals.py",
        "backend/app/gating/repository.py", "backend/app/gating/gateway.py",
        "backend/app/gating/api.py", "backend/app/gating/page.py",
        "backend/app/gating/audit.py", "backend/app/gating/sql.py",
        "backend/app/mcp/types.py", "backend/app/mcp/client.py",
        "backend/app/runs/executor.py", "backend/app/runs/worker.py",
        "backend/migrations/versions/20261019_1800_p6_audit_identity.py",
        "backend/tests/test_p6_code_review.py", "backend/tests/test_p6_gateway_review.py",
        "backend/tests/test_p6_audit_chain.py", "backend/tests/test_p6_mcp_protocol.py",
        "backend/tests/test_p6_governance_flow_integration.py",
        "backend/tests/test_p6_migration_integration.py", "scripts/p6_probe_approval_page.cjs",
    ]
    hashes = {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in source_paths}
    fingerprint = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    failures = [
        {"test": "::".join(key), **result} for key, result in final.items()
        if result["status"] != "passed"
    ]
    return {
        "groups": groups, "unique_tests": len(final), "unresolved_results": failures,
        "runs": runs, "code_sha256": fingerprint, "source_sha256": hashes,
        "validation_mode": "本次增量验证；未运行 P6 冻结总验收",
    }


if __name__ == "__main__":
    summary = summarize()
    (DIRECTORY / "verification.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({key: value for key, value in summary.items() if key != "source_sha256"},
                     ensure_ascii=False, indent=2))
    if summary["unresolved_results"]:
        raise SystemExit(1)
