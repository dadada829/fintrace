"""Synchronize current indexes/status; historical records and snapshots remain unchanged."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def edit(name, transform):
    path = ROOT / name
    original = path.read_text(encoding="utf-8")
    revised = transform(original)
    path.write_bytes(revised.encode("utf-8"))


def replace(body, old, new):
    if old not in body:
        raise ValueError(f"Expected status fragment absent: {old[:60]}")
    return body.replace(old, new, 1)


def draft(body):
    body = replace(body, "v0.2-draft", "v0.3-draft")
    start = body.index("- **状态**：")
    end = body.index("- **已采纳上游**：")
    body = body[:start] + """- **状态**：**v0.3 草案（策略提议已补齐，待采纳）**。本轮已材料化
  [protocol v2](../evaluation/p3/lexical-ab-protocol-v2.md)、
  [gates v1](../evaluation/p3/lexical-ab-gates-v1.json) 和 schema，补齐原 19 个关键策略缺项，
  含真实公开 Train 试测产生的预算建议。新增实验门仍为 pending，正式入口拒绝草案。
  实例角色/工具准备已推进，但正式题集、roster、live binding、候选输入与私有隔离未齐，
  **Task 0 未闭合，P3 未验收**。
""" + body[end:]
    body = replace(body, "- **本轮修订**：", "- **v0.3 实施**：[Task 0/1 交付](./2026-10-06-p3-task01-bootstrap.md)、[ADR-0032 提议](../adr/0032-p3-eval-policy-proposal.md)；原稿逐字封存于本轮证据目录。\n- **v0.2 审查**：")
    body = replace(body, "拍板后 protocol=", "已材料化草案，采纳后冻结 protocol=")
    body = replace(body, "分数型 paired bootstrap/permutation", "分数型 paired cluster percentile bootstrap 10000 次、seed=20261006、95% CI")
    body = replace(body, "方法/seed/次数随 §11 必填登记", "少于 2 组不出 CI，少于 10 组限制泛化声明，详见版本化 gates")
    body = replace(body, "**待填写（两项均必填，单位 ms）**；用公开 Train 负载试测拟定，在 Dev 正式运行前冻结 | 当前没有耗时证据，不虚构 SLA", "**50 / 13000 ms（提议）**；公开 Train 三轮最大 p95×1.5，按 50/1000 ms 向上取整，正式 Dev 前采纳冻结 | 单文档 664 chunks、三轮各 10 次真实试测；不替代正式性能验收")
    body = replace(body, "**待填写**：并发、每轮请求数、预热、缓存条件、请求顺序/seed、计时边界与 p95 算法；三轮逐轮判断，任一不通过则失败", "并发 1、正式每轮≥100 次、预热 10 次、无响应缓存、顺序 seed=20261006；nearest-rank ceil(0.95n)，包含外调/失败/超时；三轮逐轮全门通过")
    start = body.index("仅登记 Train 拟合 / Dev 验证尚不完整。")
    end = body.index("## 9.", start)
    body = body[:start] + """v0.3 提议按实际路径 `rerank/rrf/lexical/vector` 独立使用 Train 经验阈值网格，
在 FPR≤5% 下最大化 TPR，同分优先低 FPR 再取严格阈值，vector 越小越好。
每路径 Train 至少 20 正/20 负，Dev 至少 10 正/10 负；Dev FPR≤5%、TPR≥80%。
标签要求全部预登记需求/来源完整，歧义/冲突不作正例；无合法校准仍 insufficient。
七类独立负例各 split 各至少 3 条。规则详见 protocol §4 / gates；**尚未拟合校准产物**。
Task 1/4 后绑定实际计数及数据 hash，Task 10 产物绑定候选/路径/config hash。

""" + body[end:]
    body = replace(body, "当前仅有空库 schema，角色/权限、私有环境、日志与持久化消费入口未落实。", "Train/Dev 非超级用户 ingest/readonly 角色已实际建立并验证拒写；\n负责人使用自己的 VM 负责 Holdout，私有空库启动包已准备但尚未部署。\n私有访问/消费日志及持久化消费入口仍未实现。")
    start = body.index("## 11.")
    body = body[:start] + """## 11. 机器可读 gates v0.3 草案

当前文件：[gates](../evaluation/p3/lexical-ab-gates-v1.json)、
[schema](../evaluation/p3/lexical-ab-gates-v1.schema.json)、
[校验工具](../../scripts/p3_protocol_contract.py)。策略数值集中于 JSON；
可读规则见 [protocol v2](../evaluation/p3/lexical-ab-protocol-v2.md)，避免本文复制 JSON 后漂移。
`status=draft-pending-adoption`，新实验/政策 adoption 均 pending、record hash=null。

```powershell
backend/.venv/Scripts/python.exe scripts/p3_protocol_contract.py docs/evaluation/p3/lexical-ab-gates-v1.json
```

