# P3 公开冻结、排序比较与性能定位（2026-10-12）

本轮完成公开工程实验冻结、Train 参数选择与固定 Dev 配对比较。正式整体验收仍未关闭，默认排序保持 ts_rank。所有耗时均从逐请求原始记录计算，Markdown 显示到 0.001 ms，判断使用未舍入值。

代码摘要 `e10aece3dee63f0838457840761252f578bad3096225166de7821efbc2c37ab4`；评测器摘要 `aecfb0e93e03b77eb3bca485607f48f77a207f7659e004e8e32fe81f1bd371a7`；语料摘要 `4d28a23b3f1bb0182c4ced5b6d3809aa4e3b9e1e204a55df0f97f993330983d8`；模型配置摘要 `9123f127e998031332f6fe3d5b90beafd8ce5848edbb4a1ce4e93b2c97a3a23f`。before/after guard 相等，共享只读快照；私有 Holdout 读取为 0。

## 冻结与参数

正式协议已采纳，但八项正式绑定仍有 8 项未齐；本文件不补签私有隔离或正式揭榜。公开 Dev 已参与来源修复，不声称未见泛化。

| 物理词法空间 | N（含空向量） | 空向量 | 已存位置总数 | 不同词项 | avgdl | k1 | b |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| narrative | 9087 | 3 | 1735160 | 36100 | 190.949708375 | 2.0 | 0.6 |
| table | 63543 | 0 | 2483761 | 72842 | 39.087877500 | 0.6 | 0.25 |

| Train 物理通道调参目标 | 题数 | 胜出参数 Complete | Recall | MRR |
| --- | ---: | ---: | ---: | ---: |
| narrative | 45 | 43/45 | 0.9556 | 0.8747 |
| table | 25 | 25/25 | 1.0000 | 0.9033 |

Train 仅搜索预登记 16/9 组参数，按 Complete→Recall→MRR→原网格顺序选择，参数文件在 Dev 前落盘。TF/dl 来自原生已存 positions，不重新分词；stripped、256 次封顶与位置 16383 信号见原始参考统计。既存表示是否损失原文次数仍为未知。

## Dev 同源排序

| 层级 | ts_rank Complete | BM25 Complete | 胜/负/净胜 | ts_rank Recall | BM25 Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| L1_union70 | 42/42 | 42/42 | 0/0/0 | 1.0000 | 1.0000 |
| L2_rrf100 | 42/42 | 42/42 | 0/0/0 | 1.0000 | 1.0000 |
| L3_rerank10 | 42/42 | 42/42 | 0/0/0 | 1.0000 | 1.0000 |
| L4_delivered8 | 42/42 | 42/42 | 0/0/0 | 1.0000 | 1.0000 |

L1 为两个词法通道并集，只判断覆盖，不用拼接顺序声称融合 MRR。L2 为原 RRF Top-100；L3 为同次真实 rerank Top-10，失败不冒充 RRF 成功；L4 保留实际交付原始名次。纯 Structured 不进入排名分母。

| 排名质量 | ts_rank | BM25 |
| --- | ---: | ---: |
| 单跳 Recall@10（30 题） | 1.0000 | 1.0000 |
| 单跳 MRR@10（30 题） | 0.9222 | 0.9222 |
| Table 单跳 Recall@5（15 题） | 1.0000 | 1.0000 |
| L3 nDCG@8 | 0.9467 | 0.9467 |
| A_SHARE Recall@10（20 题） | 1.0000 | 1.0000 |
| SEC Recall@10（22 题） | 1.0000 | 1.0000 |

ts_rank 完整来源：60/60 题、76/76 组。

bm25 完整来源：60/60 题、76/76 组。

配对置信区间按文档家族/问题家族连通分量执行 10,000 次 bootstrap，种子 20261006；逐层胜负、分组数、95% CI 与描述性 McNemar p 值见 [paired.json](../review/2026-10-12-p3-public-rank-evidence/paired.json)。来源范围核验 9948 个片段，越界 0 个。

## 精确耗时与性能定位

每 arm 顺序单并发，预热 10 条、测量全部 60 条 Dev 正例；固定种子、当前请求预算 300 秒、真实 embedding/rerank，无响应缓存。模型等待纳入计时，评分和来源全集准备另记 scoring_overhead_ms。只有一轮诊断，未达到正式三轮每轮至少 100 条要求。

| 配置 | 失败 | 降级 | 整链 p50 ms | 整链 p95 ms | 最大 ms | p95≤13000 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| ts_rank | 0/60 | 0/60 | 5256.161 | 9248.526 | 15314.262 | 达标 |
| bm25 | 0/60 | 0/60 | 4178.181 | 8327.899 | 15085.938 | 达标 |

