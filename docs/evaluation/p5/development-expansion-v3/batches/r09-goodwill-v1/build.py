"""整理十个既有商誉/权益案例，不预设风险标签或业务阈值。"""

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


def build():
    raw = (PACKET / "candidates.jsonl").read_bytes()
    if sha(raw) != json.loads((PACKET / "manifest.json").read_bytes())["files"]["candidates.jsonl"]:
        raise ValueError("原候选包变化")
    candidates = {c["case_id"]: c for c in map(json.loads, raw.splitlines())}
    cases = []
    for key in ("msft-2025", "amzn-2025", "adbe-2024", "orcl-2024", "wmt-2025"):
        parent = (
            "period-policy-v1"
            if key in {"msft-2025", "amzn-2025"}
            else "offline"
            if key == "adbe-2024"
            else "r11-admission-v1"
        )
        folder = EVIDENCE / parent / key
        inputs_raw = (folder / "inputs.json").read_bytes()
        inputs = DiligenceInputs.model_validate_json(inputs_raw)
        periods = sorted(
            (p for p in inputs.target.snapshot.analysis.periods if str(p.kind) == "point_in_time"),
            key=lambda p: p.end,
        )
        for period in periods:
            selected = {}
            for metric in ("goodwill", "total_equity"):
                matching = [
                    f
                    for f in inputs.target.snapshot.facts
                    if f.period == period and f.metric_code == metric
                ]
                if len(matching) != 1:
                    raise ValueError("商誉/权益缺失或歧义，不推定缺失为零")
                selected[metric] = matching[0]
            if selected["goodwill"].value < 0 or selected["total_equity"].value <= 0:
                raise ValueError("本批仅包含商誉非负、权益为正的既有比例案例")
            if any(
                (f.unit, f.scale, f.currency, str(f.scope))
                != ("million", 1000000, "USD", "consolidated")
                for f in selected.values()
            ):
                raise ValueError("本批金额统一为合并口径百万美元")
            case_id = f"dev:{key}:R09:point_in_time:{period.end}"
            candidate = candidates[case_id]
            with localcontext(decimal_context(inputs.policy.equations.decimal)):
                ratio = selected["goodwill"].value / selected["total_equity"].value
                percent = f"{ratio * 100:.2f}"
            cases.append(
                {
                    "display_id": f"H{len(cases) + 1}",
                    "case_id": case_id,
                    "source_id": key,
                    "source_url": candidate["source_url"],
                    "source_sha256": candidate["source_sha256"],
                    "candidate_sha256": canonical_args_sha256(candidate),
                    "period": candidate["period"],
                    "input_sha256": inputs.sha256,
                    "input_file_sha256": sha(inputs_raw),
                    "facts": {r: f.model_dump(mode="json") for r, f in selected.items()},
                    "goodwill_to_equity": str(ratio),
                    "display_percent": percent,
                    "threshold": None,
                    "source_consistency_review": None,
                    "notice_judgment": None,
                    "reviewed_label": None,
                    "is_gold": False,
                }
            )
    if len(cases) != 10:
        raise ValueError("本批应为五份已消费原件中的十个既有案例")
    write_new(BASE / "cases.json", json_bytes(cases))
    lines = [
        "# 新增批次 H：商誉相对净资产的比例",
        "",
        "本批来自五份已消费原年报的十个既有 R09 案例，尚未独立复核。",
        "R09 关注商誉相对净资产（本批使用合并权益总额）是否偏高、是否值得单独提醒。",
        "比例本身不证明已发生减值；需要结合原年报附注判断提醒价值，未预填正负标签或统一阈值。",
        "",
        "金额为百万美元、同一时点的合并口径。比例 = 商誉 ÷ 权益总额。",
        "超过 100% 表示商誉账面金额大于该时点权益总额，不表示算式错误。",
        "",
        "| 编号 | 公司/日期 | 商誉 | 权益总额 | 商誉/权益 |",
        "|---|---|---:|---:|---:|",
    ]
    for case in cases:
        facts = case["facts"]
        lines.append(
            f"| {case['display_id']} | {case['source_id']} / {case['period']['end']}"
            f" | {facts['goodwill']['value']} | {facts['total_equity']['value']}"
            f" | {case['display_percent']}% |"
        )
    lines += ["", "## 原文及回复方法", ""]
    for key in dict.fromkeys(c["source_id"] for c in cases):
        case = next(c for c in cases if c["source_id"] == key)
        lines.append(f"- [{key} 原年报]({case['source_url']})：合并资产负债表及商誉附注。")
    lines += [
        "",
        "原始字符、源格定位、事实身份及精确比例见 [cases.json](cases.json)。",
        "ADBE/ORCL/WMT 在本批仅作独立规则标注来源，不代表已获业务同业准入。"
        "AAPL 无已准入商誉事实，没有补零或加入本批。",
        "请按编号回复两项：①原文金额、日期及口径是否一致；"
        "②这个商誉相对净资产的比例是否“值得提醒 / 无需提醒 / 证据不足”。",
        "可以分批判断；原文一致不自动表示值得提醒，不强求所有行相同结论。",
        "未能独立判断的行保留待核实；本批不会直接批准任何业务阈值、付费调用或上线。",
        "",
    ]
    write_new(BASE / "README.md", "\n".join(lines).encode())
    result = {
        "candidate_cases": len(cases),
        "source_documents": 5,
        "independently_reviewed_cases": 0,
        "model_send_attempts": 0,
        "calibrated_thresholds": 0,
        "files": {name: sha((BASE / name).read_bytes()) for name in ("cases.json", "README.md")},
    }
    write_new(BASE / "manifest.json", json_bytes(result))
    return {k: v for k, v in result.items() if k != "files"}


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=AssertionError("商誉复核准备禁止 TCP")):
        result = build()
    sys.stdout.write(json.dumps(result) + "\n")
