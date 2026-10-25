"""从真实工程收据、只读回查、快照和测试报告生成 Meta 最终精确结果。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay
from source import BASE, OUT, PRIVATE, actor, encoded, plan, sha, verify_runtime, write_new


def main():
    verify_runtime()
    gate = json.loads((BASE / "product-gate.json").read_bytes())
    if not all(gate["checks"].values()) or gate["producer_commit"][:7] != "d4b0903":
        raise ValueError("产品提交门禁未通过或版本不符")
    if replay.build() != (OUT / "calculation.json").read_bytes():
        raise ValueError("独立算式与冻结快照不一致")
    receipt = json.loads((OUT / "ingestion.json").read_bytes())
    readback = json.loads((OUT / "readback.json").read_bytes())
    execution = json.loads((BASE / "execution-receipt.json").read_bytes())
    check = json.loads((PRIVATE / "owner-readback.json").read_text(encoding="utf-8-sig"))
    expected = {
        "qualified_facts": 4,
        "snapshots": 1,
        "readback": "passed",
        "model_send_attempts": 0,
    }
    if check != expected or (execution["status"], execution["exit_code"], execution["sid"]) != (
        "Completed",
        0,
        plan()["engineering_sid"],
    ):
        raise ValueError("实际退出或负责人只读回查未通过")
    processes = json.loads((BASE / "engineering-start.json").read_bytes())
    if not processes or any(p["sid"] != plan()["engineering_sid"] for p in processes):
        raise ValueError("实际工程进程归属变化")
    counts = readback["counts"]
    if (
        counts["facts"],
        counts["documents"],
        counts["ingest_jobs"],
        counts["chunk_embeddings"],
    ) != (4, 1, 1, 0):
        raise ValueError("实际事实、原件、作业或向量分母不符")
    if readback["transaction_read_only"] != "on" or readback["reader_has_insert"]:
        raise ValueError("reader 权限不符")
    case = receipt["cases"][0]
    commit = case["commit"]
    if tuple(
        commit[key]
        for key in (
            "written",
            "duplicates",
            "gaps",
            "unresolved_cells",
            "rejected_conflicts",
            "superseded",
        )
    ) != (4, 0, 0, 0, 0, 0):
        raise ValueError("Committer 实际写入、拒收或冲突分母不符")
    reports = {}
    for name, filename, total in (
        ("preflight-tests", "preflight-tests", 20),
        ("snapshot-tests", "snapshot-tests-final", 17),
    ):
        raw = (PRIVATE / f"{filename}.xml").read_bytes()
        suite = ElementTree.fromstring(raw).find("testsuite")  # noqa: S314 -- 本机 pytest 报告
        if suite is None or {
            k: int(suite.attrib[k]) for k in ("tests", "failures", "errors", "skipped")
        } != {"tests": total, "failures": 0, "errors": 0, "skipped": 0}:
            raise ValueError("定向检查报告不符")
        reports[name] = {
            k: suite.attrib[k] for k in ("tests", "failures", "errors", "skipped", "time")
        }
        write_new(BASE / f"{name}.xml", raw)
    write_new(BASE / "owner-readback.json", encoded(check | {"actor": actor()}))
    value = {
        "status": "actual_engineering_admission_and_independent_readback_passed",
        "producer_commit": "d4b0903",
        "product_gate": gate,
        "actual_engineering_actor": receipt["actor"],
        "database": plan()["database"],
        "writer_role": receipt["database_role"],
        "reader_role": readback["role"],
        "independent_check_actor": actor(),
        "counts": counts,
        "qualified_primary_facts": 4,
        "snapshots": 1,
        "case": case,
        "calculation": json.loads((OUT / "calculation.json").read_bytes()),
        "tests": reports,
        "new_gold": 0,
        "new_source_families": 0,
        "threshold_selected": False,
        "model_send_attempts": 0,
        "evidence_sha256": {
            p.relative_to(BASE).as_posix(): sha(p.read_bytes())
            for p in [
                *sorted(OUT.rglob("*.json")),
                *[
                    BASE / name
                    for name in (
                        "source-spec.json",
                        "product-gate.json",
                        "runtime-manifest.json",
                        "environment-plan.json",
                        "database-ready.json",
                        "engineering-start.json",
                        "execution-receipt.json",
                        "owner-readback.json",
                        "preflight-tests.xml",
                        "snapshot-tests.xml",
                        "test_preflight.py",
                        "test_snapshots.py",
                        "record_result.py",
                    )
                ],
            ]
        },
    }
    write_new(BASE / "summary.json", encoded(value))
    sys.stdout.write(encoded({"facts": 4, "snapshots": 1, "tests_passed": 37}).decode())


if __name__ == "__main__":
    main()