| 阶段 | ts_rank 样本数 | p50 ms | p95 ms | BM25 样本数 | p50 ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| document_scope | 60 | 10.846 | 22.535 | 60 | 10.375 | 21.864 |
| embedding_wall | 42 | 285.205 | 388.948 | 42 | 278.468 | 849.028 |
| fanout_wall | 42 | 898.969 | 4399.215 | 42 | 743.425 | 1543.573 |
| hydrate_ranking_wall | 42 | 103.414 | 464.865 | 42 | 77.205 | 278.473 |
| hydrate_structured_wall | 60 | 0.015 | 1682.105 | 60 | 0.007 | 1792.441 |
| lexical_wall_narrative | 42 | 249.926 | 3087.168 | 42 | 282.795 | 1274.682 |
| lexical_wall_table | 42 | 722.386 | 4384.630 | 42 | 515.560 | 1460.721 |
| original_context | 60 | 7.448 | 441.464 | 60 | 2.381 | 26.901 |
| rerank_wall | 42 | 4127.664 | 7673.677 | 42 | 3763.617 | 6898.289 |
| retrieval_chain | 42 | 5654.054 | 9193.261 | 42 | 4810.644 | 8627.703 |
| structured_probe | 60 | 0.336 | 41.292 | 60 | 0.309 | 20.267 |
| vector_sql_wall_narrative | 42 | 321.363 | 873.203 | 42 | 270.243 | 676.294 |
| vector_sql_wall_table | 42 | 402.327 | 2401.846 | 42 | 320.799 | 705.087 |

| 50 ms 词法门 | ts_rank p95 ms | BM25 p95 ms |
| --- | ---: | ---: |
| narrative | 3087.168（未达标） | 1274.682（未达标） |
| table | 4384.630（未达标） | 1460.721（未达标） |

整链 p95 比值 BM25/ts_rank = 0.900456892；仅是一轮诊断的观测值，不能替代三轮的 ≤1.2 晋级门。

本轮原件在运行前校验并预加载为 bytes，计时包含原文解析和来源装载，不包含线上从 ingest_jobs 回读原件大字段的网络耗时；它是固定公开重放环境的诊断，不能宣称生产 HTTP 延迟验收。

| 配置 | 最慢请求 | 整链 ms | 状态 |
| --- | --- | ---: | --- |
| ts_rank | public160-diagnostic-ashare-600519-legacy-079 | 15314.262 | executed |
| ts_rank | public160-diagnostic-jpm-2025-cfo_operating-2025-12-31 | 10305.850 | executed |
| ts_rank | public160-table_single_hop-ashare-600519-legacy-077 | 9249.391 | executed |
| ts_rank | public160-table_single_hop-ashare-600036-2024-total_liabilities-2024 | 9248.526 | executed |
| ts_rank | public160-diagnostic-ashare-600036-2024-deposits-2024 | 9073.164 | executed |
| bm25 | public160-diagnostic-meta-2024-additional_paid_in_capital-2024-12-31 | 15085.938 | executed |
| bm25 | public160-narrative-ashare-002594-2024-1 | 14238.290 | executed |
| bm25 | public160-table_single_hop-msft-2025-inventories-2025-06-30 | 8639.485 | executed |
| bm25 | public160-diagnostic-msft-2025-accounts_payable-2025-06-30 | 8327.899 | executed |
| bm25 | public160-diagnostic-ashare-002594-2024-deferred_tax_assets-2024 | 8007.484 | executed |

各阶段仅统计实际执行该阶段的请求，表中保留其样本数。并发通道与嵌套阶段重叠，不能将这些 p95 相加作为总耗时。超时、失败及降级没有从整体分母排除。最慢五条请求的具体阶段耗时保存在 summary.json；原始逐请求 spans 全量归档。

## SQL 计划定位（独立只读诊断）

选择本轮每个物理空间最慢的实际词法题，分别运行原生产 SQL 和只计算一次 tsquery 的 MATERIALIZED CTE，对照各执行三次并保留 EXPLAIN ANALYZE/BUFFERS。以下为 SQL 单调用中位数，不代替上面的整链或通道 p95。

