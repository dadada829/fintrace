# P3 剩余 19 题引用与完整来源闭环

本轮在 CentOS7 `192.168.100.128` 的独立公开 v4 目标完成 24 份报告重新生产、全部向量、来源绑定和同一候选 202 题真实检索。原来的 19 题全部取得完整来源覆盖；全体 160 道公开正例达到 160/160，来源组达到 203/203。正式 P3 业务验收仍开放。

## 同一候选的完整数字

| 项目 | 实际结果 |
|---|---|
| 公开原件及全新生产 | 24/24，Train 14、Dev 10；原件 SHA256、页/块/表/格数量逐份与 v3 一致 |
| 页 / 块 / 表 / 格 | 3431 / 61209 / 6947 / 1300169 |
| 新切片 | 72630；比 v3 的 67,842 增加 4,788 |
| 已提交事实 / 抽取缺口 | 2670 / 12012 |
| 向量完整覆盖 | 72630/72630 |
| 严格复用 / 新 API 生成向量 | 47301 / 25329；复用逐条独立审计失败 0 |
| 公开题目绑定 | 160/160 |
| 目录原件单元 / 已定位单元 | 349 / 343；不要求未被题目使用的目录单元全部绑定 |
| 原页上下文 / 原生 HTML 块绑定 | 93 / 2 |
| 负例语料前提 / 指定五条独立语义复核 | 42/42 / 5/5 |
| 真实请求 / 执行错误 | 202/202 / 0 |
| 检索健康 | {"normal": 199, "degraded": 3}；通道失败 0 |
| 正例意图 / 路由匹配 | 160/160 / 160/160 |
| 来源组覆盖 | 203/203，100% |
| 正例全部要求来源均完整覆盖 | 160/160，100% |
| 原来未完整的 19 题 | 19/19；剩余 0 |
| 直接事实身份及数值匹配 | 69/69 |
| 计算数值、单位、比例与币种精确 | 11/11 |
| 负例无数值答案 / 预期状态匹配 | 42/42 / 36/42 |
| 交付原文片段范围核验 | 17055/17055；范围污染 0 |
| p50 / p95 请求耗时 | 3467.5185 ms / 8918.4750 ms |
| 当前工作树单元测试 | 3030/3030；失败、错误、跳过 0，108 项 integration 未选择 |
| 针对性回归 | 139/139；失败、错误、跳过 0 |

| 正例类型 | 题数 | 完整题 | 来源组 |
|---|---:|---:|---:|
| diagnostic | 32 | 32/32 | 64/64 |
| narrative_single_hop | 40 | 40/40 | 40/40 |
| structured | 48 | 48/48 | 59/59 |
| table_single_hop | 40 | 40/40 | 40/40 |

| 负例类型 | 题数 | 预期状态匹配 | 数值答案数 |
|---|---:|---:|---:|
| ambiguous | 6 | 6/6 | 0 |
| incomparable_period | 6 | 0/6 | 0 |
| missing_fact | 6 | 6/6 | 0 |
| no_evidence | 6 | 6/6 | 0 |
| unknown_metric | 6 | 6/6 | 0 |
| unknown_unit | 6 | 6/6 | 0 |
| zero_denominator | 6 | 6/6 | 0 |

整轮执行错误 0，检索健康为 normal 199、degraded 3。已逐题回读三次降级：同次 Top-10 中的 5 个表概况候选没有可引用的真实表头，原文校验按现有 quote_mismatch 规则剔除并沿原排名补足。独立只读数据库检查确认这 5 个候选的可用原文表头格均为 0；4 路召回均正常、重排错误 0，三题必需来源全部完整。保留真实降级状态及剔除记录，不将其改成 normal；候选无头概况问题仍可另行改进。诊断原始收据保存在无损拆包中的 `degraded-diagnosis.json`。

## 修复与来源修订的分别核算

两条计算题的原日期按物理页同列年/月日唯一对齐补齐；正文表格真实行加入切片；定位问句使用原文行标签与范围；严格词法无命中才在固定文档和空间回退文字词项 OR。引用仍核对原件摘要、原格/块/物理页定位及完整原文，不扩大覆盖匹配条件。美的现金及现金等价物变化额为 58,736,462 千元，招商银行变化额为 1,123,553 百万元，两期输入来源均完整交付。

Adobe 三题原标注无法完整回答原问句。负责人已实际复核并回复“通过”，绑定更正包摘要 `658a63fa5b927f4aeb7999b3542132cbdec10a03c764dd7ff7f7bdff845c26f0`。仅替换三题指定叙述来源，数值真值、问句、其余 157 题和固定分母保持；原批准包与旧生产结果保留。原生 HTML 引文先在真实原件回读，再从同一原件重放 canonical 块，并与数据库块逐字相等后关联真实切片。

| 比较口径 | 来源组 | 完整正例 | 新检索调用 |
|---|---:|---:|---:|
| 旧 v3 交付、原批准来源 | 182/203 | 141/160 | 历史完整轮次 |
| 同一旧 v3 交付、已批准三题更正来源 | 185/203 | 144/160 | 0 |
| 本轮新 v4 完整候选、已批准更正来源 | 203/203 | 160/160 | 202 个固定请求 |

