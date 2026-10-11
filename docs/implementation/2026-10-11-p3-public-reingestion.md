# P3 新版公开报告真实重摄入

24 份已见公开原件已由冻结的当前生产代码重新解析、抽取及入库，全部 `store.created=true`，摄入命令退出 0。目标为 CentOS `192.168.100.128:15432/fintrace_eval_20261011_v2`，Train 14 / Dev 10；本阶段尚未执行向量复用、新绑定或新版检索。P3 正式验收仍开放。

| 实际业务表 | 行数 |
|---|---:|
| documents / entities | 24 / 24 |
| pages / blocks | 3,431 / 61,209 |
| tables / table_cells | 6,947 / 1,300,169 |
| chunks / chunk_embeddings | 67,842 / 0 |
| facts / fact_gaps | 2,670 / 12,012 |
| metric_dict / xbrl_facts / concept_map | 83 / 0 / 0 |

原件摘要、页/块/表/格/切片计数与旧生产逐份一致。事实从旧库 2,691 降至 2,670，差异仅在 Meta 2024：旧库 106 / 新库 85。独立只读回查确认少的 21 条均为 `currency=NULL`，其余完整事实无新增或改值；当前写入门拒绝缺币种候选，与读侧口径规则对齐，记录 7 个去重后的 `口径不全：缺 currency` 缺口。三年候选可以合并为同一源行的缺口，21 条事实与 7 行缺口不要求一一相等。该差异不是解析丢页，原 L1 与切片数量保持；不把 `no_data` 当作独立财务验证通过。

生产配方 `d58cf428d1fce942b4eb80a6a281424b6954459799661f41125f9d7316e8e084` 在运行前冻结、全部报告处理后再次校验；实际工作树源码及 19 个迁移文件字节另行归档，包含用户尚未提交的实际生产依赖。运行中未改生产源码；旧评测库、原 Gold/历史结果、13 个用户既有路径保持，不启动 VM、不修改 root SSH、不读取私有正文。

摄入后完整 13 表指纹为 `d82f4636a6e40ed9a6fa7733c96bd371bf94194bf2f757eea64537a8d58ab6a2`，此时向量为 0，后续补向量将形成新的语料指纹。原库受保护，新的空库预检与实际解析不再允许“跳过全部报告却改签新版生产者”。

证据：[最终摘要](./2026-10-11-p3-public-reingestion-evidence/summary.json)、[真实摄入收据](./2026-10-11-p3-public-reingestion-evidence/ingestion.json)、[完整表指纹](./2026-10-11-p3-public-reingestion-evidence/corpus-before-embedding.json)、[Meta 逐事实差异](./2026-10-11-p3-public-reingestion-evidence/meta-currency-delta.json)、[逐报告原始收据及日志](./2026-10-11-p3-public-reingestion-evidence/raw-ingestion.zip)、[实际生产源码](./2026-10-11-p3-public-reingestion-evidence/executed-production-source.zip)、[文件摘要](./2026-10-11-p3-public-reingestion-evidence/files.sha256.json)。

下一阶段只复用旧公开库中同原件、逐字同输入、同模型与协议的真实向量，独立回读核验所有映射；其余调用实际模型。新绑定继续保留 160 分母及来源缺口，再执行当前候选 160+42。
