"""从冻结候选生成六项资产负债表独立复核材料，保留未复核状态。"""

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

from scripts.p5_development_data import json_bytes, write_new

from app.diligence.contracts import SnapshotFact

BASE = Path(__file__).parent
PACKET = BASE.parents[1]
ROLES = ("total_assets", "total_liabilities", "total_equity")


def build():
    manifest = json.loads((PACKET / "manifest.json").read_bytes())
    original = (PACKET / "candidates.jsonl").read_bytes()
    if hashlib.sha256(original).hexdigest() != manifest["files"]["candidates.jsonl"]:
        raise ValueError("原冻结候选变化")
    cases = []
    for line in original.splitlines():
        candidate = json.loads(line)
        if candidate["rule_code"] != "R01" or candidate["proposed_triggered"] is not False:
            continue
        facts = {}
        for role in ROLES:
            matches = [
                f
                for f in candidate["facts"]
                if f["metric_code"] == role and f["period"] == candidate["period"]
            ]
            if len(matches) != 1:
                raise ValueError("同期间独立组成项缺失或歧义")
            facts[role] = SnapshotFact.model_validate(matches[0])
        if len({(f.entity_id, f.scope, f.currency, f.unit, f.scale) for f in facts.values()}) != 1:
            raise ValueError("主体、口径或单位不一致")
        if any(
            (f.scope.value, f.currency, f.unit, f.scale)
            != ("consolidated", "USD", "million", 1000000)
            for f in facts.values()
        ):
            raise ValueError("本批展示只支持合并口径的百万美元，不能误标单位")
        if any(f.source.file_sha256 != candidate["source_sha256"] for f in facts.values()):
            raise ValueError("事实来源与候选不一致")
        assets, liabilities, equity = (facts[k].value for k in ROLES)
        cases.append(
            {
                "case_id": candidate["case_id"],
                "source_id": candidate["source_id"],
                "source_sha256": candidate["source_sha256"],
                "source_url": candidate["source_url"],
                "period": candidate["period"],
                "facts": {k: f.model_dump(mode="json") for k, f in facts.items()},
                "liabilities_plus_equity": str(liabilities + equity),
                "assets_minus_liabilities_and_equity": str(assets - liabilities - equity),
                "arithmetic_balances": assets == liabilities + equity,
                "source_consistency_review": None,
                "reviewed_label": None,
                "is_gold": False,
            }
        )
    if len(cases) != 6 or not all(c["arithmetic_balances"] for c in cases):
        raise ValueError("本批实际结果与六个平衡案例不符")
    write_new(BASE / "cases.json", json_bytes(cases))
    rows = [
        "| 编号 | 公司/日期 | 资产 | 负债 | 权益 | 负债 + 权益 |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for index, case in enumerate(cases, 1):
        assets, liabilities, equity = (Decimal(case["facts"][k]["value"]) for k in ROLES)
        rows.append(
            f"| C{index} | {case['source_id']} / {case['period']['end']} "
            f"| {assets:,} | {liabilities:,} | {equity:,} | {liabilities + equity:,} |"
        )
    details_link = "[cases.json](cases.json)"
    text = "\n".join(
        [
            "# 资产负债表复核批次 C",
            "",
            "本批六个案例来自三份公开年报，均为已消费开发材料；当前全部尚未独立复核。",
            "",
            "R01 检查“资产是否等于负债加权益”。这里的负例表示未发现该等式不平衡。",
            "计算相等只说明这项检查未发现不平衡，不代表公司整体没有风险。",
            "",
            "下表单位全部为百万美元、合并口径；每一行必须核对对应日期，不能跨年度拼数。",
            "",
            *rows,
            "",
            "## 核对方法",
            "",
            "先在下面原年报中查找合并资产负债表，确认每行三个总额、日期和单位一致，再检查相加结果。",
            f"详细原始字符、事实 ID、源格行列、表序号及哈希见 {details_link}。坐标为零起始。",
            "",
        ]
    )
    for key in dict.fromkeys(c["source_id"] for c in cases):
        case = next(c for c in cases if c["source_id"] == key)
        text += f"- [{key} 原年报]({case['source_url']})：查找 Consolidated Balance Sheets。\n"
    text += (
        "\n核对后可按行回复，例如“C1：原文一致；未发现不平衡”。"
        "只有确实核对全部六行时，才回复“C1～C6：原文均一致；均未发现不平衡”。\n"
        "未看过的行可以留空或写“未核对”，数值/口径不一致时请写对应编号；不会自动当负例。\n"
        "\n本批只是原有六个案例的复核展示，没有新增案例或批准标签。\n"
    )
    write_new(BASE / "README.md", text.encode())
    result = {
        "candidate_cases": len(cases),
        "source_documents": len({c["source_id"] for c in cases}),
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