当前返回 **2**：策略尚未采纳、两个 adoption pending、采纳记录 hash 缺失，
没有剩余空白策略值。`--require-bindings` 还会拒绝未绑定数据；这些 null 是真实未完成项，
不能填伪造 hash，也不能为了预检去读 Holdout。

## 12. Task 0 闭合条件与当前状态

原 19 个策略缺项已形成提议：SEC/en 与 A_SHARE/zh 切片、负例每类每 split≥3、
nDCG 等级/去重/理想分母、统计组采样/seed/次数/小样本、校准方法/目标/样本/门、
性能负载/算法/绝对预算、P2 810 全分母 producer 兼容政策。
这些不是已采纳新门，须先登记采纳与版本 hash。

| DoD 项 | 当前状态 |
|---|---|
| protocol/gates/schema 版本化与校验 | 草案已材料化；语义校验拒绝 pending；正式采纳/冻结未完成 |
| 预算/统计/校准/切片/兼容政策 | 策略提议已补齐，待采纳；性能仅公开小试测，不作为业务验收 |
| 实例/角色 | G1 已就绪且本轮 readonly 复核 10/10；Train/Dev 两个运行角色已验证；Holdout 私有部署及访问边界待核验 |
| 候选输入预检 | 真实 BGE-M3/rerank 已在公开 pilot 调用；正式 roster/全库模型覆盖/producer/缓存/binding 未齐 |
| Task 1 | Gold/access schema、validator、真实公开样例与契约回归已交付；200 条标注/生产绑定未完成 |
| Task 2～7 | match/quote/split-seal/manifest/live guard/ceiling 正式工具仍待实现 |

