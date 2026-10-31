# ADR-0069：A 阶段公共证据与首轮跨公司验证

- 日期：2026-10-31；按 [ADR-0069 修订版 3](../adr/0069-first-batch-note-evidence-contract.md)实施。
- 当前应用摘要：`3e144d961ec8e6bf4d31c05a86d709be6f4f73eb33467b1a418532508c254d69`。
- **公共判断已改进，A 泛化仍未通过，B/C 未启动。** 本候选尚未做真库冷启动、实际消费及 WR 生效；原候选 C4 成绩不移作本候选验收。

## 实现与证据契约

| 改动 | 行为与边界 |
| --- | --- |
| 净额/合计语义 | 不再只匹配少数完整行名；处理 property/plant/equipment 组合、标点变化、库存净额及税费用/收益连接词，仍校验标准概念和排除性标签 |
| 只有 Total 的行 | 仅支持期末库存/固定资产，要求数值列的终结行、直接引入该表的主题段落，以及原有概念/主体/范围/期间/单位证据；不能从全文任取一个主题词 |
| 裸年度列头 | 同原件年度合并利润表的原始标题、表头、格绑定和 context 证明年度区间，与附注完整起止日及发行人一致；不是仅凭天数或报告类型推断 |
| 金额表附带税率 | 当期税/递延税组成表可保留表尾有效税率；含法定税率桥接证据的税率调节表仍拒收 |
| 持久化与回放 | 新解析附注标记 `inline-source-v2`，在已有 `scope_context` 中增加 `annual_sources` 原始证据；不改变数据类字段集合，外层快照仍为 `facts-source-v3`。旧 v1 可读取，但没有年度证据不能获得该新路径资格 |

`annual_sources` 保存原利润表 ordinal/title、原始表头 grid、列号与全部原标签绑定、引用 context 树。它不保存 `is_annual=True`。该证据随现有来源元数据落盘，适配器回读与快照往返已测；实际 PostgreSQL 写入尚未复验。生产器保持 `upload-facts-v2`，应用摘要变化使旧作业不能静默按新规则恢复；旧成功结果不改写。

新增回归覆盖 Apple 原失败五格、年度证据缺失/季度/主体/起止日/标题/列日期冲突、非法标签、税率调节、Total 的主题/终结行要求、Tesla/Oracle 已暴露正例、快照和持久化适配器。

## 最终候选的精确结果

| 范围 | 结果 | 身份/限制 |
| --- | ---: | --- |
| 原三份开发原件 | 17/17 | 开发回归，不能证明跨公司泛化 |
| Apple 历史失败源格 | 5/5 | 已转开发；原 0/5 不覆盖 |
| A1 冻结预期复跑 | 正例 14/14；反例 22/22 正确拒收 | Amazon + Tesla；Tesla 因首次 0/9 已转开发 |
| A2 冻结预期复跑 | 正例 11/11；反例 8/8 正确拒收 | 可口可乐 + Oracle；Oracle 因首次税费用缺失已转开发 |
| A3 独立检查 | 正例 5/20；反例 18/18 正确拒收 | Alibaba、京东、摩根大通、高盛；未据其结果修改本候选 |
| 附注/快照/作业定向回归 | 102 通过，0 失败/错误/跳过 | 本候选实跑 |
| HTML/PDF 等价及作业契约 | 354 通过，0 失败/错误/跳过 | 本候选实跑 |

本轮合计 **456 项非集成检查通过**，Ruff/格式与受影响模块 mypy 通过；有既有第三方弃用告警。没有把原候选 475 项或历史 452 项加入本轮计数。

A3 仍缺固定资产 6 格、所得税 9 格。真实形态包括 Net book value、Net carrying amount、无标签税合计、income tax expenses 及 provision for taxes；库存正例已恢复。不能仅按公司数量或部分命中的格宣布 A 通过。

历史首次测量、冻结预期和新候选复跑分别保存。Amazon/可口可乐未用于本轮规则修改；Apple/Tesla/Oracle 的转用登记见 [role-transitions.json](2026-10-31-other-generalization-evidence/role-transitions.json)。A3 若用于后续修改也须转为开发并补新独立样本，不能修完再把它称为未参与调参。

## 接续与验收

下一步先基于原始章节、组成结构和净额/合计语义处理 A3 的 15 格缺失，保持公司及完整行名不进入生产白名单；登记样本用途变化并另取独立公司验证。随后以同一最终候选补真库及消费端验收。A 通过后才能进入 B，不降低现有正确性门槛。

本轮数据库调用 0、模型调用 0，未切生产、未 commit、未 push。原数据库和历史报告保留。

原始结果见 [summary.json](2026-10-31-other-generalization-evidence/summary.json)、[A1 首测](2026-10-31-other-generalization-evidence/a1/independent-result.json)、[A1 最终复跑](2026-10-31-other-generalization-evidence/a1/final-replay.json)、[A2 首测](2026-10-31-other-generalization-evidence/a2/independent-result.json)、[A2 最终复跑](2026-10-31-other-generalization-evidence/a2/final-replay.json)、[A3 独立测量](2026-10-31-other-generalization-evidence/a3/independent-result.json)、[102 项 XML](2026-10-31-other-generalization-evidence/tests-verified.xml)、[354 项 XML](2026-10-31-other-generalization-evidence/shared-paths.xml)。复跑探针 `scripts/other_table_registered_probe.py` 读取登记与冻结预期并拒绝覆盖原结果；复跑须使用新的 `--output`，不能重复计作独立试验。
