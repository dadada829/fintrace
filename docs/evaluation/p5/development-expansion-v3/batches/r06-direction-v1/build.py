"""展示三个尚未复核 R06 案例的明确方向判据，不把一般提醒价值当风险标签。"""

# ruff: noqa: E402

import json
import socket
import sys
from decimal import localcontext
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_growth_review import sha

from app.diligence.inputs import DiligenceInputs
from app.rules.equations import decimal_context
from app.runs.canonical import canonical_args_sha256

BASE = Path(__file__).parent
PACKET = BASE.parents[1]
EVIDENCE = ROOT / "docs/review/2026-10-18-p5-development-expansion"
SELECTION = (("orcl-2024", "2023-05-31"), ("orcl-2024", "2024-05-31"), ("wmt-2025", "2024-01-31"))


def build():
    existing_manifest = BASE / "manifest.json"
    if existing_manifest.exists():
        for name, digest in json.loads(existing_manifest.read_bytes())["files"].items():
            if sha((BASE / name).read_bytes()) != digest:
                raise ValueError("已冻结的方向复核材料变化")
    candidate_raw = (PACKET / "candidates.jsonl").read_bytes()
    if (
        sha(candidate_raw)
        != json.loads((PACKET / "manifest.json").read_bytes())["files"]["candidates.jsonl"]
    ):
        raise ValueError("冻结候选包变化")
    candidates = {c["case_id"]: c for c in map(json.loads, candidate_raw.splitlines())}
    source_manifest = json.loads((EVIDENCE / "r11-admission-v1/manifest.json").read_bytes())
    reviewed = set()
    for path in (PACKET / "reviews").glob("round-*/review.json"):
        records = json.loads(path.read_bytes())
        reviewed.update(r["case_id"] for r in (records if isinstance(records, list) else [records]))
    cases = []
    for key, end in SELECTION:
        case_id = f"dev:{key}:R06:duration:{end}"
        if case_id in reviewed and not existing_manifest.exists():
            raise ValueError("本批只展示尚未复核案例，不重复请求 G 批")
        candidate = candidates[case_id]
        inputs_raw = (EVIDENCE / "r11-admission-v1" / key / "inputs.json").read_bytes()
        expected = next(s for s in source_manifest["sources"] if s["source_id"] == key)
        if sha(inputs_raw) != expected["files"]["inputs.json"]:
            raise ValueError("来源输入与已保存的有效后继身份不符")
        inputs = DiligenceInputs.model_validate_json(inputs_raw)
        if not any(
            str(d.doc_id) == candidate["doc_id"] and d.file_sha256 == candidate["source_sha256"]
            for d in inputs.target.snapshot.analysis.documents
        ):
            raise ValueError("原候选与来源文档身份不符")
        periods = sorted(
            (p for p in inputs.target.snapshot.analysis.periods if str(p.kind) == "duration"),
            key=lambda p: p.end,
        )
        current = next(p for p in periods if str(p.end) == end)
        prior = max((p for p in periods if p.end < current.end), key=lambda p: p.end)
        if (current.start - prior.end).days != 1:
            raise ValueError("本批比较期间必须连续")
        selected = {}
        for role, metric, period in (
            ("prior_revenue", inputs.policy.revenue_metric, prior),
            ("current_revenue", inputs.policy.revenue_metric, current),
            ("prior_cfo", "cfo_operating", prior),
            ("current_cfo", "cfo_operating", current),
        ):
            matches = [
                f
                for f in inputs.target.snapshot.facts
                if f.metric_code == metric and f.period == period
            ]
            if len(matches) != 1:
                raise ValueError("计算输入缺失或歧义")
            fact = matches[0]
            if (fact.unit, fact.scale, fact.currency, str(fact.scope)) != (
                "million",
                1000000,
                "USD",
                "consolidated",
            ):
                raise ValueError("本批须为同口径合并金额、百万美元")
            selected[role] = fact
        if selected["prior_revenue"].value <= 0 or selected["prior_cfo"].value <= 0:
            raise ValueError("本批不对非正基数套用增长率")
        with localcontext(decimal_context(inputs.policy.equations.decimal)):
            revenue_growth = (
                selected["current_revenue"].value - selected["prior_revenue"].value
            ) / selected["prior_revenue"].value
            cfo_growth = (selected["current_cfo"].value - selected["prior_cfo"].value) / selected[
                "prior_cfo"
            ].value
            gap = revenue_growth - cfo_growth
            display = {
                "revenue_growth_percent": f"{revenue_growth * 100:.2f}",
                "cfo_growth_percent": f"{cfo_growth * 100:.2f}",
                "difference_percentage_points": f"{gap * 100:.2f}",
            }
        days = [(p.end - p.start).days + 1 for p in (prior, current)]
        if gap >= 0 or abs(days[1] - days[0]) > 1 or not all(365 <= n <= 366 for n in days):
            raise ValueError("本批须为已计算的反向增速及连续完整年度")
        if current.model_dump(mode="json") != candidate["period"]:
            raise ValueError("候选期间不同")
        cases.append(
            {
                "display_id": f"I{len(cases) + 1}",
                "case_id": case_id,
                "rule_code": "R06",
                "source_id": key,
                "source_url": candidate["source_url"],
                "source_sha256": candidate["source_sha256"],
                "candidate_sha256": canonical_args_sha256(candidate),
                "input_sha256": inputs.sha256,
                "input_file_sha256": sha(inputs_raw),
                "period": candidate["period"],
                "prior_period": prior.model_dump(mode="json"),
                "prior_days": days[0],
                "current_days": days[1],
                "day_count_difference": abs(days[1] - days[0]),
                "revenue_metric": inputs.policy.revenue_metric,
                "facts": {role: f.model_dump(mode="json") for role, f in selected.items()},
                "decimal_policy": inputs.policy.equations.decimal.model_dump(mode="json"),
                "revenue_growth": str(revenue_growth),
                "cfo_growth": str(cfo_growth),
                "growth_difference": str(gap),
                "display": display,
                "directional_condition": "revenue_growth_exceeds_cfo_growth",
                "source_consistency_review": None,
                "directional_judgment": None,
                "reviewed_label": None,
                "is_gold": False,
                "threshold": None,
                "runtime_period_policy_admitted": False,
            }
        )
    write_new(BASE / "cases.json", json_bytes(cases))
    lines = [
        "# 新增批次 I：收入增速是否高于经营现金流增速",
        "",
        "H 批已全部完成。本批为三个尚未复核的原有 R06 案例，不重复 G 批，也不增加原候选总数。",
        "本批只问一个具体条件：收入增速是否高于经营现金流增速？",
        "公司可能有商誉等其他风险，也可能有信息值得提及；这些都不自动表示出现了本项条件。",
        "",
        "金额为百万美元、合并口径，增速由原始金额直接计算；不年化、不取差值绝对值。",
        "",
        "| 编号 | 公司/本期末 | 上期收入 | 本期收入 | 上期经营现金流 | 本期经营现金流 | "
        "收入增速 | 现金流增速 | 差距（百分点） |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for c in cases:
        f, d = c["facts"], c["display"]
        values = [
            f[r]["value"] for r in ("prior_revenue", "current_revenue", "prior_cfo", "current_cfo")
        ]
        lines.append(
            f"| {c['display_id']} | {c['source_id']} / {c['period']['end']} | "
            + " | ".join(values)
            + f" | {d['revenue_growth_percent']}% | {d['cfo_growth_percent']}%"
            + f" | {d['difference_percentage_points']} |"
        )
    lines += ["", "## 原文、完整期间及口径", ""]
    for c in cases:
        p, q = c["prior_period"], c["period"]
        lines.append(
            f"- {c['display_id']}：[原年报]({c['source_url']})。"
            f"上期 {p['start']}～{p['end']}（{c['prior_days']} 天）；"
            f"本期 {q['start']}～{q['end']}（{c['current_days']} 天）。"
            f"收入口径 `{c['revenue_metric']}`。"
        )
    lines += [
        "",
        "Oracle 使用 total_revenue；Walmart 使用 net_sales，不把会员费等其他收入混入本批。",
        "完整事实身份、原始字符、源格定位及精确比值见 [cases.json](cases.json)。",
        "三个算式均显示现金流增长更快；这是准备者的计算结果，不代替你的独立核对。",
        "",
        "## 如何回复",
        "",
        "请逐项确认金额、日期和口径是否与原文一致，并回答是否出现本规则限定的‘收入增速高于经营现金流增速’。",
        "可以答‘出现 / 未出现 / 证据不足’。期间或口径有疑问请保留证据不足，不强行贴标签。",
        "仅说‘值得提醒’不能表达本批的方向判断；请使用上面明确的条件。",
        "本批结论仅针对该 R06 条件，不代表公司整体没有风险或不能提及现金流变化。",
        "本材料未生成 gold，未给这两份来源接入运行期间政策，未选择业务阈值或改变已保存的提醒意见。",
        "",
    ]
    write_new(BASE / "README.md", "\n".join(lines).encode())
    result = {
        "candidate_cases": len(cases),
        "source_documents": 2,
        "computed_reverse_growth_cases": 3,
        "independently_reviewed_cases": 0,
        "model_send_attempts": 0,
        "files": {name: sha((BASE / name).read_bytes()) for name in ("cases.json", "README.md")},
    }
    write_new(BASE / "manifest.json", json_bytes(result))
    return {k: v for k, v in result.items() if k != "files"}


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=AssertionError("方向复核准备禁止 TCP")):
        result = build()
    sys.stdout.write(json.dumps(result) + "\n")