全部数据/产物 hash、题型/切片与查询 ID、Gold/负例、corpus、模型、候选矩阵、
隔离访问/消费及 P2 退出证据在后续 Tasks 冻结；缺项为 Input Incomplete，不消费 Holdout。
Protocol Ready 只代表策略已采纳并完整；Task 0 全部 DoD 满足才可闭合。
本轮做了公开工具、角色、元数据与生产试测，没有执行正式 A/B、校准或 Holdout 验收。
"""
    return body


edit("docs/implementation/2026-10-06-p3-task0-protocol-gates-draft.md", draft)


def bootstrap(body):
    body = replace(body, "正式 roster/角色/数据与 Task 0 protocol/gates 未冻结", "Train/Dev 角色与 Task 1 工具已交付；正式 roster/数据与 Task 0 protocol/gates 未冻结")
    body = replace(body, "Task 0 草案 v0.2", "Task 0 草案 v0.3")
    body = replace(body, "- **授权边界**：本次仅优化文档及只读核验依赖。下文未完成步骤仍是计划，不表示已摄入、抽取、实现 Phase A 工具或开启 Holdout；既有 G1 执行结果与本次审查分开记录。", "- **当前实施**：用户已授权按顺序实现；[Task 0/1 交付记录](./2026-10-06-p3-task01-bootstrap.md)包含协议提议、Gold 工具、来源候选、Train/Dev 角色和公开 pilot。历史审查/G1 原证据不改；未完成步骤仍是计划。")
    body = replace(body, "评测库现仅部署超级用户，读写分离/封存角色及消费入口仍未就绪。", "本轮 Train/Dev 已建立非超级用户 ingest/readonly 角色并验证拒写；评测主库仍为 0 文档/0 Facts。\n独立公开 pilot 为 1 文档/88 Facts/664 chunks/664 vectors，未混入正式主库。\nHoldout 由项目负责人在自己的 VM 负责，启动包已准备未部署，消费入口未实现。")
    body = replace(body, "v0.2 草案已有必填缺项", "v0.3 草案已补齐 19 个策略提议，待采纳")
    body = replace(body, "| 1 Gold schema/validator | 正式产物未建 |", "| 1 Gold schema/validator | schema/validator、5 条真实 HTML 公开样例、PDF 三输入 ROA 契约与 38 项回归已交付；200 条/生产绑定未完成 |")
    start = body.index("核验的 8 个 Phase A 文件入口当前均不存在；")
    end = body.index("`p1_freeze_core.py", start)
    body = body[:start] + "本轮已新增 Task 1 契约与 CLI 等 9 个 p3 脚本；原目录核验的 12 个环境/复审探针属于历史库存。\n不能按旧 basename 是否存在判定功能完成，也不能把当前 Gold 校验工具算作 Task 2～7。\n" + body[end:]
    body = replace(body, "设计；此列表说明依赖，不表示本次已授权执行这些工具或数据工作。", "设计；用户本轮授权的 Task 0/1 与准备工作见交付记录，其余正式工具未完成。")
    body = replace(body, "新报告来源/许可/家族/暴露清单，合格未见数量与 Structured/Calc 独立标注人员。", "新报告来源/许可/家族/暴露审计；20 已见 +10 候选、9 元数据已核实，合格未见当前 0；负责人承担私有标注/环境，仍须实际资格证明。")
    body = replace(body, "独立空库部署 profile 已登记；读写/隔离角色、Holdout 私有入口、访问日志和持久化消费入口未落实。", "独立空库及 Train/Dev 运行角色已落实；Holdout 私有包待 VM 执行/权限核验，访问日志与持久化消费入口未落实。")
    start = body.index("既有执行已建独立空库并完成 G1；本次审查仅核验状态")
    body = body[:start] + "本轮 Task 0/1 与准备工作已实际执行；没有正式 Calibration、BM25 晋升或开封 Holdout。\n"
    return body


edit("docs/implementation/2026-10-06-p3-freeze-bootstrap.md", bootstrap)
edit("docs/adr/0031-p3-eval-corpus-and-freeze-strategy.md", lambda b: replace(b,
    "- **授权边界与进展**：本次修订文档及只读核验。独立空库的 [G1 执行记录](../implementation/2026-10-06-p3-eval-instance-bootstrap.md)已形成；schema 就绪不等于角色隔离或数据就绪。正式工具、split、manifest、Task 0 protocol/gates 尚未建成或冻结；[后续审查](../review/2026-10-06-p3-new-docs-review.md)不执行部署、迁移、摄入或模型调用。",
    "- **当前进展（2026-10-06）**：用户已授权按顺序实施；[Task 0/1 交付](../implementation/2026-10-06-p3-task01-bootstrap.md)完成协议提议、Gold 校验工具、来源元数据、Train/Dev 非超级用户角色与公开生产 pilot。负责人使用自己的 VM 负责 Holdout，私有启动包已准备未部署；正式 split/manifest/guard/消费与协议采纳未完成。历史 [G1](../implementation/2026-10-06-p3-eval-instance-bootstrap.md)与[审查](../review/2026-10-06-p3-new-docs-review.md)原记录保留。"))


def implementation_index(b):
    b = replace(b, "v0.2 草案，必填项未齐、待拍板", "v0.3 策略提议已齐、待采纳")
    b = replace(b, "角色隔离、数据、消费入口未就绪", "历史记录；当前 Train/Dev 角色已就绪，私有部署/数据/消费仍待完成")
    b = replace(b, "实际名单/角色及 Task 0 当前协议未冻结。", "实际名单及 Task 0 当前协议未冻结；Train/Dev 角色与 Gold 校验工具已交付，负责人 VM 私有启动包待执行。")
    marker = "| [P3 Task 0 协议与 gates 草案]"
    pos = b.index(marker)
    b = b[:pos] + "| [P3 Task 0/1 与公开准备交付](./2026-10-06-p3-task01-bootstrap.md) | 工具/提议已交付；正式验收未启动 | 19 项策略提议、Gold schema/validator/38 项回归、真实生产 pilot、30 份来源候选、Train/Dev 运行角色与负责人私有启动包；原始证据单独封存 |\n" + b[pos:]
    return b


edit("docs/implementation/README.md", implementation_index)
edit("docs/adr/README.md", lambda b: replace(b,
    "G1 空库已就绪，roster/角色/Task 0 协议未冻结", "G1/Train-Dev 角色就绪，Gold 工具交付；roster/私有隔离/Task 0 未冻结").replace(
    "\n> 编号说明：", "\n| [0032](./0032-p3-eval-policy-proposal.md) | P3 组采样统计、路径校准、真实 pilot 预算与 producer 兼容政策 | 提议待采纳；工具/公开准备已实施 | P3 Task 0/1 |\n\n> 编号说明：", 1))


def roadmap(b):
    b = replace(b, "## 当前实施状态（2026-10-05）", "## 当前实施状态（2026-10-06）")
    b = replace(b, "Gold 标注/校准/密封 holdout 未开始，共享开发库未迁移", "[Task 0/1 与公开准备](./docs/implementation/2026-10-06-p3-task01-bootstrap.md)已交付：协议提议/Gold 校验/真实公开 pilot、Train/Dev 角色、20 已见+10 新来源候选；正式评测主库仍为空，协议待采纳、合格未见 0、私有启动包未部署，200 条标注/校准/密封验收未完成；共享开发库未迁移")
    return b


edit("ROADMAP.md", roadmap)
edit("TODO.md", lambda b: replace(b, "## P3：完整混合检索\n", "## P3：完整混合检索\n\n**准备进展（2026-10-06）**：[Task 0/1 交付](docs/implementation/2026-10-06-p3-task01-bootstrap.md)已完成协议提议、Gold schema/validator 与 38 项回归、公开生产 pilot、Train/Dev 运行角色及新来源元数据；负责人使用自己的 VM 承担 Holdout，启动包已准备未部署。正式协议采纳、200 条标注/生产 binding 与私有隔离仍未闭合。下一项为 Task 2 evidence-match 与 golden，随后 Task 3 quote 契约及 split/manifest/guard/ceiling。\n"))
print(json.dumps({"updated_live_docs": 7, "historical_reports_changed": False}))
