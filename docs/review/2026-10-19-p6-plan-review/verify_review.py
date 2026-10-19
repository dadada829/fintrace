"""核验审查资产与方案约束；文本检查不证明 P6 实现安全。"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
ADR = ROOT / "docs/adr/0057-p6-tool-governance-and-human-approval.md"
REPORT = BASE.with_suffix(".md")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def run(command: list[str]) -> dict:
    # 命令只由下方固定列表组成，路径取自本脚本；不接受命令行或文档中的命令文本。
    completed = subprocess.run(  # noqa: S603
        command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8"
    )
    return {
        "command": command,
        "exit_code": completed.returncode,
        "stdout": completed.stdout.strip(),
        "stderr": completed.stderr.strip(),
    }


def verify() -> dict:
    baseline = read_json(BASE / "baseline.json")
    rounds = read_json(BASE / "rounds.json")
    text = ADR.read_text(encoding="utf-8")
    report = REPORT.read_text(encoding="utf-8")
    required = {
        "F-01": ["session 内原语", "审计写入或 FK 校验失败则整个迁移回滚"],
        "F-02": ["L2/L3 必须独占一个动作组", "组级准入"],
        "F-03": ["on_denied=stop|replan", "不能把 denied 改成 succeeded"],
        "F-04": ["create_request_id", "创建去重与动作创建同事务"],
        "F-05": ["stdio 子进程不是沙箱", "不使用 `innerHTML`", "JSON 解析/整体缓冲前"],
        "F-06": ["查询也校验权限", "权威的最终", "reconcile:decide"],
        "F-07": ["governance_resource_pins", "同一份已核验内容"],
        "F-08": ["候选确实延伸了上次外部可信链头", "禁止从待查数据库自动信任新的 genesis"],
        "F-09": ["至少 40 个具名矩阵单元", "MAX_REPLANS=2", "不能只检查全部请求均被拒绝"],
        "F-10": ["同一条持久资源行", "资源锁之后不得再锁其他 run"],
        "F-11": ["approval_grants", "同一 call 最多一个未闭合许可", "原动作/审批内容不原地覆盖"],
        "F-12": ["专用的单工具组模板", "有界的过期扫描器", "不依赖浏览器"],
        "F-13": [
            "governance_principals",
            "authorization_version",
            "API 和 worker 在事务内按主体重新读取",
        ],
        "F-14": ["authority_run_id", "effect_key", "不能绕过同一效果的未决状态"],
        "F-15": ["旧许可仍有效且完全未消费", "过期及终态不原地复活", "到期对象"],
        "F-16": ["旧发送方已可靠停止", "暂停旧 owner 而不终止", "仅本地 lease 到期不够"],
    }
    contracts = {
        key: all(needle in text for needle in needles) for key, needles in required.items()
    }
    changed_sources = [
        rel
        for rel, expected in baseline["implementation_sha256"].items()
        if not (ROOT / rel).is_file() or digest(ROOT / rel) != expected
    ]
    snapshot_changes = [
        rel
        for rel, expected in baseline["snapshot_sha256"].items()
        if digest(BASE / "before" / rel) != expected
    ]
    bad_rounds = [
        item["round"]
        for item in rounds["rounds"]
        if digest(ROOT / item["candidate_path"]) != item["candidate_sha256"]
    ]
    missing_links = []
    link_count = 0
    for path in (ADR, REPORT):
        for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if "://" in target or target.startswith("#"):
                continue
            link_count += 1
            if not (path.parent / target.split("#", 1)[0]).resolve().exists():
                missing_links.append({"file": str(path.relative_to(ROOT)), "target": target})
    spec = importlib.util.spec_from_file_location("p6_plan_inspection", BASE / "inspect_plan.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    actual_inspection = json.loads(json.dumps(module.inspect(), ensure_ascii=False))
    commands = [
        [str(ROOT / "backend/.venv/Scripts/python.exe"), str(BASE / "protocol_witnesses.py")],
        [
            str(ROOT / "backend/.venv/Scripts/ruff.exe"),
            "check",
            "--config",
            "backend/pyproject.toml",
            str(BASE),
        ],
        [
            str(ROOT / "backend/.venv/Scripts/ruff.exe"),
            "format",
            "--check",
            "--config",
            "backend/pyproject.toml",
            str(BASE),
        ],
        ["git", "diff", "--check", "--", "docs/adr/README.md", "docs/review/README.md"],
    ]
    results = [run(command) for command in commands]
    witnesses_match = results[0]["exit_code"] == 0 and json.loads(
        results[0]["stdout"]
    ) == read_json(BASE / "protocol-witnesses.json")
    findings = [finding for item in rounds["rounds"] for finding in item["findings"]]
    checks = {
        "document_contracts": all(contracts.values()),
        "adr_sections": all(
            heading in text
            for heading in (
                "## 背景",
                "## 决策",
                "## 理由",
                "## 备选方案",
                "## 代价",
                "## 触发重新评估的条件",
            )
        ),
        "decisions": re.findall(r"^### (D\d+)\.", text, re.M) == [f"D{i}" for i in range(1, 12)],
        "work_packages": re.findall(r"^\| (WP\d{2})：", text, re.M)
        == [f"WP{i:02}" for i in range(1, 7)],
        "findings_accounted": findings == list(required)
        and re.findall(r"^\| (F-\d{2}) ", report, re.M) == list(required),
        "last_round_no_new_findings": rounds["rounds"][-1]["findings"] == [],
        "proposal_status": "提议，待采纳" in text,
        "original_snapshots_unchanged": not snapshot_changes,
        "round_snapshots_unchanged": not bad_rounds,
        "implementation_unchanged": not changed_sources,
        "local_links": not missing_links,
        "inspection_replays": actual_inspection == read_json(BASE / "inspection.json"),
        "protocol_witnesses_replay": witnesses_match,
        "text_format": all(
            contents.endswith("\n")
            and contents.count("```") % 2 == 0
            and all(line == line.rstrip() for line in contents.splitlines())
            for contents in (text, report)
        ),
        "quality_commands": all(result["exit_code"] == 0 for result in results),
    }
    return {
        "scope": "proposal_review_only",
        "rounds": len(rounds["rounds"]),
        "findings": len(findings),
        "document_contracts": contracts,
        "document_contracts_passed": sum(contracts.values()),
        "implementation_files_verified": len(baseline["implementation_sha256"]),
        "changed_implementation_files": changed_sources,
        "local_document_links_checked": link_count,
        "missing_links": missing_links,
        "checks": checks,
        "commands": results,
        "business_tests_executed": False,
        "p6_runtime_executed": False,
        "database_executed": False,
        "model_send_attempts": 0,
        "passed": all(checks.values()),
    }


if __name__ == "__main__":
    result = verify()
    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    raise SystemExit(0 if result["passed"] else 1)
