"""生成六个既有 R06 开发案例的独立判断材料，不预设标签或阈值。"""

# ruff: noqa: E402

import hashlib
import json
import socket
import sys
from decimal import localcontext
from itertools import pairwise
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p5_development_data import json_bytes, write_new

from app.diligence.inputs import DiligenceInputs
from app.rules.equations import decimal_context
from app.runs.canonical import canonical_args_sha256

BASE = Path(__file__).parent
PACKET = BASE.parents[1]
EVIDENCE = ROOT / "docs/review/2026-10-18-p5-development-expansion/r05-admission-v1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    candidates_raw = (PACKET / "candidates.jsonl").read_bytes()
    if (
        sha(candidates_raw)
        != json.loads((PACKET / "manifest.json").read_bytes())["files"]["candidates.jsonl"]
    ):
        raise ValueError("原候选包变化")
    candidates = {c["case_id"]: c for c in map(json.loads, candidates_raw.splitlines())}
    admission = json.loads((EVIDENCE / "manifest.json").read_bytes())
    cases = []
    for key in ("aapl-2025", "msft-2025", "amzn-2025"):
        inputs_raw = (EVIDENCE / key / "inputs.json").read_bytes()
        expected = next(s for s in admission["sources"] if s["source_id"] == key)
        if sha(inputs_raw) != expected["files"]["inputs.json"]:
            raise ValueError("当前输入身份变化")
        inputs = DiligenceInputs.model_validate_json(inputs_raw)
        periods = sorted(
            (p for p in inputs.target.snapshot.analysis.periods if str(p.kind) == "duration"),
            key=lambda p: p.end,
        )
        for prior, current in pairwise(periods):
            case_id = f"dev:{key}:R06:duration:{current.end}"
            candidate = candidates[case_id]
            if candidate["period"] != current.model_dump(mode="json"):
                raise ValueError("原候选期间不同")
            facts = {}
            for role, metric, period in (
                ("prior_revenue", inputs.policy.revenue_metric, prior),
                ("current_revenue", inputs.policy.revenue_metric, current),
                ("prior_cfo", "cfo_operating", prior),
                ("current_cfo", "cfo_operating", current),
            ):
                matching = [
                    f
                    for f in inputs.target.snapshot.facts
                    if f.metric_code == metric and f.period == period
                ]
                if len(matching) != 1:
                    raise ValueError("增速输入缺失或歧义")
                facts[role] = matching[0]
            if facts["prior_revenue"].value <= 0 or facts["prior_cfo"].value <= 0:
                raise ValueError("本批仅展示正基数案例，不对负基数套用增速")
            with localcontext(decimal_context(inputs.policy.equations.decimal)):
                revenue_growth = (
                    facts["current_revenue"].value - facts["prior_revenue"].value
                ) / facts["prior_revenue"].value
                cash_growth = (facts["current_cfo"].value - facts["prior_cfo"].value) / facts[
                    "prior_cfo"
                ].value
                difference = revenue_growth - cash_growth
            current_days = (current.end - current.start).days + 1
            prior_days = (prior.end - prior.start).days + 1
            cases.append(
                {
                    "display_id": f"G{len(cases) + 1}",
                    "case_id": case_id,
                    "source_id": key,
                    "source_url": candidate["source_url"],
                    "source_sha256": candidate["source_sha256"],
                    "candidate_sha256": canonical_args_sha256(candidate),
                    "input_sha256": inputs.sha256,
                    "period": candidate["period"],
                    "prior_period": prior.model_dump(mode="json"),
                    "current_days": current_days,
                    "prior_days": prior_days,
                    "day_count_difference": abs(current_days - prior_days),
                    "revenue_metric": inputs.policy.revenue_metric,
                    "facts": {role: f.model_dump(mode="json") for role, f in facts.items()},
                    "decimal_policy": inputs.policy.equations.decimal.model_dump(mode="json"),
                    "revenue_growth": str(revenue_growth),
                    "cfo_growth": str(cash_growth),
                    "growth_difference": str(difference),
                    "display_revenue_growth_percent": f"{revenue_growth * 100:.2f}",
                    "display_cfo_growth_percent": f"{cash_growth * 100:.2f}",
                    "display_difference_percentage_points": f"{difference * 100:.2f}",
                    "source_consistency_review": None,
                    "period_comparability_review": None,
                    "notice_judgment": None,
                    "reviewed_label": None,
                    "is_gold": False,
                    "threshold": None,
                }
            )
    if len(cases) != 6:
        raise ValueError("本批应为三个目标的六个既有案例")
    write_new(BASE / "cases.json", json_bytes(cases))
    lines = [
        "# 新增批次 G：收入增长与经营现金流增长",
        "",
        "A～F 已完成复核；本批六个原有 R06 案例尚待独立判断。",
        "R06 关注收入增长是否明显快于经营活动带来的现金增长，提示进一步检查现金转化。",
        "这不是算式平衡问题；数字一致后，还需要逐行判断是否值得在报告中提醒。",
        "没有预填正负标签，没有据此配置统一阈值，也不推定异常成因。",
        "",
        "## 原始金额与增速",
        "",
        "金额为百万美元、合并口径；差距 = 收入增速 − 经营现金流增速，单位是百分点。",
        "负差距表示经营现金流增长更快，不将负号变成绝对值。显示保留两位小数，精确值见 cases.json。",
        "",
        "| 编号 | 公司/本期末 | 上期收入 | 本期收入 | 上期经营现金流 | 本期经营现金流 | "
        "收入增速 | 现金流增速 | 差距（百分点） |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for case in cases:
        values = [
            case["facts"][r]["value"]
            for r in ("prior_revenue", "current_revenue", "prior_cfo", "current_cfo")
        ]
        lines.append(
            f"| {case['display_id']} | {case['source_id']} / {case['period']['end']} | "
            + " | ".join(values)
            + f" | {case['display_revenue_growth_percent']}%"
            + f" | {case['display_cfo_growth_percent']}%"
            + f" | {case['display_difference_percentage_points']} |"
        )
    lines += [
        "",
        "## 期间长度也需要判断",
        "",
        "| 编号 | 上期完整期间/天数 | 本期完整期间/天数 | 天数差 |",
        "|---|---|---|---:|",
    ]
    for case in cases:
        p, q = case["prior_period"], case["period"]
        lines.append(
            f"| {case['display_id']} | {p['start']} ～ {p['end']} / {case['prior_days']} 天"
            f" | {q['start']} ～ {q['end']} / {case['current_days']} 天"
            f" | {case['day_count_difference']} |"
        )
    lines += [
        "",
        "AAPL 的 G1 涉及 53 周与 52 周年度；其余差一天的行涉及闰年。",
        "没有对天数差进行年化或擅自放宽期间政策；可以判为不可比或证据不足，继续保留缺口。",
        "",
        "## 原年报与复核方法",
        "",
    ]
    for key in ("aapl-2025", "msft-2025", "amzn-2025"):
        case = next(c for c in cases if c["source_id"] == key)
        lines.append(
            f"- [{key} 原年报]({case['source_url']})："
            "合并利润表及现金流量表，并结合现金流变动说明。"
        )
    lines += [
        "",
        "全部事实 ID、源格定位、原文字符及精确计算见 [cases.json](cases.json)。",
        "请逐行回复三项：①金额/原文是否一致；②两个期间能否直接比较；③收入相对现金流的增速差是否值得提醒。",
        "第三项可答“值得提醒 / 无需提醒 / 证据不足”；无需强行给尚不能判断的行贴标签。",
        "例如“G1：原文一致；期间暂时判断不了；证据不足”。这是格式示例，不是建议结论。",
        "仅核对数字不等于批准提醒判断；本批答复也不直接批准统一阈值、付费或上线。",
        "",
    ]
    write_new(BASE / "README.md", "\n".join(lines).encode())
    result = {
        "candidate_cases": len(cases),
        "source_documents": 3,
        "independently_reviewed_cases": 0,
        "calibrated_thresholds": 0,
        "model_send_attempts": 0,
        "files": {name: sha((BASE / name).read_bytes()) for name in ("cases.json", "README.md")},
    }
    write_new(BASE / "manifest.json", json_bytes(result))
    return {k: v for k, v in result.items() if k != "files"}


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=AssertionError("增速复核准备禁止 TCP")):
        result = build()
    sys.stdout.write(json.dumps(result) + "\n")
