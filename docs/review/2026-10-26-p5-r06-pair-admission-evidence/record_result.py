"""固定两案实际工程摄取、只读快照、独立算式及同环境验收结果。"""

# 固定目录先进入搜索路径；本机 pytest XML 为可信本地产物。
# ruff: noqa: T201

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay import build
from source import BASE, OUT, ROOT, encoded, plan, sha, verify_runtime, write_new


def load(path):
    return json.loads(path.read_bytes())


if __name__ == "__main__":
    verify_runtime()
    raw = build()
    if raw != (OUT / "calculation.json").read_bytes():
        raise ValueError("真实快照与独立算式不同")
    ingestion = load(OUT / "ingestion.json")
    execution = load(BASE / "execution-receipt.json")
    owner = load(BASE / "owner-readback.json")
    if (
        execution["status"] != "Completed"
        or execution["exit_code"] != 0
        or (
            execution["sid"] != plan()["engineering_sid"]
            or owner["actor"]["sid"] != "S-1-5-21-209110835-2573414607-402027490-1003"
            or owner["database"] != plan()["database"]
            or owner["role"] != plan()["reader_role"]
            or owner["readback"]["readback"] != "passed"
        )
    ):
        raise ValueError("实际工程身份、退出状态或独立读回缺失")
    counts = load(OUT / "readback.json")["counts"]
    if (
        counts["documents"],
        counts["facts"],
        counts["ingest_jobs"],
        counts["chunk_embeddings"],
    ) != (2, 8, 2, 0):
        raise ValueError("实际分母与本批范围不同")
    tests = ET.parse(BASE / "engineering-tests.xml").getroot().find("testsuite").attrib  # noqa: S314
    if tests["tests"] != "25" or any(tests[k] != "0" for k in ("failures", "errors", "skipped")):
        raise ValueError("同工程解释器 25 项检查未全部通过")
    for case in ingestion["cases"]:
        if (
            case["commit"]["written"],
            case["commit"]["duplicates"],
            case["commit"]["gaps"],
            case["commit"]["rejected_conflicts"],
            case["commit"]["superseded"],
            case["commit"]["unresolved_cells"],
        ) != (4, 0, 0, 0, 0, 0):
            raise ValueError("实际事实裁决不符")
    gold_path = ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence/label-summary.json"
    gold = load(gold_path)
    if (gold["development_gold"], gold["positive"], gold["negative"]) != (74, 36, 38):
        raise ValueError("Gold 基线变化")
    summary = {
        "baseline_commit": "44c7935",
        "product_commit": "116d54d",
        "status": "actual_engineering_two_source_ingestion_and_independent_snapshots_passed",
        "engineering_actor": ingestion["actor"],
        "independent_actor": owner["actor"],
        "database": plan()["database"],
        "writer_role": plan()["writer_role"],
        "reader_role": plan()["reader_role"],
        "counts": counts,
        "qualified_primary_facts": 8,
        "snapshots": 2,
        "diagnostic_calculations": load(OUT / "calculation.json")["cases"],
        "tests": {k: tests[k] for k in ("tests", "failures", "errors", "skipped", "time")},
        "new_gold": 0,
        "new_independent_judgments": 0,
        "development_gold": 74,
        "positive": 36,
        "negative": 38,
        "model_send_attempts": 0,
        "new_source_families": 0,
        "threshold_selected": False,
        "new_comparison_policy_adopted": False,
        "gold_baseline_sha256": sha(gold_path.read_bytes()),
        "remaining": [
            "两案期间比较的适用业务政策及阈值未新增采纳",
            "R10 固定同业候选的剩余原生输入与画像／政策资格",
            "M4/M5",
        ],
        "automatic_next_phase": "r10_fixed_peer_native_input_source_completion",
        "evidence_sha256": {
            p.relative_to(BASE).as_posix(): sha(p.read_bytes())
            for p in sorted(BASE.rglob("*"))
            if p.is_file()
            and p.suffix in {".py", ".ps1", ".json", ".xml"}
            and p.name != "summary.json"
        },
    }
    write_new(BASE / "summary.json", encoded(summary))
    print("2 实际作业／8 主表事实／2 双年度快照及 25 同环境检查通过；Gold 74，模型 0")
