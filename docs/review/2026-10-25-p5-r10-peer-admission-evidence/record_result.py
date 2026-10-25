"""由真实作业、独立回查、快照算式和定向报告生成最终结果摘要。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay
from source import BASE, CIKS, OUT, PRIVATE, actor, encoded, plan, sha, verify_runtime, write_new


def main():
    verify_runtime()
    if replay.build() != (OUT / "calculation.json").read_bytes():
        raise ValueError("独立算式与冻结结果不一致")
    ingestion = json.loads((OUT / "ingestion.json").read_bytes())
    readback = json.loads((OUT / "readback.json").read_bytes())
    execution = json.loads((BASE / "execution-receipt.json").read_bytes())
    check = json.loads((PRIVATE / "owner-readback.json").read_text(encoding="utf-8-sig"))
    if check != {
        "qualified_facts": 9,
        "snapshots": 3,
        "readback": "passed",
        "model_send_attempts": 0,
    }:
        raise ValueError("负责人独立只读回查未通过")
    processes = json.loads((BASE / "engineering-start.json").read_bytes())
    if not processes or any(p["sid"] != plan()["engineering_sid"] for p in processes):
        raise ValueError("实际 Windows 进程身份不符")
    if (
        execution["status"] != "Completed"
        or execution["exit_code"] != 0
        or execution["sid"] != plan()["engineering_sid"]
        or readback["counts"]["facts"] != 9
        or readback["counts"]["ingest_jobs"] != 3
        or readback["counts"]["documents"] != 3
        or readback["counts"]["chunk_embeddings"]
        or readback["reader_has_insert"]
        or readback["transaction_read_only"] != "on"
    ):
        raise ValueError("实际退出或只读分母不符")
    raw = (PRIVATE / "snapshot-tests.xml").read_bytes()
    suite = ElementTree.fromstring(raw).find("testsuite")  # noqa: S314 -- 本机 pytest 报告
    if suite is None:
        raise ValueError("缺少真实快照定向测试")
    tests = {key: int(suite.attrib[key]) for key in ("tests", "failures", "errors", "skipped")}
    if tests != {"tests": 34, "failures": 0, "errors": 0, "skipped": 0}:
        raise ValueError("快照定向测试成绩不符")
    write_new(BASE / "snapshot-tests.xml", raw)
    write_new(BASE / "owner-readback.json", encoded(check | {"actor": actor()}))
    calculations = json.loads((OUT / "calculation.json").read_bytes())
    cases = []
    for ticker in CIKS:
        case = next(c for c in ingestion["cases"] if c["ticker"] == ticker)
        expected = (3, 1 if ticker == "S" else 0, 0, 0, 0, 0)
        observed = tuple(
            case["commit"][key]
            for key in (
                "written",
                "duplicates",
                "gaps",
                "unresolved_cells",
                "rejected_conflicts",
                "superseded",
            )
        )
        if observed != expected:
            raise ValueError("实际 Committer 分母不符")
        calculation = next(c for c in calculations if c["ticker"] == ticker)
        cases.append(case | {"calculation": calculation})
    summary = {
        "status": "actual_engineering_ingestion_and_independent_readback_passed",
        "producer_commit": "e4439f3",
        "preparation_commit": "cdbf699",
        "database": plan()["database"],
        "actual_engineering_actor": ingestion["actor"],
        "writer_role": ingestion["database_role"],
        "reader_role": readback["role"],
        "independent_check_actor": actor(),
        "counts": readback["counts"],
        "qualified_primary_facts": 9,
        "snapshots": 3,
        "equations_passed": 3,
        "snapshot_tests": tests | {"junit_seconds": suite.attrib["time"]},
        "preparation_tests_reused": 35,
        "cases": cases,
        "new_gold": 0,
        "peers_admitted": 0,
        "model_send_attempts": 0,
        "evidence_sha256": {
            path.relative_to(BASE).as_posix(): sha(path.read_bytes())
            for path in [
                *sorted(OUT.rglob("*.json")),
                *[
                    BASE / name
                    for name in (
                        "engineering-start.json",
                        "engineering-bootstrap.json",
                        "deployment-receipt.json",
                        "execution-receipt.json",
                        "owner-readback.json",
                        "snapshot-tests.xml",
                        "test_snapshots.py",
                        "record_result.py",
                    )
                ],
            ]
        },
    }
    write_new(BASE / "summary.json", encoded(summary))
    sys.stdout.write(encoded({"facts": 9, "snapshots": 3, "snapshot_tests_passed": 34}).decode())


if __name__ == "__main__":
    main()
