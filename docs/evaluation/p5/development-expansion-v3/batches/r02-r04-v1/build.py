"""生成资产/负债小计与收入毛利的十八项开发复核展示，不批准标签。"""

# ruff: noqa: E402

import hashlib
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p5_development_data import json_bytes, write_new

from app.diligence.inputs import DiligenceInputs

BASE = Path(__file__).parent
PACKET = BASE.parents[1]
EVIDENCE = ROOT / "docs/review/2026-10-18-p5-development-expansion/offline"
DEFINITIONS = {
    "R02": ("total_assets", "total_current_assets", "total_noncurrent_assets"),
    "R03": ("total_liabilities", "total_current_liabilities", "total_noncurrent_liabilities"),
}
TITLES = {
    "R02": "总资产 = 流动资产 + 非流动资产",
    "R03": "总负债 = 流动负债 + 非流动负债",
    "R04": "收入 = 成本 + 毛利",
}


def build():
    manifest = json.loads((PACKET / "manifest.json").read_bytes())
    original = (PACKET / "candidates.jsonl").read_bytes()
    if hashlib.sha256(original).hexdigest() != manifest["files"]["candidates.jsonl"]:
        raise ValueError("冻结候选变化")
    candidates = [json.loads(line) for line in original.splitlines()]
    bundles, cases = {}, []
    for candidate in candidates:
        code, key = candidate["rule_code"], candidate["source_id"]
        if code not in TITLES or candidate["proposed_triggered"] is not False:
            continue
        if key not in bundles:
            folder = (
                ROOT / "docs/review/2026-10-18-p5-completion/accepted/offline"
                if key == "aapl-2025"
                else EVIDENCE / ("wmt-2025-net-sales" if key == "wmt-2025" else key)
            )
            bundles[key] = DiligenceInputs.model_validate_json(
                (folder / "inputs.json").read_bytes()
            )
        bundle = bundles[key]
        roles = (
            DEFINITIONS.get(code)
            if code != "R04"
            else (bundle.policy.revenue_metric, "cost_of_revenue", "gross_profit")
        )
        if not roles or None in roles:
            raise ValueError("未明确收入口径")
        selected = {}
        for role in roles:
            matching = [
                f
                for f in bundle.target.snapshot.facts
                if f.metric_code == role and f.period.model_dump(mode="json") == candidate["period"]
            ]
            if len(matching) != 1:
                raise ValueError("所需独立输入缺失或歧义")
            fact = matching[0]
            if fact.model_dump(mode="json") not in candidate["facts"]:
                raise ValueError("展示输入不属于原候选")
            if (fact.scope.value, fact.currency, fact.unit, fact.scale) != (
                "consolidated",
                "USD",
                "million",
                1000000,
            ):
                raise ValueError("本批统一展示百万美元合并口径")
            selected[role] = fact.model_dump(mode="json")
        values = [
            next(
                f.value
                for f in bundle.target.snapshot.facts
                if str(f.fact_id) == selected[r]["fact_id"]
            )
            for r in roles
        ]
        total, part_a, part_b = values
        cases.append(
            {
                "case_id": candidate["case_id"],
                "rule_code": code,
                "source_id": key,
                "source_url": candidate["source_url"],
                "source_sha256": candidate["source_sha256"],
                "period": candidate["period"],
                "facts": selected,
                "roles": roles,
                "policy_sha256": bundle.policy.sha256,
                "sum_of_parts": str(part_a + part_b),
                "total_minus_parts": str(total - part_a - part_b),
                "arithmetic_balances": total == part_a + part_b,
                "source_consistency_review": None,
                "reviewed_label": None,
                "is_gold": False,
            }
        )
    counts = {code: sum(c["rule_code"] == code for c in cases) for code in TITLES}
    if counts != {"R02": 4, "R03": 2, "R04": 12} or not all(
        c["arithmetic_balances"] for c in cases
    ):
        raise ValueError("本批实际数目或数学结果不符")
    cases.sort(key=lambda c: tuple(TITLES).index(c["rule_code"]))
    for index, case in enumerate(cases, 1):
        case["display_id"] = f"D{index}"
    write_new(BASE / "cases.json", json_bytes(cases))
    lines = [
        "# 小计与毛利核对批次 D",
        "",
        f"本批来自 {len(bundles)} 份已消费原年报，共十八个原有开发案例，全部尚未独立复核。",
        "各项数学结果均已检查，不能据此替代你对原文和口径的独立核对。",
        "",
        "单位均为百万美元、合并口径。每行按显示的期间核对；R04 收入口径单列，不混用。",
        "",
    ]
    numbering = 0
    for code in TITLES:
        lines += [
            "## " + code + "：" + TITLES[code],
            "",
            "| 编号 | 公司/期间 | 总额 | 组成项一 | 组成项二 | 二者之和 | 收入口径 |",
            "|---|---|---:|---:|---:|---:|---|",
        ]
        for case in (c for c in cases if c["rule_code"] == code):
            numbering += 1
            values = [case["facts"][r]["value"] for r in case["roles"]]
            p = case["period"]
            period = p["end"] if p["start"] is None else p["start"] + " ～ " + p["end"]
            revenue = case["roles"][0] if code == "R04" else "—"
            lines.append(
                f"| D{numbering} | {case['source_id']} / {period} "
                f"| {values[0]} | {values[1]} | {values[2]} "
                f"| {case['sum_of_parts']} | {revenue} |"
            )
        lines += [""]
    lines += [
        "## 原文和核对范围",
        "",
        "R02/R03 查看 Consolidated Balance Sheets；R04 查看合并利润表中对应收入、成本与毛利。",
        "WMT 按 net sales 核对，排除会员费等其他收入；不使用此前被隔离的 total revenues 试跑。",
        "完整事实 ID、原始字符、源格坐标、期间与摘要见 [cases.json](cases.json)。",
        "",
    ]
    for key in bundles:
        c = next(c for c in cases if c["source_id"] == key)
        lines.append(f"- [{key} 原年报]({c['source_url']})")
    lines += [
        "",
        "可以逐行回复，例如“D1：原文一致、口径一致，未发现不平衡”。",
        "仅在核对全部十八行后，才整体回复“D1～D18：原文及口径均一致，均未发现不平衡”。",
        "未核对或有疑问的行请标明编号；不能把未核对当负例。",
        "",
    ]
    write_new(BASE / "README.md", "\n".join(lines).encode())
    result = {
        "candidate_cases": len(cases),
        "rules": counts,
        "source_documents": len(bundles),
        "arithmetically_balanced_cases": sum(c["arithmetic_balances"] for c in cases),
        "independently_reviewed_cases": 0,
        "model_send_attempts": 0,
        "files": {
            name: hashlib.sha256((BASE / name).read_bytes()).hexdigest()
            for name in ("cases.json", "README.md")
        },
    }
    write_new(BASE / "manifest.json", json_bytes(result))
    return {k: v for k, v in result.items() if k != "files"}


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线准备禁止 TCP")):
        result = build()
    sys.stdout.write(json.dumps(result) + "\n")