| 计划模式 | 空间 | 原 SQL 中位数 ms | query_once 中位数 ms | 候选/文本/分值/顺序 |
| --- | --- | ---: | ---: | --- |
| 默认直接查询 | narrative | 37.007 | 333.826 | 精确相等 |
| 默认直接查询 | table | 53.549 | 224.860 | 精确相等 |
| 强制通用预备计划 | narrative | 1172.705 | 173.083 | 精确相等 |
| 强制通用预备计划 | table | 2672.559 | 202.612 | 精确相等 |

再使用实际 SQLAlchemy/asyncpg 驱动和原生产 ORM 在 auto 模式下重复八次，记录预备语句的 custom/generic 计数：

| 空间 | 第 1～8 次原 SQL ms |
| --- | --- |
| narrative | 3770.930 / 36.012 / 46.135 / 31.633 / 26.970 / 1090.114 / 1099.124 / 1816.634 |
| table | 57.266 / 46.744 / 58.760 / 70.837 / 51.945 / 3205.626 / 3580.203 / 2950.833 |

同一生产驱动、ORM 和实际问句复现：前五次 custom，第六次起 generic，结果八次精确相等。

| 空间 | 第 2～5 次中位数 ms | 第 6～8 次中位数 ms | 末次 custom/generic 计数 |
| --- | ---: | ---: | --- |
| narrative | 33.822 | 1099.124 | 5/3 |
| table | 55.353 | 3205.626 | 5/3 |

默认直接查询与通用计划的结果精确一致，但耗时显著不同；query_once 在默认直接查询中更慢，不能仅据通用计划对照将其作为全面优化发布。计划选择敏感性已在实际驱动中复现，它不能倒签已关闭会话的计划类型。下一步应在词法路径验证限定自定义计划或单次 query 计算方案，保持候选、排序、分值和来源不变，另跑完整质量及三轮性能。模型 rerank、向量 SQL 的耗时另由阶段表量化。

## 当前裁决与剩余门

BM25 L1 净胜 0（门≥3），L2 净胜 0（门≥1），L4 净胜 0（门≥0）。本轮仅为公开工程证据，不作正式晋级；默认 ts_rank 保持。

正式三轮性能、路径校准、P2 810 项兼容、剩余公开负例独立语义复核、私有生产绑定及隔离/密封仍未关闭。

质量门：聚焦来源/词法/指标测试 80 项通过；全局 Ruff 与 433 文件格式检查通过，新增五个脚本 Mypy 通过，工具阶段本地提交 c133159 的完整单元测试钩子通过。原 19 个受保护文件中 18 个字节未变；复核索引由并行提交 673050d 新增宿主隔离记录，本轮保持其已提交内容，未混入本轮提交。实际执行源码摘要重新核验一致。

首轮在第一条 Dev 评分中因非注册来源干扰项触发适配异常而中止，未获 after guard，不计入有效结果。已使用实际原始交付加回归测试修复，非注册项在原始名次记零；首轮及 10 条预热保留在 invalid-v1 归档，最终使用新版本完整重跑。

## 证据与复跑

[完整结果](../review/2026-10-12-p3-public-rank-evidence/summary.json)、[冻结登记](../review/2026-10-12-p3-public-rank-evidence/registration.json)、[Train 参数](../review/2026-10-12-p3-public-rank-evidence/train-selected-parameters.json)、[原始运行归档清单](../review/2026-10-12-p3-public-rank-evidence/raw-index.json)、[实际执行源码](../review/2026-10-12-p3-public-rank-evidence/executed-source-index.json)、[公开输入](../review/2026-10-12-p3-public-rank-evidence/public-inputs-index.json)、[质量门](../review/2026-10-12-p3-public-rank-evidence/quality-index.json)。语料清单及完整 chunk 快照沿用 [Task 5 原始包](../review/2026-10-12-p3-corpus-manifest-evidence/files.sha256.json)。归档逐字复原校验后登记 SHA256。

```powershell
$env:FINTRACE_P3_PUBLIC_RUNTIME='public-v4-complete-source-20261011'
$env:FINTRACE_P3_PUBLIC_METADATA_SSH_KEY='C:/Users/wyh30/.ssh/fintrace_vm'
& backend/var/p3-public-coverage-v1/venv/Scripts/python.exe scripts/p3_public_rank_experiment.py --manifest backend/var/p3-phase-a-task567-v1/manifest-v5/manifest.json --binding backend/var/p3-public-rebuild-v4/binding --output backend/var/p3-public-rank-new-version
```

沿用已在本机配置的公开只读和真实模型凭据；不能在工程隔离后继续复制负责人 root 密钥，该示例是本轮实际工程身份未完成隔离的复现记录。不要启动 Ubuntu 或变更当前 CentOS 语料。输出目录必须是新版本。
