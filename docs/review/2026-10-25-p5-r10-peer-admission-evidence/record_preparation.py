"""从真实预检报告和准备材料生成准备阶段摘要，不生成摄取结果。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import BASE, PRIVATE, encoded, sha, spec, verify_runtime, write_new


def main():
    manifest = verify_runtime()
    raw = (PRIVATE / "preflight-tests.xml").read_bytes()
    suite = ElementTree.fromstring(raw).find("testsuite")  # noqa: S314 -- 本机 pytest 报告
    if suite is None:
        raise ValueError("缺少真实 pytest 报告")
    tests = {key: int(suite.attrib[key]) for key in ("tests", "failures", "errors", "skipped")}
    if tests != {"tests": 35, "failures": 0, "errors": 0, "skipped": 0}:
        raise ValueError("预检分母或成绩变化")
    ready = json.loads((BASE / "database-ready.json").read_bytes())
    package = json.loads((PRIVATE / "package.json").read_bytes())
    if (
        any(ready["initial_counts"].values())
        or ready["actual_engineering_ingestion_started"]
        or package["maintenance_credentials_copied"]
        or package["files"] != len(manifest["files"]) + 1
        or package["runtime_manifest_sha256"] != sha((BASE / "runtime-manifest.json").read_bytes())
    ):
        raise ValueError("准备收据与空库或执行包不一致")
    write_new(BASE / "preflight-tests.xml", raw)
    write_new(BASE / "preflight-tests.log", (PRIVATE / "preflight-tests.log").read_bytes())
    write_new(
        BASE / "preparation-summary.json",
        encoded(
            {
                "status": "prepared_awaiting_actual_engineering_bootstrap",
                "producer_commit": "e4439f3",
                "cases": [case["source"]["ticker"] for case in spec()["cases"]],
                "original_files": package["original_files"],
                "runtime_files": package["files"],
                "preflight": tests | {"junit_seconds": suite.attrib["time"]},
                "database_readiness": ready,
                "maintenance_credentials_copied": False,
                "engineering_ingestion_verified": False,
                "snapshots_verified": 0,
                "new_gold": 0,
                "peers_admitted": 0,
                "model_send_attempts": 0,
                "evidence_sha256": {
                    name: sha((BASE / name).read_bytes())
                    for name in (
                        "source-spec.json",
                        "runtime-manifest.json",
                        "environment-plan.json",
                        "database-ready.json",
                        "test_preflight.py",
                        "preflight-tests.xml",
                    )
                },
            }
        ),
    )
    sys.stdout.write("三案准备阶段摘要已由实际报告生成；未生成摄取验收结果。\n")


if __name__ == "__main__":
    main()
