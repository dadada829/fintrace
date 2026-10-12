# P3 Phase A Task 5：公开语料清单

Task 5 已完成真实公开 v4 语料清单、严格 schema 和逐切片快照。
使用已运行的 CentOS 7 只读数据库；未重新摄入、修改生产收据或读取 Holdout。

| 实际冻结项 | 数量 |
|---|---:|
| 报告 / 数据表清单 | 24 / 13 |
| 页面 / 原块 / 表格 | 3,431 / 61,209 / 6,947 |
| 原格 | 1,300,169 |
| 切片 / 对应向量 | 72,630 / 72,630 |
| 实体 / 指标字典 | 24 / 83 |
| 已提交事实 / 事实缺口 | 2,670 / 12,012 |
| XBRL facts / concept map | 0 / 0，按实际空表登记 |
| 切片快照字节 / 无损 ZIP 包 | 50,894,927 / 12 |
| Task 5 定向测试 | 6 通过；失败、错误、跳过均为 0 |

语料规范化摘要 `4d28a23b3f1bb0182c4ced5b6d3809aa4e3b9e1e204a55df0f97f993330983d8`。
原生产语料摘要及七项输入文件绑定单独保存；ranker 参数与时间戳不混入语料摘要。
每条切片记录实际 ID、来源和定位、text 摘要、FTS 向量摘要及整行摘要。
FTS generated 表达式、GIN、函数源码、词典配置、PostgreSQL/扩展版本、实际容器镜像
及卷挂载均入清单；向量模型为实际配置模型。统计参考范围明确为公开 Train/Dev，
尚未生成 BM25 的参考统计。

[严格 schema](../evaluation/p3/corpus-manifest-v1.schema.json)与[实际清单](../review/2026-10-12-p3-corpus-manifest-evidence/manifest.json)
可核验；[归档索引](../review/2026-10-12-p3-corpus-manifest-evidence/chunks-index.json)
记录原字节分段、摘要与偏移，全部逐字节重组通过。

复跑入口：`scripts/p3_build_corpus_manifest.py --binding <公开生产绑定目录> --environment <实际容器证据> --output <新目录>`。
必须显式选择 `FINTRACE_P3_PUBLIC_RUNTIME=public-v4-complete-source-20261011`。
不接受开发库或私有库回落；权限 sidecar 在读取 Gold 正文前检查。
本项完成不等于 Shared Guard、Ceiling 或正式 P3 验收通过。
