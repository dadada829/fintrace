"""从真实汇总生成本轮记录，并同步既有方案入口。"""

import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]


def main():
    result = json.loads((BASE / "summary.json").read_bytes())
    tests = result["non_integration"]
    cold = result["cold_counts"]
    dev, independent = result["development"], result["independent"]
    report = ROOT / "docs/implementation/2026-10-31-other-table-b1-structural.md"
    if report.exists():
        raise ValueError("禁止覆盖阶段记录")
    report.write_text(
        f"""# ADR-0069 B1：无标签净额结构证明

原 9 格及随后暴露的 6 格缺失均已恢复。本轮百度/网易开发正例 {dev['correct_positive']}/{dev['positives']}、反例 {dev['correct_rejections']}/{dev['negatives']}；新独立集正例 {independent['correct_positive']}/{independent['positives']}、反例 {independent['correct_rejections']}/{independent['negatives']}。仍缺 9 格，B1 未关闭、B2/C 未启动。

最终应用摘要 `{result['app_sha256']}`；所有下列最终成绩对应此候选。前轮 `7ae6049` 的 10 份真库、1185 项有效测试保留在[前轮记录](2026-10-31-other-table-b1-followup.md)，不移作本候选成绩。

| 修复 | 泛化规则与证据边界 | 本轮验证 |
| --- | --- | --- |
| 无标签应收净额 | 可见应收总额与坏账准备来自同原件、同 context/unit/scale，标准概念、唯一可见绑定、允许格式和行名成立；原格 Decimal 勾稽为净额。分格右括号只拼直接相邻闭括号 | 原失败正例恢复；金额、标签、缺闭括号、额外未绑定金额及原始绑定变异均拒收 |
| 无标签无形资产净额 | 原净额列、同一合计行的标准原值/累计摊销证明结构；随后仍须原主表无形资产总额边界，不将有限寿命净额直接视为全部无形资产 | 原失败正例恢复；撤去主表证明、任一必要绑定或资源一致性后拒收 |
| 商誉期末余额 | Ending/Closing balance 结合原章节主题、原表头日期、已验证集团范围与原 context；Beginning/Opening 仍拒绝 | 原失败正例恢复；改为期初余额即拒收 |
| 持久复查 | 结构判断使用冻结原始绑定，不依赖解析器的 cell_concepts 缓存；不变更快照字段或权威 | 真实适配回归及真库复查通过 |

不包含公司、文件名、表序号白名单；不接受公司扩展概念冒充标准目标概念。辅助结构不产生组成事实，也不升级 note 权威。早期 `93a91b5` 的纯原件测量保留；持久适配检查发现缓存依赖后，在入库前改为原始绑定，最终独立重放结果一致。该修改来自通用持久契约检查，未根据搜狐/微博的失败调整规则。

百度/网易在本轮改规则前已转开发，前轮 5/11 失败原样保留，当前 11/11 不计独立泛化。搜狐、微博在阅表及测量前预登记并冻结原件摘要；使用完整原生申报档案，官方 SEC 索引长度相符，未取得官方 SHA，不宣称官方字节摘要比对。SunPower 沿用未参与调参的独立应收原件。均不是正式未见评测集，正式留出集未使用。

当前独立分项：应收净额 8/10（搜狐 6/6、SunPower 2/2、微博 0/2），商誉 4/9（微博 4/4、搜狐 0/5），无形资产 2/4（微博 2/2、搜狐 0/2）。241 个新反例及 SunPower 的 21 个反例全部拒绝。完整冻结分母保留，未把失败合计改成反例或抽走。

剩余 9 格：搜狐商誉 5 格、无形资产 2 格涉及同表多段日期与无标签余额；微博应收 2 格位于混合附注，含更细的应收组成和准备变动。下一轮需要通用的表内局部区域/日期证明；用于修复前须把相应发行人转开发并登记新的独立公司，不能反复用同一批公司宣布泛化通过。

本次非集成 {tests['tests']}/{tests['tests']} 通过，失败 {tests['failure']}、错误 {tests['error']}、跳过 {tests['skipped']}；Ruff、格式及 2 个产品模块 mypy 通过。既有 FastAPI/httpx 弃用警告仍在。没有重跑全部并发/故障专项，不借用旧候选的集成成绩。

独立空库 `{result['database']}`：{cold['documents']} 份完整原件真实 HTTP 摄取与事实作业成功，{cold['tables']} 表、{cold['table_cells']} 格、{cold['facts']} 条事实记录（其中 {result['fact_counts']['active_facts']} 条活跃）。持久正例 {result['persisted_qualified']}/{result['persisted_qualified']}、反例 {result['persisted_rejected']}/{result['persisted_rejected']} 符合预期；第二次受限只读复查一致，重复上传未改变业务数据。原主表事实保留；这些格数不等于新增事实数，也不证明自然补缺的业务价值。模型调用与向量均为 0。搜狐/微博属于离线独立检查，未并入这 12 份工程真库分母。

证据：[汇总](2026-10-31-other-b1-structural-evidence/summary.json)、[未通过原格](2026-10-31-other-b1-structural-evidence/remaining-gaps.json)、[角色转换](2026-10-31-other-b1-structural-evidence/role-transition.json)、[真实持久格](2026-10-31-other-b1-structural-evidence/database/reference-cells.json)、[定向测试](2026-10-31-other-b1-structural-evidence/tests.xml)。复跑入口：`scripts/other_table_registered_probe.py`、`scripts/other_table_generalization_database.py` 和本目录 `summarize.py`；复跑使用新输出名/新空库，禁止覆盖历史。

总体方案继续使用 ADR-0069 的 A → B → C 路线；本轮仅推进 B1。C5 真实报告/浏览器、WR/F-03、自然补缺价值及生产启用仍开放；未 commit 或 push。
""",
        encoding="utf8",
    )
    paths = [
        "TODO.md",
        "docs/adr/README.md",
        "docs/adr/0069-first-batch-note-evidence-contract.md",
        "docs/implementation/README.md",
        "docs/plans/2026-10-30-project-integrated-implementation-plan.md",
        "docs/plans/2026-10-28-other-table-facts-repair-proposal.md",
    ]
    for name in paths:
        path = ROOT / name
        text = path.read_text(encoding="utf8")
        old = next(p for p in text.split("\n\n") if p.startswith("B1 实施接续"))
        link = (
            "docs/implementation/"
            if name == "TODO.md"
            else ""
            if name == "docs/implementation/README.md"
            else "../implementation/"
        )
        status = (
            f"B1 实施接续（2026-10-31，当前）：原 9 格及下一轮 6 格均已恢复；本候选 "
            f"{tests['tests']} 项定向测试通过，新库 {cold['documents']} 份上传、持久正例 "
            f"{result['persisted_qualified']}/{result['persisted_qualified']}、反例 "
            f"{result['persisted_rejected']}/{result['persisted_rejected']}，重复上传及只读复查一致。"
            "当前独立正例 14/23、反例 262/262；仍缺搜狐/微博 9 格，B1 未关闭、B2/C 未启动。"
            f"后续补表内局部区域/日期证明和新的独立公司。见 [B1 结构修复结果]({link}"
            "2026-10-31-other-table-b1-structural.md)。各历史成绩保留原候选范围。"
        )
        text = text.replace(old, status, 1)
        text = text.replace(
            "原 9 格已恢复；继续处理新独立集的 6 格缺失并补齐逐指标独立公司，保留失败及样本转用记录",
            "原 9 格及随后 6 格已恢复；继续处理搜狐/微博的 9 格复合布局缺失并补齐逐指标独立公司，保留失败及样本转用记录",
        )
        if name.endswith("0069-first-batch-note-evidence-contract.md"):
            old = next(p for p in text.split("\n\n") if p.startswith("B1 当前接续："))
            text = text.replace(
                old,
                "B1 当前接续：原 9 格及随后 6 格缺失已恢复；本候选 1379 项定向测试、12 份真库及持久 61/61 正例、857/857 反例通过。当前独立正例 14/23、反例 262/262；搜狐/微博仍缺 9 格，B1 未关闭、B2 不启动。见 [结构修复与边界](../implementation/2026-10-31-other-table-b1-structural.md)。百度/网易已转开发，11/11 不计独立泛化。",
            )
            marker = "复用 A 的证据与唯一写入器"
            pos = text.index(marker)
            text = text[:pos] + (
                "无标签结构已实现：应收净额须由同 context/unit/scale 的原应收总额与坏账准备可见格勾稽，缺绑定、格式、闭括号或一致性即拒收；不从标签后缀映射公司扩展概念。无形资产净额须有净额列和同一合计行原值/累计摊销的标准原始绑定，仍须主表总额边界；持久复查不依赖 cell_concepts 缓存。Ending/Closing balance 可证明期末商誉，Beginning/Opening 仍拒收。同表多日期分区和混合附注的局部区域证明尚待下一轮，不能为通过而缩小冻结正例分母。\n\n"
            ) + text[pos:]
        if name == "docs/implementation/README.md":
            marker = "| 文档 | 阶段（记录时） | 内容 |\n|---|---|---|"
            text = text.replace(
                marker,
                marker
                + "\n| [other B1 无标签结构证明](2026-10-31-other-table-b1-structural.md) | 结构开发与真库通过；独立泛化仍开放 | 1379 定向、12 份真库、61 正例与 857 反例；独立 14/23、262/262，保留新 9 格缺失 |"
                + "\n| [other B1 第一轮缺失恢复](2026-10-31-other-table-b1-followup.md) | 历史候选 7ae6049 | 原 9 格恢复；1185 有效定向、10 份真库；独立 7/13、177/177，后续以新候选为准 |",
                1,
            )
        path.write_text(text, encoding="utf8")
    print("本轮结果与 6 个既有方案入口已同步")


if __name__ == "__main__":
    main()
