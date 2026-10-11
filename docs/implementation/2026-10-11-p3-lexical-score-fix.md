# P3 真实异步词法命中的 score 列映射修复

新版公开语料的首轮 202 请求全部执行，但 3 个非空词法通道因 `row.score` 触发 `AttributeError` 降级。根因已修复：使用带 Float 类型和 score 标签的 SQLAlchemy 表达式登记结果列，异步 ORM 可以读取实际分数。修复前 5 条回归失败，修复后 37 条定向、2,896 当前工作树单元通过；37 条中含 2 条真实异步数据库回归。新版全 202 复测待执行，正式 P3 仍开放。

裸 `text("ts_rank(...) AS score")` 生成的 SQL 有分数，却没有把 score 登记进 ORM 结果列；真实 AsyncSession 只导出 chunk_id/text，因此一旦词法有命中就读取失败。旧集成测试使用同步 connection 适配器，能直接获得驱动返回的 score，未覆盖异步 ORM 投影；现新增 narrative/table 两类真实非空异步命中测试，并校验文档及证据空间过滤。

三个分支（正文、数字、组合）的修复前后编译 SQL 逐字相同；tsquery 绑定、AND 规则、排序和词法 v1 均保持，仅补齐结果元数据。实际失败公开问句复测：narrative 返回 1 个命中且列名为 chunk_id/text/score，table 无命中正常返回 0。测试只在已授权开发目标使用事务内 TEMP chunks 遮蔽共享表，整体回滚；后测临时 chunks 关系 0，共享业务表未写入。

| 最终质量门 | 实际结果 |
|---|---|
| 修复前因果回归 | 5 failed：3 列元数据 + 2 真实 AsyncSession |
| 定向 | 37 passed，失败/错误/跳过 0；含 2 integration |
| 当前工作树单元 | 2,896 passed；失败/错误/跳过 0，108 integration 排除 |
| 静态 | Ruff、401 文件格式、251 源文件 mypy 通过 |
| 原生产配方与当前候选差异 | 仅 backend/app/rag/lexical.py；属于既有守卫允许的检索层变更 |

初轮真实成绩为来源组 87/203、完整来源题 65/160、意图/路由 160/160、负例无数值 42/42、期望状态 36/42；199 normal / 3 degraded。该轮及三条错误诊断全部保留在[初轮证据](./2026-10-11-p3-public-v2-preaccept-evidence/initial-degraded/summary.json)，不作为修复后最终成绩。调用文件路径错误导致的一次未收集测试，以及首次命令排除 integration 的输出也保存于原始质量门；最终采用 5 条真实失败和 37/2,896 的通过结果。

语料保持 `6a394c0d112ddbbb1cf6eeb1e90d9b1f71c05b210d98156caffbbf82bda4661f`；原生产收据 d58cf428 不改签。检索层修复不改变已生产页/表/事实或向量，后续候选按既有守卫明确登记此差异。13 个用户既有路径保持且不收入提交，未启动 VM、不改 SSH 或私有权限、不读取 Holdout 正文。

证据：[最终摘要](./2026-10-11-p3-lexical-score-fix-evidence/summary.json)、[原三条通道失败](./2026-10-11-p3-lexical-score-fix-evidence/initial-channel-failures.json)、[SQL 逐字不变](./2026-10-11-p3-lexical-score-fix-evidence/sql-shape-proof.json)、[失败问句后测](./2026-10-11-p3-lexical-score-fix-evidence/public-query-after.json)、[临时关系清理](./2026-10-11-p3-lexical-score-fix-evidence/development-temp-proof.json)、[原始质量门](./2026-10-11-p3-lexical-score-fix-evidence/raw-quality.zip)、[实际源码](./2026-10-11-p3-lexical-score-fix-evidence/executed-source.zip)、[文件摘要](./2026-10-11-p3-lexical-score-fix-evidence/files.sha256.json)。
