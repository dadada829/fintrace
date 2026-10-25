"""从固定真实候选生成中立复核卡，不预填提醒判断或复核者资格。"""

from __future__ import annotations

import json
import sys
from decimal import Decimal, localcontext
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture import BASE, PRIOR, ROOT, encoded, sha, write_new


def main():
    cases = json.loads((BASE / "candidates.json").read_bytes())
    reviewed = json.loads(
        (
            ROOT / "docs/evaluation/p5/development-expansion-v3/reviews/round-007/review.json"
        ).read_bytes()
    )
    gold = json.loads((PRIOR / "combined-development-gold.json").read_bytes())
    known = {(c["rule_code"], c["source_sha256"], c.get("period", {}).get("end")) for c in reviewed}
    known.update((c["rule_code"], c["source_sha256"], c["case_id"].split(":")[-1]) for c in gold)
    lines = [
        "# R06／R12 追加复核卡",
        "",
        "本批只准备新的复核机会，判断均留空。金额原值均为百万 USD；"
        "增速／增速差显示六位小数，计算保留精确 Fraction。没有预设负例或业务阈值。",
        "",
        "历史 G1～G6 的实际提醒意见全部保留，不重复提问、不将未投射的意见改成负例。",
        "",
    ]
    for case in cases:
        end = case.get("period", case.get("periods", [{}])[-1]).get("end")
        if (case["rule_code"], case["source"]["sha256"], end) in known:
            raise ValueError("该源年度规则已有意见，不应重复提问")
        source = case["source"]
        lines.extend(
            [
                f"## {case['display_id']}：{source['issuer']}，{case['rule_code']}",
                "",
                f"[发行人原件]({source['url']})；SHA-256：`{source['sha256']}`。",
                "",
            ]
        )
        if case["rule_code"] == "R06":
            periods = case["periods"]
            lines.extend(
                [
                    f"前期 {periods[0]['start']}～{periods[0]['end']}（{periods[0]['days']} 天），"
                    f"本期 {periods[1]['start']}～{periods[1]['end']}（{periods[1]['days']} 天）；"
                    "连续完整年度，天数差不超过已采纳的一天容差。",
                    "",
                    "| 项目 | 前期 | 本期 |",
                    "| --- | ---: | ---: |",
                ]
            )
            cells = case["cells"]
            for name, i in (("营收", 0), ("经营现金流", 1)):
                lines.append(
                    f"| {name} | {cells[i]['measurement']['value']} | "
                    f"{cells[i + 2]['measurement']['value']} |"
                )
            with localcontext() as context:
                context.prec = 28
                values = [
                    format(Decimal(case["calculation"][key]["decimal28"]) * 100, ".6f")
                    for key in ("revenue_growth", "cfo_growth", "growth_difference")
                ]
            lines.extend(
                [
                    "",
                    f"营收增速 **{values[0]}%**；经营现金流增速 **{values[1]}%**；"
                    f"营收减现金流增速差 **{values[2]} 个百分点**。",
                    "",
                    "R06 现行公式使用“营收增速减经营现金流增速”，"
                    "方向和阈值的业务决定不能由该展示表替代。",
                ]
            )
            if case["display_id"] == "C3":
                lines.extend(
                    [
                        "",
                        "Meta 的两项收入使用原表 26 的 Revenue 行及明确 iXBRL 期间／币种核对，"
                        "属于来源级证据。原生 P2 尚未产收入候选；两条经营现金流候选来自原生抽取。"
                        "这一缺口与本人提醒判断分开记录，未人工构造 FactCandidate。",
                    ]
                )
        else:
            lines.extend(
                [
                    "FY2025 已采用 ASU 2023-09，新增税率调节及主要司法管辖区已缴所得税披露。"
                    "发行人明确声明，采用对合并财务状况和经营结果无影响。",
                    "",
                    "> " + case["source_block"]["text"],
                    "",
                    "该声明不等于没有披露变化，也不将未覆盖的影响范围补为零。"
                    "相邻 ASU 2024-03 属未来准则及预计影响，未混作本期已采用。"
                    "精确首次披露日期、分类及重大性尚待资格核验；"
                    "当前不生成运行 Disclosure 或 ReviewReceipt。",
                ]
            )
        lines.extend(
            [
                "",
                case["question"],
                "",
                "**实际判断：未填写。** 可答“值得提醒／不值得提醒／暂无法判断”。"
                "请另说明是否核对了原文；未说明的核对范围不会记为本人已核。",
                "",
            ]
        )
    lines.extend(
        [
            "## 本批边界",
            "",
            "4 个新复核候选、4 个既有来源家族；Gold 新增 0，模型发送 0，数据库写入 0，阈值未选。"
            "完整源格／原文、准确期间及独立算式见 candidates.json。"
            "Meta 的原生输入缺口、Chevron 的 R12 时点资格单列，不能由提醒意见自动关闭。",
            "",
        ]
    )
    write_new(BASE / "review.md", ("\n".join(lines)).encode())
    write_new(
        BASE / "review-template.json",
        encoded(
            [
                {
                    "display_id": c["display_id"],
                    "case_id": c["case_id"],
                    "source_sha256": c["source"]["sha256"],
                    "candidate_sha256": sha(encoded(c)),
                    "notice_judgment": None,
                    "user_source_checked": None,
                    "user_reason_verbatim": None,
                    "review_actor": None,
                }
                for c in cases
            ]
        ),
    )
    sys.stdout.write("四项中立复核卡已生成；无预填判断。\n")


if __name__ == "__main__":
    main()
