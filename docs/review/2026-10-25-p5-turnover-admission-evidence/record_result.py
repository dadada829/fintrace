"""由真实工程收据、三快照、独立回查和最终测试生成本批验收结果。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay
from source import BASE, OUT, PRIVATE, actor, encoded, plan, sha, spec, verify_runtime, write_new


def main():
    verify_runtime()
    calculation = replay.build()
    if encoded(calculation) != (OUT / "calculation.json").read_bytes():
        raise ValueError("独立五组算式不符")
    execution = json.loads((BASE / "execution-receipt.json").read_bytes())
    if (execution["status"], execution["exit_code"], execution["sid"]) != (
        "Completed",
        0,
        plan()["engineering_sid"],
    ):
        raise ValueError("真实执行未完成")
    started = json.loads((BASE / "engineering-start.json").read_bytes())
    if not started or any(p["sid"] != plan()["engineering_sid"] for p in started):
        raise ValueError("实际 Python 进程身份不符")
    owner = json.loads((PRIVATE / "owner-readback.json").read_text(encoding="utf-8-sig"))
    if owner != {
        "qualified_facts": 19,
        "snapshots": 3,
        "readback": "passed",
        "model_send_attempts": 0,
    }:
        raise ValueError("负责人实际只读回查未通过")
    receipt = json.loads((OUT / "ingestion.json").read_bytes())
    reader = json.loads((OUT / "readback.json").read_bytes())
    counts = reader["counts"]
    if (
        (
            counts["documents"],
            counts["facts"],
            counts["ingest_jobs"],
            counts["entities"],
            counts["chunk_embeddings"],
        )
        != (10, 19, 10, 3, 0)
        or reader["transaction_read_only"] != "on"
        or reader["reader_has_insert"]
    ):
        raise ValueError("实际分母或只读权限不符")
    expected = {
        d["source"]["source_id"]: (d["written"], d["duplicates"], 0, 0, 0, 0)
        for d in spec()["documents"]
    }
    for record in receipt["commits"]:
        if (
            tuple(
                record["commit"][k]
                for k in (
                    "written",
                    "duplicates",
                    "gaps",
                    "unresolved_cells",
                    "rejected_conflicts",
                    "superseded",
                )
            )
            != expected[record["source_id"]]
        ):
            raise ValueError("实际 Committer 裁决不符")
    reports = {}
    for name, total in (("preflight-tests", 32), ("snapshot-tests", 19)):
        raw = (PRIVATE / (name + ".xml")).read_bytes()
        suite = ElementTree.fromstring(raw).find("testsuite")  # noqa: S314 -- 本机 pytest 报告
        if suite is None or {
            k: int(suite.attrib[k]) for k in ("tests", "failures", "errors", "skipped")
        } != {"tests": total, "failures": 0, "errors": 0, "skipped": 0}:
            raise ValueError("定向验收最终报告不符")
        write_new(BASE / (name + ".xml"), raw)
        reports[name] = {
            k: suite.attrib[k] for k in ("tests", "failures", "errors", "skipped", "time")
        }
    mapping = []
    for record in calculation["comparisons"]:
        case = next(
            c
            for c in json.loads((BASE / "review-cases.json").read_bytes())
            if c["case_id"] == record["case_id"]
        )
        ticker = {"Microsoft": "MSFT", "Walmart": "WMT", "Oracle": "ORCL"}[case["issuer"]]
        mapping.append(
            {
                "case_id": record["case_id"],
                "display_id": record["display_id"],
                "ticker": ticker,
                "actual_entity_id": receipt["entities"][ticker],
                "snapshot_sha256": calculation["snapshots"][ticker],
                "source_roles": record["source_roles"],
                "original_notice_migrated": False,
            }
        )
    write_new(BASE / "input-identity-map.json", encoded(mapping))
    write_new(BASE / "owner-readback.json", encoded(owner | {"actor": actor()}))
    gate = json.loads((BASE / "product-gate.json").read_bytes())
    if not all(gate["checks"].values()) or gate["producer_commit"][:7] != spec()["producer_commit"]:
        raise ValueError("产品版本或完整门禁不符")
    package = json.loads((PRIVATE / "package.json").read_bytes())
    value = {
        "status": "actual_engineering_admission_and_independent_readback_passed",
        "producer_commit": spec()["producer_commit"],
        "actual_engineering_actor": receipt["actor"],
        "independent_check_actor": actor(),
        "database": reader["database"],
        "writer_role": receipt["database_role"],
        "reader_role": reader["role"],
        "counts": counts,
        "qualified_primary_facts": 19,
        "snapshots": 3,
        "comparisons": 5,
        "committer_written": sum(c["commit"]["written"] for c in receipt["commits"]),
        "committer_duplicates": sum(c["commit"]["duplicates"] for c in receipt["commits"]),
        "calculation": calculation,
        "tests": reports,
        "transfer_files": package["files"],
        "new_gold": 0,
        "development_gold": 74,
        "new_source_families": 0,
        "model_send_attempts": 0,
        "threshold_selected": False,
        "product_gate": gate,
        "evidence_sha256": {
            p.relative_to(BASE).as_posix(): sha(p.read_bytes())
            for p in sorted(BASE.rglob("*"))
            if p.is_file()
            and p.suffix in {".py", ".json", ".xml", ".ps1"}
            and p.name != "summary.json"
            and "__pycache__" not in p.parts
        },
    }
    write_new(BASE / "summary.json", encoded(value))
    sys.stdout.write(
        encoded({"facts": 19, "snapshots": 3, "comparisons": 5, "tests_passed": 51}).decode()
    )


if __name__ == "__main__":
    main()
