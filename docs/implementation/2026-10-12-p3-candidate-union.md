# P3 公开两题词法过滤修复与全量回归（2026-10-12）

两题过滤漏失已关闭，公开无排序上限全部达到原 95% 门槛。全链来源与数值保持完整；
最终工程复测 p95 仍高于 13 秒预算，有一次重排超时降级，性能与正式 P3 验收保持开放。

## 修复与范围

旧 v2 在同文档的其他切片严格命中时，阻断正文 OR 候选，排除招商银行的真实相关原文。
本轮按 [ADR-0035](../adr/0035-p3-lexical-candidate-union.md) 升级为
`v3_strict_union_any_text`：严格 tsquery 与正文 OR 始终取并集；线上与上限工具共用骨架。
纯数字严格查询、文档范围、Narrative 40/Table 30、向量、RRF、rerank、来源水合和数字身份检查保持。
同一 tsquery 同时用于过滤和 ts_rank。未改题目、批准来源、分母、split、阈值或生产收据。

| 真实回归 | 旧严格范围有命中 / 来源严格命中 | 新来源资格 / 线上词法排名 |
|---|---|---|
| `public160-narrative-ashare-600036-2024-1` | true / false | true / 4（预算 40） |
| `public160-diagnostic-ashare-600036-2024-deferred_tax_assets-2024` | true / false | true / 4（预算 40） |

两题共同原文切片 `dc0dc275-b4dc-4863-9210-900940bb0dbc` 未改变。实库探针复现旧失败 2/2，
新过滤召回 2/2、预算内交付 2/2。源资格改动是通用规则，生产候选生成不读取 Gold 题号或正确来源。

## 最终精确结果

| 公开上限切片 | 完整题 / 来源组 | 比率 |
|---|---:|---:|
| Train Narrative | 45/45 | 100.00% |
| Train Table | 25/25 | 100.00% |
| Dev Narrative | 27/27 | 100.00% |
| Dev Table | 15/15 | 100.00% |
| 合计（适用检索题） | 112/112 | 100.00% |

固定公开正例仍为 160；48 条纯结构化题不进入词法上限分母。两项从未命中变为命中，
其余 110 项保持，来源覆盖退步 0。完整检索链另含 Facts/Calc 必需组，使用 203 组分母。

| 最后一轮完整工程检索 | 实际结果 |
|---|---:|
| 请求 / 执行错误 / 通道失败 | 202/202 / 0 / 0 |
| 健康状态 | normal 201，degraded 1，failed 0 |
| 正例完整来源 / 必需来源组 | 160/160 / 203/203 |
| 事实身份和值 / 计算值及单位币种 | 69/69 / 11/11 |
| 负例预期状态 / 无数值答案 | 42/42 / 42/42 |
| 原文片段范围核验 / 污染 | 17406/17406 / 0 |
| p50 / p95 | 4568.0835 ms / 14064.4990 ms |
| 单元 / 定向测试 | 3073/3073 / 76/76；失败、错误、跳过均 0 |
| 静态质量 | Ruff 427 文件检查/格式通过，Mypy 4 文件错误 0 |

最终轮没有并发语料校验，仍使用原工程并发 2、请求预算 45 秒及实际 BGE-M3/Qwen3-Reranker-8B。
七类负例各 6/6 状态匹配、数值答案 0，来源覆盖退步 0。一次重排超时发生于
`public160-narrative-ashare-600519-2024-1`，按既有 RRF 路径显式降级，来源仍完整。
最终 p95 14,064.4990 ms 高于 13,000 ms，不能宣布性能通过；正式协议要求固定 Dev、并发 1、
三轮等条件，本工程回归没有替代该验收。

同候选的并发诊断轮与最终独立轮共 404 个请求分别封存；首轮 p95 17,341.2580 ms、normal 202，
最后轮 normal 201/degraded 1。正文成绩全取最后完整轮，没有逐题拼接；原始两轮均见 rounds.json。
当前充分性仍为 sufficient 48、insufficient 148、ambiguous 6；校准尚未冻结，来源完整不能代替充分性验收。

## 新样本与冻结证据

新增六份已见公开报告中的真实原文片段查询，排除旧 Gold 绑定切片和原引文，
按固定文档/切片顺序选样，并在查询执行前写入 cases.json。新查询 6/6 召回，均为第 1 名；
范围污染 0、预算超额 0。这是未参与本次规则设计的新片段检索回归，
没有新增自然语言财务标注，不证明独立语义泛化。Dev 失败参与了修复，未见 Holdout 必须独立验证。
私有正文、答案及正式候选均未读取或消费。

共享实库校验在两题探针与上限实测前后保持一致，且使用同一只读数据库快照。
候选源码摘要 `182eb460d2157f256f10e76f0aef2deae7aa5f8719068c69b6238ed60a28b435`，
语料清单摘要 `4d28a23b3f1bb0182c4ced5b6d3809aa4e3b9e1e204a55df0f97f993330983d8`；
原生产、Gold 与模型配置保持。用户已有 19 份修改逐字节保持，未纳入本次提交。
实测含原生产采用的未提交摄入源码；196 份执行源码及新增探针分别无损归档，复现实测须使用
执行源码包与原 v4 绑定，单独 checkout 本提交不代表原生产的完整执行状态。

协议采纳收据保持已采纳。全链工程探针旧字段 `protocol_adopted=false` 表示该旧入口未读取采纳包，
不撤销项目已登记的采纳记录，也不能充当正式冻结/验收入口。新 v3 候选过滤必须在正式排序比较前
共同冻结到两个 arm，不能将 v2/v3 的候选差异计作 BM25 排序收益。排名、正式性能、校准及私有验收仍开放。

证据：[两题实库回归](../review/2026-10-12-p3-candidate-union-evidence/real-regression.json)、
[上限及共享校验](../review/2026-10-12-p3-candidate-union-evidence/ceiling.json)、
[完整工程结果](../review/2026-10-12-p3-candidate-union-evidence/summary.json)、
[数值与范围核验](../review/2026-10-12-p3-candidate-union-evidence/analysis.json)、
[两种负载轮次](../review/2026-10-12-p3-candidate-union-evidence/rounds.json)、
[新片段回归](../review/2026-10-12-p3-candidate-union-evidence/new-query-results.json)、
[质量结果](../review/2026-10-12-p3-candidate-union-evidence/quality-final.json)、
[文件摘要](../review/2026-10-12-p3-candidate-union-evidence/files.sha256.json)。

复跑：显式选择 `FINTRACE_P3_PUBLIC_RUNTIME=public-v4-complete-source-20261011`，
配置已授权工程 metadata SSH key；以 v4 binding 和 Task 5 manifest 分别执行
`scripts/p3_candidate_union_probe.py`、`scripts/p3_filter_ceiling.py`；完整工程轮用
`scripts/p3_public_preaccept.py --binding <v4绑定目录> --output <新目录>`。
新样本探针用 `scripts/rag_public_query_regression.py --binding <v4绑定目录> --output <新目录>`。
原始目录拒绝覆盖。仅使用运行中的 CentOS 7；未启动 Ubuntu、未修改 root SSH，也未创建 Windows 账户。
