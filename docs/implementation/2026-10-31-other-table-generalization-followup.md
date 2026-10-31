# ADR-0069：A 阶段语义修正与独立公司复验

- 日期：2026-10-31；接续[首轮泛化记录](2026-10-31-other-table-generalization.md)，其失败结果保持原样。
- 应用摘要：`8363406f0a3a6ed72161adea32bf889d97eab36b9e5a1b94395705d9790bf2d1`。
- **A 的规则泛化与工程专项通过**，可按 ADR 接续 B1；B/C 产品规则尚未实施。C5 实际报告/浏览器消费、WR 生效与生产启用仍开放。

## 已实现的语义修正

| 问题 | 修正与防线 | 回归依据 |
| --- | --- | --- |
| 净账面价值/净账面金额 | 标准净额概念、终结行及直接引入该表的固定资产净额主题共同证明资格 | Alibaba/JD 的真实源格；更换为无形资产主题须拒收 |
| 固定资产行不写 net | 标准净额概念与明确的固定资产科目族一致；gross、收购、折旧等冲突词仍拒收 | GS 的固定资产源格；原非法标签回归 |
| 费用复数与税项简称 | 对 expense/expenses、benefit/benefits、tax/taxes 归一，仍限制为费用/收益/拨备合计；当期/递延组成不冒充总额 | A4 的真实税表及原反例 |
| 空行名税合计 | 同表明确当期税和递延税、列内金额合计相符、直接税费主题及唯一标准总额标签；缺一拒收 | Alibaba；主题/组成/勾稽/终结行变异 |

没有增加公司或表序号生产白名单，没有新增数据类字段或改变原快照字段集合；仍用完整原始主体、期间、单位、可见数值及唯一写入入口复查。

## 预期纠正与历史保留

首轮 A3 的京东税费用 3 格，在可见表中以括号作为利润扣减项，原 iXBRL 的 `IncomeTaxExpenseBenefit` 却是无负号的正值。原预期把可见负数直接当费用值，不满足当前“展示金额 × 倍率与标签值相等”的契约。现更正为拒收，保持 `value_mismatch`；没有给事实写入错误符号，也未实现未经验证的显示符号转换。

因此 A3 原 20 个正例中，3 格更正为反例；纠正后开发预期为 **17 个正例、21 个反例**，本候选全部正确。原 A3 的 5/20 结果及原预期不覆盖，依据见 [expectation-correction.json](2026-10-31-other-generalization-evidence/a4/expectation-correction.json)。用于修改规则的 Alibaba、JD、GS 转开发；JPM 未用于调参，保留其验证身份。

## 同候选独立公开样本

