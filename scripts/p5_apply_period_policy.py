"""落实用户采纳的完整年度一天容差，离线验证期间与 R06 方向边界。"""

from __future__ import annotations

import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.analysis import (
    DiligenceAnalysis,
    analyze_diligence,
    render_diligence,
    verify_diligence,
)
from app.diligence.contracts import AnalysisPeriod
from app.diligence.inputs import DiligenceInputs
from app.rules.engine import InputUnavailableError, Selection, evaluate_rules
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_growth_review import sha

BASE = ROOT / "docs/review/2026-10-18-p5-development-expansion"
PACKET = ROOT / "docs/evaluation/p5/development-expansion-v3"
OUT = BASE / "period-policy-v1"


def updated_inputs(previous):
    data = previous.model_dump(mode="json")
    durations = [
        p for p in data["target"]["snapshot"]["analysis"]["periods"] if p["kind"] == "duration"
    ]
    if len(durations) != 3 or any(
        not 360
        <= (AnalysisPeriod.model_validate(p).end - AnalysisPeriod.model_validate(p).start).days + 1
        <= 371
        for p in durations
    ):
        raise ValueError("本政策只用于已登记的三期完整年度，不推广到季度或任意期间")
    data["policy"]["max_period_day_difference"] = 1
    data["policy"]["threshold_basis"] = (
        "用户采纳的已核验连续完整年度政策：同口径、天数差不超过一天；"
        "53/52 周仅展示并排除直接校准。不年化、不改变 R06 方向；所有业务阈值保持未配置。"
    )
    updated = DiligenceInputs.model_validate(data)
    if updated.policy.divergence_threshold is not None or updated.target != previous.target:
        raise ValueError("期间政策不得改动事实或擅自冻结增速阈值")
    return updated


def build():
    cases = json.loads((PACKET / "batches/r06-growth-v1/cases.json").read_bytes())
    records_raw = (PACKET / "reviews/round-007/review.json").read_bytes()
    records = json.loads(records_raw)
    if len(records) != 6 or any(r["responses"][-1]["exact_answer"] != "全部" for r in records):
        raise ValueError("缺少用户针对全部 G 批的采纳记录")
    sources, comparisons, diagnostics = [], [], []
    with patch.object(socket.socket, "connect", side_effect=AssertionError("期间政策验证禁止 TCP")):
        for key in ("aapl-2025", "msft-2025", "amzn-2025"):
            folder = BASE / "r05-admission-v1" / key
            previous = DiligenceInputs.model_validate_json((folder / "inputs.json").read_bytes())
            old_report = DiligenceAnalysis.model_validate_json(
                (folder / "report.json").read_bytes()
            )
            updated = updated_inputs(previous)
            report = analyze_diligence(updated)
            verify_diligence(report, updated)
            rendered = render_diligence(report)
            before = {(r.code, r.period.sha256): r for r in old_report.rules}
            for result in report.rules:
                prior = before[(result.code, result.period.sha256)]
                if (result.outcome, result.reason, result.inputs, result.measures) != (
                    prior.outcome,
                    prior.reason,
                    prior.inputs,
                    prior.measures,
                ):
                    raise ValueError("仅冻结期间政策时不应改变既有规则结果")
            if rendered.unbound_occurrences:
                raise ValueError("后继报告存在未绑定数字")
            files = {
                "inputs.json": updated.model_dump_json().encode(),
                "report.json": report.model_dump_json().encode(),
                "report.md": rendered.markdown.encode(),
            }
            for name, raw in files.items():
                write_new(OUT / key / name, raw)
            sources.append(
                {
                    "source_id": key,
                    "previous_input_sha256": previous.sha256,
                    "input_sha256": updated.sha256,
                    "report_sha256": report.sha256,
                    "files": {name: sha(raw) for name, raw in files.items()},
                }
            )
            # 零仅用于方向边界诊断，绝不写入上面的后继运行输入。
            diagnostic_data = updated.model_dump(mode="json")
            diagnostic_data["policy"]["divergence_threshold"] = "0"
            diagnostic_input = DiligenceInputs.model_validate(diagnostic_data)
            rule_results = {
                r.period.sha256: r for r in evaluate_rules(diagnostic_input, codes=("R06",))
            }
            for case in (c for c in cases if c["source_id"] == key):
                period = AnalysisPeriod.model_validate(case["period"])
                try:
                    prior = Selection(updated, period, []).previous()
                    if prior.model_dump(mode="json") != case["prior_period"]:
                        raise ValueError("比较期间与复核材料不一致")
                    accepted, reason = True, None
                except InputUnavailableError as exc:
                    accepted, reason = False, exc.reason
                comparisons.append(
                    {
                        "display_id": case["display_id"],
                        "case_id": case["case_id"],
                        "accepted": accepted,
                        "reason": reason,
                        "day_count_difference": case["day_count_difference"],
                    }
                )
                result = rule_results[period.sha256]
                diagnostics.append(
                    {
                        "display_id": case["display_id"],
                        "growth_difference": case["growth_difference"],
                        "reviewed_notice_judgment": "worthy_of_separate_notice",
                        "outcome_at_diagnostic_zero_threshold": str(result.outcome),
                        "reason": result.reason,
                    }
                )
    if sum(c["accepted"] for c in comparisons) != 5 or comparisons[0]["accepted"]:
        raise ValueError("期间结果须为五组接受、G1 排除直接比较")
    constraints = {
        "diagnostic_only": True,
        "tested_threshold": "0",
        "approved_runtime_threshold": None,
        "cases": diagnostics,
        "nonnegative_threshold_can_represent_all_six_notices": False,
        "usable_r06_positive_cases": ["G2", "G4"],
        "usable_r06_negative_cases": [],
        "threshold_calibrated": False,
        "reason": (
            "零是当前单向规则允许的最宽松阈值；反向差值仍不触发，G1 被期间政策拒绝。"
            "两个正例且无负例不足以校准。"
        ),
    }
    write_new(OUT / "comparisons.json", json_bytes(comparisons))
    write_new(OUT / "calibration-constraints.json", json_bytes(constraints))
    result = {
        "schema_version": "p5-complete-annual-period-policy-v1",
        "sources": sources,
        "maximum_day_difference": 1,
        "accepted_comparisons": 5,
        "excluded_comparisons": 1,
        "runtime_divergence_threshold": None,
        "review_record_sha256": sha(records_raw),
        "adr_sha256": sha((ROOT / "docs/adr/0056-p5-annual-period-comparability.md").read_bytes()),
        "model_send_attempts": 0,
        "unbound_occurrences": 0,
        "files": {
            name: sha((OUT / name).read_bytes())
            for name in ("comparisons.json", "calibration-constraints.json")
        },
    }
    write_new(OUT / "manifest.json", json_bytes(result))
    return {k: v for k, v in result.items() if k not in {"sources", "files"}}


if __name__ == "__main__":
    sys.stdout.write(json.dumps(build()) + "\n")