按相同批准来源比较，实际检索增加 18 个来源组、16 个完整正例；退步 0。来源修订带来的 3 个来源组/3 个完整题独立核算，不记为检索提升，也不拼接不同轮次的最佳结果。

## 原来 19 题的逐题结果

| 题号 | 本轮来源组 | 结论 |
|---|---:|---|
| `guide50-delta-ashare-000333-2024-cash_and_equivalents` | 2/2 | 完整 |
| `guide50-table_single_hop-ashare-000001-legacy-029` | 1/1 | 完整 |
| `guide50-narrative-ashare-000333-2024-2` | 1/1 | 完整 |
| `guide50-diagnostic-ashare-000333-2024-intangible_assets-2024` | 2/2 | 完整 |
| `public160-narrative-jpm-2025-1` | 1/1 | 完整 |
| `public160-narrative-adbe-2024-1` | 1/1 | 完整 |
| `public160-narrative-adbe-2024-2` | 1/1 | 完整 |
| `public160-narrative-ashare-600519-2024-1` | 1/1 | 完整 |
| `public160-narrative-ashare-002594-2024-1` | 1/1 | 完整 |
| `public160-narrative-ashare-002594-2024-2` | 1/1 | 完整 |
| `public160-table_single_hop-gs-2025-additional_paid_in_capital-2025-12-31` | 1/1 | 完整 |
| `public160-table_single_hop-wmt-2025-accounts_payable-2025-01-31` | 1/1 | 完整 |
| `public160-diagnostic-jpm-2025-cfi_investing-2025-12-31` | 2/2 | 完整 |
| `public160-diagnostic-adbe-2024-accounts_receivable_net-2024-11-29` | 2/2 | 完整 |
| `public160-diagnostic-ashare-600519-legacy-093` | 2/2 | 完整 |
| `public160-delta-ashare-600036-2024` | 2/2 | 完整 |
| `public160-table_single_hop-ashare-002594-2024-accounts_receivable_net-2024` | 1/1 | 完整 |
| `public160-table_single_hop-ashare-002594-2024-contract_assets-2024` | 1/1 | 完整 |
| `public160-diagnostic-ashare-002594-2024-deferred_tax_assets-2024` | 2/2 | 完整 |

## 版本与保留的验收条件

固定运行目标为 `public-v4-complete-source-20261011`，数据库 `fintrace_eval_20261011_v4`。生产源码摘要 `23c38e9caf2dd19a1e131eb401b54ffb659ec52959a825301f32454e0103fb3b`；检索候选源码摘要 `8b71e15133b6580c656789cca63d064d335d598361dcb71f6a05d581f59340bc`，生产与本轮候选的 app 字节相同；完整语料指纹 `f79cb7cd813349a7162dda9aa57877251e61053080982e5630a5ba2d88d0d762` 在检索前后保持。运行工具、配置、绑定 Gold 摘要和全部原始响应均随候选封存。12 个受保护用户路径在阶段提交后逐字节保持，P4 文档与既有未跟踪项没有纳入本轮提交。代码阶段本地提交为 `4d9b1ec`，结果另作本地阶段提交，不 push。

本轮只关闭公开正例的引用及完整来源缺口。负例无错误数值为 42/42，但 6 条不可比期间负例状态仍未匹配。独立语义审批仅绑定指定五题，42/42 自动语料前提不等于 42 题负责人独立复核。完整 Top-10 Recall 尚未测量；正式协议、校准、私有隔离与密封等既有验收门继续开放。私有 Holdout 未读取，未修改 SSH 或启动其他虚拟机，不能把本轮来源全覆盖写为正式 P3 通过。

证据：[完整成绩](../review/2026-10-12-p3-complete-source-evidence/summary.json)、[逐类及逐题分析](../review/2026-10-12-p3-complete-source-evidence/analysis.json)、[来源绑定与审批摘要](../review/2026-10-12-p3-complete-source-evidence/binding.json)、[源码与候选](../review/2026-10-12-p3-complete-source-evidence/candidate.json)、[全部原始响应及脚本无损拆包索引](../review/2026-10-12-p3-complete-source-evidence/raw-public-index.json)、[文件摘要](../review/2026-10-12-p3-complete-source-evidence/files.sha256.json)。

复跑需使用固定登记目标和已批准更正包，按 `python scripts/p3_finish_public_rebuild.py --directory <new-v4-production-dir> --source-corrections docs/review/2026-10-11-p3-adobe-source-corrections-evidence` 完成向量、独立审计、绑定和完整检索；已有绑定可执行 `python scripts/p3_public_preaccept.py --binding <v4-binding-dir> --output <new-output-dir>`。`FINTRACE_P3_PUBLIC_RUNTIME=public-v4-complete-source-20261011`；复用源显式为 `FINTRACE_P3_VECTOR_SOURCE_RUNTIME=public-v2-20261011`。所有输出拒绝覆盖历史包，凭证只从忽略目录读取。
