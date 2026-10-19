"""为九个既有 R05 案例生成源格复核材料，不签署标签或现金完整性。"""

# ruff: noqa: E402

import hashlib
import json
import socket
import sys
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p5_development_data import json_bytes, write_new

from app.ingest.normalize import parse_number

BASE = Path(__file__).parent
PACKET = BASE.parents[1]
SUPPLEMENT = ROOT / "docs/review/2026-10-18-p5-development-expansion/followup-v1"
SCOPES = {
    "aapl-2025": "现金、现金等价物及受限现金/现金等价物",
    "msft-2025": "现金及现金等价物",
    "amzn-2025": "现金、现金等价物及受限现金",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    source_file = SUPPLEMENT / "cash-reconciliations.json"
    raw = source_file.read_bytes()
    proof = json.loads((SUPPLEMENT / "readback-verification.json").read_bytes())
    if sha(raw) != proof["cash_reconciliations_sha256"]:
        raise ValueError("已核验现金材料摘要变化")
    candidates = {
        c["case_id"]: c
        for line in (PACKET / "candidates.jsonl").read_bytes().splitlines()
        if (c := json.loads(line))["rule_code"] == "R05"
    }
    sources, _ = inventory()  # 在读取正文前排除保护留出来源。
    public = {s.document.source_sha256: s for s in sources}
    verified = set()
    cases = []
    for index, case in enumerate(json.loads(raw), 1):
        candidate = candidates[case["case_id"]]
        if (
            candidate["source_sha256"] != case["source_sha256"]
            or candidate["period"] != case["period"]
            or candidate["source_url"] != case["source_url"]
            or case["is_gold"]
            or case["cash_scope_and_completeness_review"] is not None
        ):
            raise ValueError("原候选身份或未复核状态不符")
        digest = case["source_sha256"]
        if digest not in verified:
            verified_bytes(public[digest])
            verified.add(digest)
        values = case["values"]
        expected_roles = {"opening", "cfo", "cfi", "cff", "closing"}
        if case["source_id"] != "aapl-2025":
            expected_roles.add("fx")
        if set(values) != expected_roles:
            raise ValueError("现金组成项变化；禁止推定缺失项为零")
        for value in values.values():
            cell = value["cell"]
            if (
                sha(cell["raw_text"].encode()) != cell["raw_sha256"]
                or parse_number(cell["raw_text"]) != Decimal(value["value"])
                or cell["value_num"] != value["value"]
                or (cell["scale"], cell["currency"]) != (1000000, "USD")
                or not any(case["period"]["end"][:4] in h for h in cell["header_path"])
            ):
                raise ValueError("现金源格原文、数值、年度或单位不符")
        total = sum(
            (Decimal(v["value"]) for role, v in values.items() if role != "closing"),
            Decimal(0),
        )
        if (
            total != Decimal(values["closing"]["value"])
            or str(total) != case["sum_of_opening_and_changes"]
            or Decimal(case["closing_minus_sum"]) != 0
            or not case["arithmetic_balances"]
        ):
            raise ValueError("实际算式不平衡或补充材料与复算不符")
        cases.append(
            {
                **case,
                "display_id": f"F{index}",
                "candidate_sha256": sha(json_bytes(candidate)),
                "cash_scope_proposal": SCOPES[case["source_id"]],
                "fx_presentation": "not_separately_presented" if "fx" not in values else "explicit",
                "reviewed_label": None,
            }
        )
    if len(cases) != 9 or len({c["case_id"] for c in cases}) != 9 or len(verified) != 3:
        raise ValueError("必须为三份开发原件、九个既有案例")
    write_new(BASE / "cases.json", json_bytes(cases))
    lines = [
        "# 新增批次 F：现金流勾稽核对",
        "",
        "A～E 已完成复核；本批是尚未复核的九个原有 R05 案例，不重复增加候选总数。",
        "R05 核对期初现金加上全年各类现金变动，是否等于期末现金。",
        "下面九行均已通过数学检查，仍需你独立核对原文、现金范围及组成项是否完整。",
        "",
        "## 数值与期间",
        "",
        "单位均为百万美元、合并口径。负数表示现金减少。",
        "期初 + 经营 + 投资 + 筹资 + 原文单列的汇率/其他调整 = 期末。",
        "AAPL 汇率项未单列，表中保留“未单列”，没有补一个零。",
        "",
        "| 编号 | 公司/完整期间 | 期初 | 经营 | 投资 | 筹资 | 汇率影响 | 左侧合计 | 期末 | 差额 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for case in cases:
        vals = case["values"]
        p = case["period"]
        numbers = [vals[r]["value"] for r in ("opening", "cfo", "cfi", "cff")]
        fx = vals["fx"]["value"] if "fx" in vals else "未单列"
        lines.append(
            f"| {case['display_id']} | {case['source_id']} / {p['start']} ～ {p['end']} | "
            + " | ".join(numbers)
            + f" | {fx} | {case['sum_of_opening_and_changes']}"
            + f" | {vals['closing']['value']} | {case['closing_minus_sum']} |"
        )
    lines += ["", "## 原年报与现金范围", ""]
    for source, scope in SCOPES.items():
        case = next(c for c in cases if c["source_id"] == source)
        lines.append(
            f"- [{source} 原年报]({case['source_url']})："
            "查看 CONSOLIDATED STATEMENTS OF CASH FLOWS，"
            f"候选现金范围为“{scope}”。"
        )
    lines += [
        "",
        "AAPL 包含受限现金；MSFT 不按受限现金口径扩张；AMZN 包含受限现金。",
        "AMZN FY2025 期末为 90,106，不能用资产负债表中较窄范围的 86,810 替代。",
        "逐格英文标签、原始字符、表格/行/列、年度表头及原件摘要见 [cases.json](cases.json)。",
        "",
        "## 复核内容与回复方法",
        "",
        "请在原年报的完整现金流量表中核对，而不只看本页算式：",
        "",
        "1. 日期、单位、符号及各项金额与原文一致。",
        "2. 期初和期末使用相同现金范围，受限现金处理与原文一致。",
        "3. 经营、投资、筹资以及原文列示的汇率/其他调整完整；没有遗漏调节项或重复相加。",
        "4. 据完整原文判断是否存在不平衡。",
        "",
        "可以分批按编号反馈；有疑问请指出编号，未核对的行继续保留待复核。",
        "仅在全部九行均已核对时，才整体回复“F1～F9：原文与现金范围一致，组成项完整，均未发现不平衡”。",
        "这只确认本批开发标签，不批准付费调用、上线或最终未见集验收。",
        "现金源格尚未转为合格运行事实及完整性回执，本批准备不改变 R05 的未评估状态。",
        "",
    ]
    write_new(BASE / "README.md", "\n".join(lines).encode())
    result = {
        "schema_version": "p5-r05-cash-review-preparation-v1",
        "candidate_cases": len(cases),
        "source_documents": len(verified),
        "arithmetically_balanced_cases": len(cases),
        "independently_reviewed_cases": 0,
        "admitted_runtime_cash_compositions": 0,
        "model_send_attempts": 0,
        "source_cash_reconciliations_sha256": sha(raw),
        "files": {name: sha((BASE / name).read_bytes()) for name in ("cases.json", "README.md")},
    }
    write_new(BASE / "manifest.json", json_bytes(result))
    return {k: v for k, v in result.items() if k != "files"}


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线准备禁止 TCP")):
        result = build()
    sys.stdout.write(json.dumps(result) + "\n")
