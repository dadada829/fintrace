# P3 公开路由与计算交付修复

最终同轮公开测量 `retrieval-v7-routing` 的 202/202 请求执行成功、异常 0，意图与路由均 **160/160** 匹配；42/42 负例无数值答案。**路由修复完成，P3 正式验收仍未通过。** 已验证交付来源组仅 38/203，完整来源正例 25/160，计算实际产出并精确匹配 9/11；全部未通过项保留分母。

候选 app 文件摘要为 `b02810309bde6d0999d025a81af011dfdc90fa1e4074b71da0e28c783f2825a0`，绑定包摘要为 `c7e84a5c22e776e1cdb27921e6e5df1caaa011905c1114492ea52c76b8001b0f`。原生产 parser_version 仍为 `p3-public-production-9f1ae095be44c80e`，24 份公开报告和向量保持；完整 corpus 在运行前后均为 `ffd76a08d6a1c96920e8c8f40929d6d0fd51f7177dff07c017aac5a59521aaa2`。

| 修复 | 实际行为 | 回归与证据 |
|---|---|---|
| 表格查证误走普通事实查询 | “定位原格、行标签、期间表头”进入 text_retrieval | 批准的 40 条真实表格题全部规则与服务路由匹配 |
| 双期变化额缺少比较输入 | 识别明确的两期截止日，不当作单期起止区间；查两期实际事实，校验指标、主体、口径、币种、单位及期间 | 10 条批准变化额输入的数学测试；反向、非法和未选择日期、异指标/异期间/异币种拒绝 |
| 数值加原文说明误路由 | 主数值问题与额外披露要求进入 composite；开放描述中的风险/质量词不单独强制诊断 | 32 条组合题及 40 条正文题全部路由匹配；事实仍按现有接口作辅助，严格双需求交付待完善 |
| 目标指标被后续输入科目覆盖 | 优先主问题中的指标，允许空格/连字符等价；排除短语同步保持 | 资产负债率及收购日资产/公允价值资产排除回归 |
| 表格回退把单格当计算答案 | 计算题可保留表格输入证据，未经计算的单格不进入数值答案 | 同一校准通过的原值格用于事实题可答数、用于计算题拒答的对照回归 |
| 比率与变化额公式混淆 | 交付公式明确为 `current - base` 或 `current / base - 1`；变化额不依赖非零分母 | 两期输入及原量级保持；零基数差额可计算，增长率仍拒绝 |
| 未声明币种的 dollars 放行人民币 | dollars 须明确声明支持的币种；不从来源自动补转换目标 | 茅台真实来源的真库前后探针：修复前 sufficient 并返回 CNY 原值；修复后 insufficient、无数值；补单位与币种回归 |

| 最终同轮指标 | 结果 |
|---|---|
| 正例 / 负例运行 | 160/160；42/42；执行异常 0 |
| 意图 / 路由匹配 | 160/160；160/160 |
| 已验证来源组 / 完整来源正例 | 38/203；25/160 |
| Fact 槽完整身份与数值 | 62/69 |
| 计算值、单位、量级、币种精确匹配 | 9/11 |
| 负例期望状态匹配 | 36/42 |
| 负例无数值答案 / 错误数值 | 42/42；0/42 |
| 交付来源作用域污染 | 0/1145；允许 UUID 与原件 hash 双核验 |
| 检索健康 | normal 199/202；degraded 3/202 |
| P50 / P95 | 2296.7805 ms / 6455.806 ms |
| 模型 / 并发 / 每请求预算 | BAAI/bge-m3；Qwen/Qwen3-Reranker-8B；2；45 秒 |

| 题型 | 路由匹配 | 来源组覆盖 | 完整来源题 |
|---|---|---|---|
| 结构化 | 48/48 | 0/59 | 0/48 |
| 表格单跳 | 40/40 | 0/40 | 0/40 |
| 正文单跳 | 40/40 | 25/40 | 25/40 |
| 诊断 | 32/32 | 13/64 | 0/32 |

