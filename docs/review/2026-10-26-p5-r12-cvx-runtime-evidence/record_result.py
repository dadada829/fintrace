"""核对真实登记与独立重放、产品候选版本及最终门禁，汇总本案。"""

# 固定目录先进入模块路径；仅输出最终计数。
# ruff: noqa: E402, T201

import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path[:0] = [
    str(Path(__file__).resolve().parent),
    str(Path(__file__).resolve().parents[3] / "backend"),
]
from common import BASE, PRIVATE, ROOT, load, save, sha
from run import checked_result

from app.diligence.inputs import DiligenceInputs

if __name__ == "__main__":
    bundle = DiligenceInputs.model_validate(load(BASE / "artifacts/inputs.json"))
    if bundle != DiligenceInputs.model_validate(load(BASE / "prepared-inputs.json")):
        raise ValueError("实际输入与冻结候选不同")
    result = checked_result(bundle)
    if result.model_dump(mode="json") != load(BASE / "artifacts/r12-result.json"):
        raise ValueError("实际规则结果不同")
    registration = load(BASE / "artifacts/registration.json")
    for kind in ("engineering", "owner"):
        reader = load(BASE / f"artifacts/{kind}-reader.json")
        if (reader["input_sha256"], reader["rule_result_sha256"], reader["outcome"]) != (
            bundle.sha256,
            result.sha256,
            "triggered",
        ):
            raise ValueError("独立读回与实际登记不一致")
    manifest = load(BASE / "runtime-manifest.json")
    git = ROOT / ".git"
    if not git.exists():
        raise ValueError("汇总只能在负责人仓库执行")
    git_executable = shutil.which("git")
    if git_executable is None:
        raise ValueError("缺少本机 Git")
    # 本机已解析的 Git 路径及固定只读参数，不接受外部命令输入。
    tree = subprocess.check_output(  # noqa: S603
        [git_executable, "rev-parse", "116d54d^{tree}"], cwd=ROOT, text=True
    ).strip()
    if tree != manifest["producer_candidate_tree"]:
        raise ValueError("执行候选与实际产品提交树不符")
    for relative, digest in manifest["files"].items():
        if sha((ROOT / relative).read_bytes()) != digest:
            raise ValueError(f"执行文件版本变化：{relative}")
    if load(BASE / "deployment-receipt.json")["verified_files"] != len(manifest["files"]):
        raise ValueError("传输文件数量不符")
    gate_path = PRIVATE / "reference-commit-final.log"
    gate = gate_path.read_text(encoding="utf-8")
    for label in ("uv 依赖锁一致性", "ruff 检查", "ruff 格式检查", "backend 快速测试"):
        if not any(
            label in line and line.rstrip().endswith("Passed") for line in gate.splitlines()
        ):
            raise ValueError(f"产品门禁未通过：{label}")
    suites = {}
    for name, file, count in (
        ("preflight", "preflight-tests.xml", 13),
        ("postflight", "postflight-final-tests.xml", 7),
    ):
        # 只解析本机 pytest 生成的固定 JUnit 文件，不接收用户 XML。
        attributes = ET.parse(BASE / file).getroot().find("testsuite").attrib  # noqa: S314
        if attributes["tests"] != str(count) or any(
            attributes[k] != "0" for k in ("failures", "errors", "skipped")
        ):
            raise ValueError("运行检查未全部通过")
        suites[name] = {
            k: attributes[k] for k in ("tests", "failures", "errors", "skipped", "time")
        }
    gold_path = ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence/label-summary.json"
    gold = load(gold_path)
    if (gold["development_gold"], gold["positive"], gold["negative"]) != (74, 36, 38):
        raise ValueError("Gold 基线已变化")
    save(
        BASE / "product-gate.json",
        {
            "product_commit": "116d54d",
            "candidate_tree": tree,
            "backend_non_integration_gate": "passed",
            "lint": "passed",
            "format": "passed",
            "lock": "passed",
            "gate_log_sha256": sha(gate_path.read_bytes()),
            "reference_focused_tests": 9,
            "combined_focused_tests": 44,
            "counts_note": (
                "9 项包含在 44 项聚焦集合中；提交钩子隐藏成功测试 stdout，不补猜全量数量"
            ),
        },
    )
    save(
        BASE / "summary.json",
        {
            "baseline_commit": "204cdf7",
            "product_commit": "116d54d",
            "status": "actual_engineering_registration_and_native_r12_independent_replays_passed",
            "database": registration["database"],
            "writer_role": registration["role"],
            "source_binding_sha256": bundle.target.snapshot.environment.binding_sha256,
            "input_sha256": bundle.sha256,
            "policy_sha256": bundle.policy.sha256,
            "rule_result_sha256": result.sha256,
            "rule_code": "R12",
            "outcome": result.outcome,
            "reporting_period": result.period.model_dump(mode="json"),
            "registered_inputs": 1,
            "qualified_receipts": 1,
            "qualified_number_occurrences": 6,
            "reference_occurrences": 4,
            "date_occurrences": 2,
            "financial_amount_occurrences": 0,
            "annual_numeric_facts": 0,
            "independent_reader_replays": 2,
            "frozen_execution_files": len(manifest["files"]),
            "source_database_writes": 0,
            "new_business_input_rows": 1,
            "model_send_attempts": 0,
            "new_gold": 0,
            "new_independent_judgments": 0,
            "development_gold": gold["development_gold"],
            "positive": gold["positive"],
            "negative": gold["negative"],
            "tests": suites,
            "report_published": False,
            "workflow_run_created": False,
            "thresholds_selected": False,
            "remaining": ["其他 R12 样本及阈值/独立性缺口", "三份在线开发报告 M4 与总体 M5"],
            "gold_baseline_sha256": sha(gold_path.read_bytes()),
            "evidence_sha256": {
                str(p.relative_to(BASE)).replace("\\", "/"): sha(p.read_bytes())
                for p in sorted(BASE.rglob("*"))
                if p.is_file()
                and p.suffix in {".py", ".ps1", ".json", ".xml"}
                and p.name != "summary.json"
            },
        },
    )
    print("R12 实际登记 1 份、原生触发 1 项、独立读回 2 次；13+7 检查通过，Gold 74 不变")
