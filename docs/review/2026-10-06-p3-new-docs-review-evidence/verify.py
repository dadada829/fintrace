"""核验十项文档修正、原稿/历史保护、本地链接与证据脚本质量。"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = Path(__file__).resolve().parent
REPORT = "docs/review/2026-10-06-p3-new-docs-review.md"
IMPL = "docs/implementation/"
DRAFT = IMPL + "2026-10-06-p3-task0-protocol-gates-draft.md"
DECISIONS = IMPL + "2026-10-06-p3-d2-d3-decision-checklist.md"
INSTANCE = IMPL + "2026-10-06-p3-eval-instance-bootstrap.md"
BOOTSTRAP = IMPL + "2026-10-06-p3-freeze-bootstrap.md"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    git = shutil.which("git")
    if not git:
        raise SystemExit("Git 不可用")
    baseline = json.loads((EVIDENCE / "baseline.json").read_text("utf-8"))
    probe = json.loads((EVIDENCE / "probe-final-result.json").read_text("utf-8"))
    allowed = set(baseline["allowed"])
    bodies = {name: (ROOT / name).read_text("utf-8") for name in allowed | {REPORT}}
    draft, decisions, instance = (bodies[name] for name in (DRAFT, DECISIONS, INSTANCE))
    gates = json.loads(re.search(r"```json\n(.*?)\n```", draft, re.S).group(1))
    policy_paths = [
        "performance.lexical_p95_abs_max_ms",
        "performance.whole_retrieval_p95_abs_max_ms",
        "performance.load_profile",
        "performance.p95_algorithm",
        "coverage.required_slice_definitions",
        "coverage.negative_control_min_count_per_category",
        "metrics.ndcg_relevance_gain_ideal_dedup_contract",
        "statistics.resampling_method",
        "statistics.resamples",
        "statistics.seed",
        "statistics.small_group_policy",
        "calibration.fit_method",
        "calibration.sufficiency_label_contract",
        "calibration.optimization_target",
        "calibration.threshold_selection_and_ties",
        "calibration.min_positive_negative_per_path",
        "calibration.dev_pass_thresholds",
        "producer_compatibility.source_identity_value_anchor_contract",
        "producer_compatibility.allowed_nonsevere_difference_policy",
    ]
    absent, unfilled = [], []
    for path in policy_paths:
        node = gates
        for key in path.split("."):
            if not isinstance(node, dict) or key not in node:
                absent.append(path)
                break
            node = node[key]
        else:
            if node is None:
                unfilled.append(path)
    draft_executable = (
        gates["status"] == "adopted-frozen"
        and gates["adoption"]["lexical_experiment_rules"] == "adopted"
        and gates["adoption"]["new_thresholds_and_policies"] == "adopted"
        and not absent
        and not unfilled
    )
    config_match = re.search(r"三项静态默认均 \*\*(\d+) s\*\*", draft)
    original_instance = EVIDENCE / baseline["originals"][INSTANCE]["snapshot"]
    holdout = gates["holdout_independent"]
    regressions = {
        "ND-01": all(
            "沿用提议" in line and "继承（§5.2" not in line
            for line in draft.splitlines()
            if "| T0-11 |" in line
        )
        and "已采纳业务门继续有效" in draft
        and gates["adoption"]["lexical_experiment_rules"] == "pending",
        "ND-02": config_match is not None
        and all(
            float(config_match.group(1)) == timeout
            for timeout in probe["static_config"]["model_timeouts_s"].values()
        )
        and "健康检查预算" in draft,
        "ND-03": not absent
        and len(unfilled) == len(policy_paths)
        and not draft_executable
        and {
            "coverage",
            "denominators",
            "metrics",
            "statistics",
            "calibration",
            "producer_compatibility",
            "bindings",
        }.issubset(gates)
        and "Input Incomplete" in draft,
        "ND-04": {
            "lexical_p95_abs_max_ms",
            "whole_retrieval_p95_abs_max_ms",
            "load_profile",
            "p95_algorithm",
        }.issubset(gates["performance"])
        and gates["performance"]["judge"] == "each_round_all_gates_pass"
        and "request_deadline_s" not in gates["budgets"]
        and "不替代 p95 预算" in draft
        and not draft_executable,
        "ND-05": gates["consumption"]["first_candidate_access"]
        == "persist_irreversible_event_before_read"
        and gates["consumption"]["gold_access"] == "isolated_scoring_after_candidate_outputs_sealed"
        and gates["consumption"]["preparation"] == "isolated_logged_no_candidate_execution"
        and "hash 不能成为" in decisions
        and "准备角色不运行待选 ranker"
        in bodies["docs/adr/0031-p3-eval-corpus-and-freeze-strategy.md"],
        "ND-06": gates["acceptance"]["p2_v5_archive_commit"]
        == probe["p2_v5_formal_commit"].split()[0]
        and gates["acceptance"]["p2_v5_manifest_sha256"]
        == sha(ROOT / "docs/reviews/p2-core-labels-v5/manifest.json")
        and "v3" in probe["p2_commit_claimed_in_original_draft"]
        and "695b5c3" not in draft,
        "ND-07": "执行未开始" not in bodies[BOOTSTRAP]
        and "已有必填缺项" in bodies[BOOTSTRAP]
        and f"**{probe['p3_scripts_count']} 个 p3_*.py**" in bodies[BOOTSTRAP]
        and all(
            Path(name).name in bodies[IMPL + "README.md"] for name in (DRAFT, DECISIONS, INSTANCE)
        )
        and "草案 v0.2" in decisions,
        "ND-08": (ROOT / INSTANCE).read_bytes().startswith(original_instance.read_bytes())
        and probe["blocks_index_proved_by"] == ["fts-gate.txt"]
        and "blocks 索引由 `fts-gate.txt`" in instance
        and "rolsuper=true" in instance
        and probe["database"]["transaction_read_only"] == "on"
        and all(count == 0 for count in probe["database"]["rows"].values()),
        "ND-09": probe["holdout_min_at_30"] == 6
        and probe["holdout_min_at_31"] == 7
        and "ceil(0.20 × roster 总文档数)" in decisions
        and "31 份，至少需 7 份" in decisions
        and "ceil(0.20" in gates["coverage"]["holdout_min_formula"],
        "ND-10": holdout["paired_no_regression_applies_if"] == "bm25_promoted_on_dev"
        and holdout["baseline_acceptance_requires_absolute_gates"]
        and holdout["primary_complete_net_min"]
        == holdout["lexical_complete_net_min"]
        == holdout["final_complete_net_min"]
        == 0
        and "不能因此把 baseline 的 P3 验收判失败" in draft,
    }
    findings_positions = {
        "ND-01": (DRAFT, "拍板前**没有任何门生效**"),
        "ND-02": (DRAFT, "2.0/3.0/5.0 s"),
        "ND-03": (DRAFT, "## 11. 机器可读"),
        "ND-04": (DRAFT, "请求总 deadline"),
        "ND-05": (INSTANCE, "消费 Holdout 前所有摄入/标注均不得启动"),
        "ND-06": (DRAFT, "695b5c3"),
        "ND-07": (BOOTSTRAP, "执行未开始"),
        "ND-08": (INSTANCE, "blocks (doc_id, order_index) 索引"),
        "ND-09": (DECISIONS, "6/30 = 20%"),
        "ND-10": (DRAFT, "候选相对 baseline 的 Primary/最终 Complete"),
    }
    original_locations = {}
    for finding, (name, needle) in findings_positions.items():
        original = (EVIDENCE / baseline["originals"][name]["snapshot"]).read_text("utf-8")
        line = next(i for i, body in enumerate(original.splitlines(), 1) if needle in body)
        original_locations[finding] = {
            "file": name,
            "line": line,
            "snapshot": baseline["originals"][name]["snapshot"],
        }
    output = EVIDENCE / "verification.json"
    output.touch(exist_ok=True)
    broken, fence_errors, local_count = [], [], 0
    for name, body in bodies.items():
        if len(re.findall(r"^```", body, re.M)) % 2:
            fence_errors.append(name)
        for match in re.finditer(r"\[[^\]\n]+\]\(([^)\n]+)\)", body):
            target = match.group(1).strip().strip("<>")
            if urlsplit(target).scheme or target.startswith("#"):
                continue
            local_count += 1
            if not (ROOT / name).parent.joinpath(unquote(target.split("#", 1)[0])).exists():
                broken.append({"file": name, "target": target})
    changed = [
        name
        for name, expected in baseline["files"].items()
        if not (ROOT / name).is_file() or sha(ROOT / name) != expected
    ]
    names = set(
        subprocess.check_output(  # noqa: S603 — 固定只读命令
            [git, "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT
        )
        .decode("utf-8")
        .strip("\0")
        .split("\0")
    )
    unexpected_new = [
        name
        for name in sorted(names - baseline["files"].keys())
        if name != REPORT and not (ROOT / name).is_relative_to(EVIDENCE)
    ]
    originals = {
        name: sha(EVIDENCE / item["snapshot"]) == item["sha256"]
        for name, item in baseline["originals"].items()
    }
    quality = []
    for args in (["check"], ["format", "--check"]):
        run = subprocess.run(  # noqa: S603 — 固定本地质量门
            [
                str(ROOT / "backend/.venv/Scripts/ruff.exe"),
                *args,
                "--config",
                str(ROOT / "backend/pyproject.toml"),
                str(EVIDENCE / "probe.py"),
                str(EVIDENCE / "verify.py"),
            ],
            cwd=ROOT,
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        quality.append(
            {"args": args, "exit_code": run.returncode, "stdout": run.stdout, "stderr": run.stderr}
        )
    head = subprocess.check_output([git, "rev-parse", "HEAD"], cwd=ROOT).decode().strip()  # noqa: S603 — 固定只读命令
    finding_ids = re.findall(r"^\| (ND-\d{2}) \|", bodies[REPORT], re.M)
    result = {
        "head": head,
        "baseline_file_count": len(baseline["files"]),
        "protected_file_count": len(baseline["files"].keys() - allowed),
        "changed_existing_files": sorted(changed),
        "unexpected_existing_changes": sorted(set(changed) - allowed),
        "unexpected_new_files": unexpected_new,
        "original_snapshots_preserved": originals,
        "historical_execution_document_prefix_preserved": regressions["ND-08"],
        "original_finding_locations": original_locations,
        "regressions": regressions,
        "regression_pass_count": sum(regressions.values()),
        "missing_policy_field_definitions": absent,
        "unfilled_policy_values": unfilled,
        "draft_executable": draft_executable,
        "probe_source_hash_matches": probe["probe_script_sha256"] == sha(EVIDENCE / "probe.py"),
        "finding_count": len(finding_ids),
        "markdown_file_count": len(bodies),
        "local_link_count": local_count,
        "broken_local_links": broken,
        "unbalanced_fences": fence_errors,
        "quality_checks": quality,
        "document_sha256": {name: sha(ROOT / name) for name in sorted(bodies)},
    }
    result["passed"] = (
        head == baseline["head"]
        and all(regressions.values())
        and not result["unexpected_existing_changes"]
        and not unexpected_new
        and all(originals.values())
        and not broken
        and not fence_errors
        and len(set(finding_ids)) == len(finding_ids) == 10
        and all(item["exit_code"] == 0 for item in quality)
        and result["probe_source_hash_matches"]
    )
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(
        json.dumps(
            {
                key: value
                for key, value in result.items()
                if key not in ("document_sha256", "original_finding_locations")
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
