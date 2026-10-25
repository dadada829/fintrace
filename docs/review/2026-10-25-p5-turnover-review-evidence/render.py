"""输出五项中立复核卡及完整年度披露上下文，不填写提醒标签。"""

# ruff: noqa: E501 -- 冻结审阅卡的完整中文句子和表格行，格式化不改变展示字节。

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare import BASE, encoded, freeze, load_raw, sha, write_new

from app.ingest.layout import html_blocks

CONTEXTS = {
    "T1": ("msft-2023", [951, 955, 956]),
    "T2": ("msft-2024", [932, 936, 937]),
    "T3": ("wmt-2023", [376, 377, 378, 430]),
    "T4": ("wmt-2024", [424, 445, 493]),
    "T5": ("orcl-2024", [1074, 1096, 1121]),
}
NOTES = {
    "T1": "开票与收入确认时点可不同；该余额为流动应收，不包含另列的长期应收和融资应收。坏账估计方法本身不足以说明本期收款恶化。",
    "T2": "沿用流动应收口径。天数下降不自动决定是否存在其他值得提醒的事项；本题仅判断该 R07 比较。",
    "T3": "发行人披露较高库存及本年降价清货、商品组合等对毛利的影响；下面保留跨页相邻块，不将所有毛利变化归因为积压。",
    "T4": "发行人说明本年对比上年的较高降价幅度、库存管理和现金流变化；本题聚焦本年 R08，不把前年的不利情况算成本年新事件。",
    "T5": "净贸易应收包含未开票收入，发行人称所列各年应收减值不重大；总收入含不同业务和付款节奏，不能仅凭天数增加认定回款恶化。",
}


def main():
    manifest = freeze()
    raws = load_raw(manifest)
    sources = {s["source_id"]: s for s in manifest["sources"]}
    by_hash = {s["source_sha256"]: s for s in manifest["sources"]}
    cases = json.loads((BASE / "candidates.json").read_bytes())
    lines = [
        "# R07／R08 五项独立复核卡",
        "",
        "判断均留空。请逐项给出“值得提醒／不值得提醒／暂无法判断”，并注明“已核对原文／只根据摘要”；如愿意可附一句理由。",
        "",
        "这是按 2026-10-25 可得原件回顾的开发复核，不是当期回测或未见测试。金额均为百万美元；周转使用平均期初期末余额、总收入或营业成本和实际年度天数。R07 未采用赊销收入，只是估算。",
        "",
        "T1/T2、T3/T4 分别同发行人、相邻年度并共享输入，不能当成五个相互独立的事件。来源级提醒判断、事实准入、单侧规则标签及阈值分别处理；既有助手判断不作为本人标签。",
        "",
    ]
    contexts, template = [], []
    for case in cases:
        display = case["display_id"]
        source_id, ordinals = CONTEXTS[display]
        source = sources[source_id]
        blocks = html_blocks(raws[source["source_sha256"]].decode("utf-8"))
        selected = [
            {
                "ordinal": i,
                "source_anchor": blocks[i].source_anchor,
                "text": blocks[i].text,
                "sha256": sha(blocks[i].text.encode()),
            }
            for i in ordinals
        ]
        contexts.append(
            {
                "display_id": display,
                "source": source,
                "blocks": selected,
                "assistant_note": NOTES[display],
                "scope": "所列完整块，非全报不存在其他事项的证明",
            }
        )
        calc = case["calculation"]
        rule = "应收周转" if case["rule_code"] == "R07" else "库存周转"
        lines.extend(
            [
                f"## {display}：{case['issuer']} FY{case['period']['end'][:4]}，{case['rule_code']}",
                "",
                f"{rule}：{Decimal(calc['prior_days']):.4f} → {Decimal(calc['current_days']):.4f} 天，变化 **{Decimal(calc['delta_days']):+.4f} 天**。",
                "",
                f"前期 {case['prior_period']['start']}～{case['prior_period']['end']}（{calc['actual_days'][0]} 天）；本期 {case['period']['start']}～{case['period']['end']}（{calc['actual_days'][1]} 天）。",
                "",
                "| 角色 | 原值 | 期间 | 原件／表格源格（零起算） |",
                "| --- | ---: | --- | --- |",
            ]
        )
        for role in (
            "prior_opening",
            "shared_balance",
            "current_closing",
            "prior_amount",
            "current_amount",
        ):
            cell = case["source_cells"][role]
            src = by_hash[cell["source_sha256"]]
            name = {
                "prior_opening": "前期期初余额",
                "shared_balance": "共享年末余额",
                "current_closing": "本期期末余额",
                "prior_amount": "前期分母",
                "current_amount": "本期分母",
            }[role]
            period = cell["period"]
            desc = f"{period['start']}～{period['end']}" if period["start"] else period["end"]
            lines.append(
                f"| {name} | {cell['value']} | {desc} | [{src['source_id']}]({src['source_url']})，表 {cell['table_ordinal']}／行 {cell['row']}／列 {cell['col']} |"
            )
        lines.extend(
            [
                "",
                f"分母指标：`{case['denominator_metric']}`。精确天数差：`{calc['exact_delta_fraction']}`。",
                "",
                f"助手范围说明：{NOTES[display]}",
                "",
                f"[本期语境原件]({source['source_url']})；SHA-256 `{source['source_sha256']}`。以下按原块完整保存：",
                "",
            ]
        )
        for block in selected:
            lines.extend(
                [
                    f"原块 {block['ordinal']}，锚点 `{block['source_anchor']}`：",
                    "",
                    block["text"],
                    "",
                ]
            )
        lines.extend(["复核意见：________；核对方式：________；理由（可选）：________。", ""])
        template.append(
            {
                "display_id": display,
                "case_id": case["case_id"],
                "candidate_sha256": sha(encoded(case)),
                "verdict": None,
                "source_check": None,
                "reason": None,
                "review_actor": None,
            }
        )
    write_new(BASE / "contexts.json", encoded(contexts))
    write_new(BASE / "review-template.json", encoded(template))
    write_new(BASE / "review.md", ("\n".join(lines) + "\n").encode())
    sys.stdout.write(
        encoded(
            {"review_cases": len(cases), "context_blocks": sum(len(c["blocks"]) for c in contexts)}
        ).decode()
    )


if __name__ == "__main__":
    main()