六条不可比期间请求仍返回 ambiguous，草案预期 insufficient，严格状态匹配保留为 0/6。其余六类各 6/6 状态匹配；全部七类均无数值答案。公开负例前提仍为 37/42、独立语义复核 0/42，本次结果没有升级为正式负例采纳。

美的货币资金与招商银行总资产的两条变化额请求实际拒答；[四条事实的只读精度核验](./2026-10-10-p3-routing-fix-evidence/live-period-precision.json)确认期末分别为 2024-12-31、2023-12-31，数据库 `period_precision` 全部是 `year`。批准输入的完整日期数学回归与生产事实的期间资格是两层检查；不把测试中的完整输入假设当成实库已达标。后续须从原报告补可验证日期来源并经生产路径更新，不能直接把 year 改为 exact。

此次真实请求文本 202/202 保持。修正一条资产负债率请求的显式目标：从首个输入 `total_liabilities` 改为问句识别的 `debt_to_assets`；另有恒瑞正文题的 `gross_margin` 主题从解析规则来源变为显式来源，解析后的指标值保持。该调整仅从生产词表及问句确定，未用期望路由或答案值强制业务输出，已在候选描述和分析中登记。

最终只采用 v7 同轮全部结果。未完成的早期运行、which 导致六条状态退步的运行及币种修复前的完整运行均保留原始文件和独立摘要，不与最终轮拼接最好成绩。[前一阶段](./2026-10-10-p3-numeric-request-fix.md)的完整来源题仍是 25/160；本轮增退各 0，来源组增加主要来自组合路径的实际交付。本文仅总结最终指标，过程原证据另存。

`38/203` 为当前严格适配器从 Top-8 交付核验的覆盖，不是正式 Recall@10。事实数字格缺行标签/期间表头引用、原页区域与存储块定位映射、计算版本及具名输入的计分适配仍开放；不能以路由匹配代替来源通过。未启动正式校准、对照、三次固定性能门或私有 Holdout 验收；本轮包含全部降级及两条计算拒答，不按成功子集报告。

质量门：**463/463 定向检查、2,701/2,701 单元通过**，失败 0、跳过 0；105 项 integration 按单元命令排除，公开真库检索另行完成。Ruff、380 文件格式、237 源文件 mypy 通过；第三方 Starlette 弃用告警 1 条。六个既有用户改动文件保持原字节。

证据：[同轮摘要](./2026-10-10-p3-routing-fix-evidence/summary.json)、[逐请求输出](./2026-10-10-p3-routing-fix-evidence/queries/)、[分析与计算核对](./2026-10-10-p3-routing-fix-evidence/analysis.json)、[质量门](./2026-10-10-p3-routing-fix-evidence/validation.json)、[实际候选](./2026-10-10-p3-routing-fix-evidence/candidate.json)、[dollars 真库前后探针](./2026-10-10-p3-routing-fix-evidence/dollar-currency-probe/)、[归档核验探针](./2026-10-10-p3-routing-fix-evidence/archive-probe.snapshot.txt)、[字节摘要](./2026-10-10-p3-routing-fix-evidence/files.sha256.json)。

复跑使用新目录：

```powershell
backend/.venv/Scripts/python.exe scripts/p3_public_preaccept.py --binding docs/evaluation/p3/public-live-binding-v1 --output backend/var/p3-public-replay/routing-new-run
cd backend
.venv/Scripts/python.exe -m pytest tests/test_p3_public_routing.py tests/test_rag_query_analysis.py tests/test_rag_structured.py tests/test_rag_numeric_requests.py tests/test_rag_evaluation.py
.venv/Scripts/python.exe -m pytest -m 'not integration'
```

后续优先完善真实来源上下文、定位及 Calc 计分适配、组合题严格数值和文本双需求交付；修复两条实际期间精度缺口及六条不可比期间状态。剩余 3 条公开绑定、5 个负例前提、私有复核/资格/隔离/密封、协议及正式指标仍开放。