保留未用于修改规则的 Amazon、可口可乐、JPM，并按事先登记的新样本 Intel/AMD 补测。新原件来自 [AMD 官方申报](https://ir.amd.com/financial-information/sec-filings/content/0000002488-25-000012/amd-20241228.htm)及 [Intel 官方申报](https://www.intc.com/filings-reports/all-sec-filings/content/0000050863-25-000009/intc-20241228.htm)。先登记发行人/年度，下载后冻结摘要，使用旧解析器和完整原始行独立建立预期，再运行当前资格规则；没有使用正式未见集。

| 类型 | 应恢复/正确源格 | 独立发行主体数 |
| --- | ---: | ---: |
| 固定资产净额 | 10/10 | 3 |
| 库存合计 | 6/6 | 3 |
| 所得税费用合计 | 12/12 | 4 |
| 反例正确拒收 | 38/38 | 含维度、母公司、税率桥接和符号冲突 |

共 5 个独立发行主体，正例 **28/28**、反例 **38/38**。同一主体多列、多表不增加公司数，同值多源格不增加独立事实身份。Intel/AMD 的首测为正例 14/14、反例 17/17，含 52/53 周财年和税收益负号。该结果只证明登记范围，不代表任意年报均支持。

结果：[独立覆盖汇总](2026-10-31-other-generalization-evidence/a5/independent-coverage.json)、[新原件登记](2026-10-31-other-generalization-evidence/a5/acquisition-plan.json)、[AMD/首次 Intel 获取回执](2026-10-31-other-generalization-evidence/a5/acquisition-receipts.json)、[Intel 正确官网路径回执](2026-10-31-other-generalization-evidence/a5/intel-corrected-host-receipt.json)、[新样本冻结预期](2026-10-31-other-generalization-evidence/a5/independent-expected.json)、[新样本首测](2026-10-31-other-generalization-evidence/a5/independent-result.json)。Intel 第一次官网路径请求失败，使用同一已登记申报的正确官网路径取得原件，未更换发行人或年度。

## 工程检查与生效边界

本候选定向非集成检查 **568 通过、0 失败、0 错误、0 跳过**：145 项附注/快照/作业回归、354 项 HTML/PDF 与作业契约、69 项 P5/P7/来源消费回归。Ruff、格式和受影响模块 mypy 通过，有既有第三方弃用告警。见 [检查汇总](2026-10-31-other-generalization-evidence/a4/checks-summary.json)。未拼接旧候选成绩。

## 同候选真库与恢复验收

独立空库 `fintrace_pdf_1f1704490ac9` 从原件执行真实 HTTP 上传，使用 reader 角色实际验证 `transaction_read_only=on`；没有覆盖旧库或历史回执。

| 验证范围 | 最终结果 |
| --- | ---: |
| 冷启动文档/事实作业 | 10/10 成功 |
| 持久表/源格 | 1465/271413 |
| 冻结快照与 L1 合格来源、活跃事实值复查 | 56/56 |
| 持久反例正确拒收 | 33/33 |
| 重复上传 | 业务行保持一致 |
| 真库集成 | 3 通过，0 失败/错误/跳过 |
| 写入/冲突/回滚/并发/重试专项 | 13 个场景通过 |
| 向量/产品模型调用记录 | 0/0 |

56 格包含原 17 格、Apple、转开发的语义案例及新独立来源；它与独立公司 28 格不是两个可相加的独立业务分母。总活跃事实 1071 是这 10 份原件的工程结果，不是本修复新增事实数，也不证明全部其他指标正确；既有非目标缺口/冲突照实保留。尚未用完整旧规则反事实链路证明自然补缺净增，WF-2 的业务补缺价值继续单列未证明。

13 个场景包括首次/重复、主表先后与冲突、非法同值拒绝、完整基线先到、提交前回滚、双 worker、成功重放、旧版本拒绝、提交后回执丢失重试和失败回滚后恢复。均绑定本应用摘要，测试只回收该新库的随机隔离 schema。初次 pytest 调用因默认排除 integration 而执行 0 项，不计通过；显式 `-m integration` 的最终 XML 为 3 项实际执行。

证据：[验收汇总](2026-10-31-other-generalization-evidence/a5/acceptance-summary.json)、[冷启动与重复结果](2026-10-31-other-generalization-evidence/database/result.json)、[56 正例及 33 反例读回](2026-10-31-other-generalization-evidence/database/reference-cells.json)、[真库集成 XML](2026-10-31-other-generalization-evidence/database/contracts-executed.xml)、[11 个合同场景](2026-10-31-other-generalization-evidence/database/contract-scenarios.json)、[回执丢失重放](2026-10-31-other-generalization-evidence/database/ack-loss-replay.json)、[失败恢复](2026-10-31-other-generalization-evidence/database/failed-job-resume.json)。本轮合计 568 项非集成和 3 项集成，不将两者表述为全量测试。

C5 的实际报告/浏览器联合消费、WR/F-03 的处理身份/重建/校准与回退、正式 P3 和生产开关分别保持开放。现有 PDF 正文修复仍按 WP 推进。未 commit、未 push。

下一项为 B1：冻结应收账款净额、商誉、无形资产的允许概念、净额/期末语义及原始正反例，再扩展 HTML/iXBRL 指标规则；沿用独立公司、持久写入和同候选验收要求，不直接启用全部指标。B1 与更后批次的产品实现、数据生效分别登记。
