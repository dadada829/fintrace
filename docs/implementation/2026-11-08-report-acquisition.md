# ADR-0072：官方年报获取实施

日期：2026-11-08。用户已采纳修订版 4，决策为 **Accepted**。本记录区分代码、工程检查和真实来源验收；**G1 获取链、G2 消费衔接均未关闭**。

## 当前实现

| 工作包 | 本次落地 | 尚未满足的退出条件 |
|---|---|---|
| WP01 | 冻结来源/容量契约、沪深北开发主体与独立预留名册；实际发现三家 FY2024 全文公告 | 自动化使用规则与生产来源资格、完整主体目录、解析容量测量仍开放 |
| WP02 | 获取三表、固定五步计划、创建幂等与时点冻结、P4 配置路由、P6 调用及审计同事务登记、P1 持久 `parse_only` 与原子交接 | 实际领域动作、两套真实 stdio MCP 同时装配、生产启动接线及完整暂停/确认/恢复尚未接齐；工作包未关闭 |
| WP03 | 有界官方元数据适配器和可复用发现命令；两个业务工具的本地 schema/政策已登记 | MCP 服务端、跨恢复 HTTP 账目/共享来源限速、下载器及完整原件回执未实现 |
| WP04 | 原件绑定与访问发布字段已迁移；已有文档复用不制造空摄取作业 | 正文主体/财年/全文身份核对、发布与产品访问接线尚未实现 |
| WP05 | 工程定向检查有证据 | 尚无本候选实际下载原件，未开始独立 G1/G2 测量 |

主要代码：`backend/app/acquisition/`、`backend/app/db/models/acquisition.py`、`backend/app/ingest/jobs.py`、`backend/app/runs/worker.py`。迁移顺序为 `20261108_2000_ingest_policy` → `20261108_2100_acquisition`；仅在测试库与随机测试 schema 执行，未做生产迁移。

### P1 处理与交接

- 处理策略和 `supersedes_id` 存于 IngestJob，所有共享 worker 按任务策略执行。获取的 `parse_only` 禁止向量化，不自动登记事实或索引；历史上传默认行为保留。
- P1 提供 session 级登记入口。获取关联、摄取作业和对应事件共享提交/回滚；SAVEPOINT 处理活动文件去重，不回滚外层事务。
- 恢复先读持久作业关联，不需要重新从同哈希历史中猜作业，也不要求仍有暂存字节。失败后显式登记后继尝试，历史关联保留。
- 已有同哈希文档直接登记复用及 doc_id，不制造新 Job；来源绑定仍为 `bytes_verified`，不得据此授予访问资格或冒称内容核对完成。

### 执行配置与治理

获取使用 `report_acquisition` + `acquisition-v1`；计划由服务端固定生成，公开 `/runs` 创建契约未放开任意获取计划。获取意图不占用 P5 的非空文档目标。

worker 以局部变量选定整套注册表与执行器，执行、恢复使用同一选择；未装配获取配置的 worker 不领取获取任务。现有报告导出的注册表保持独立。获取动作指纹包含工具政策、来源配置和审计链，既有治理动作的默认指纹保持兼容。

`search_reports`、`get_report_metadata` 是两项获取业务工具；`get_tool_receipt` 是沿用的 P6 对账协议。当前 Runtime 可同事务登记获取任务及真实治理记录，但其产品装配需要实现领域动作并提供独立 MCP pool。测试用动作与传输替身只在测试文件内；未作为产品回退路径。

## 来源与样本

冻结文件见 [名册](2026-11-08-acquisition-evidence/roster-v1.json)、[来源配置](2026-11-08-acquisition-evidence/source-policy-v1.json)、[来源核对](2026-11-08-acquisition-evidence/source-review-v1.md)。

| 范围 | 开发公司 | 真实发现的 FY2024 全文公告 ID |
|---|---|---|
| 沪 | 600519 贵州茅台 | 1222993920 |
| 深 | 000001 平安银行 | 1222806505 |
| 北 | 835185 贝特瑞 | 1223104318 |

新发现命令已对三家公司各实际执行 2 次官方 HTTP 请求，选择与已保存原始元数据一致。原响应按内容摘要保存在 `backend/var/acquisition-20261108/live-discovery-*-v1/`；三家各两份公开开发快照进入 `backend/tests/fixtures/acquisition/`。本轮没有下载 PDF。

贝特瑞同一 orgId 同时出现旧代码 835185 与新代码 920185；适配器按实际公告代码筛选，不用当前 `delisted` 推断历史身份失效。披露日期不冒称具有日内时间精度，检索不完整不返回“已确定最新/未找到”。

601919、002353、832885 仅列独立预留，尚未下载、标注或测量；正式独立资格仍需完成历史曝光核对。开发成功不计为这三家的独立通过。生产来源资格、全市场覆盖与本项目容量上限的实测仍有缺口。

## 检查与证据

按实际修改定向运行，没有默认运行全量后端检查。重复用例不累计成新增验收数量。

| 证据 | 实际结果与范围 |
|---|---|
| [unit-v2.xml](2026-11-08-acquisition-evidence/unit-v2.xml) | 49 passed：12 项获取契约及原事实/索引/上传契约、迁移纪律 |
| [ingest-integration-v2.xml](2026-11-08-acquisition-evidence/ingest-integration-v2.xml) | 7 passed、31 skipped；6 项新 P1 策略/事务检查及原文案兼容回归。跳过不计通过 |
| [affected-integration-v3.xml](2026-11-08-acquisition-evidence/affected-integration-v3.xml) | 32 passed：在两个显式新测试库补齐此前 31 项上传事实/索引检查，另补迁移回退保护 |
| [persistence-v4.xml](2026-11-08-acquisition-evidence/persistence-v4.xml) | 7 passed、1 failed；创建/并发/回滚/交接/路由通过，迁移测试的命名上下文待修 |
| [affected-p4-v5.xml](2026-11-08-acquisition-evidence/affected-p4-v5.xml) | 10 passed：修正迁移测试上下文后通过；补交接恢复、P4 创建/领取/收敛、真实报告导出及 P5 多工具共享账目 |
| [runtime-v6.xml](2026-11-08-acquisition-evidence/runtime-v6.xml) | 3 passed：获取 Runtime 的 P6 登记/执行、同名动作并发路由、既有报告真实导出回归 |
| [handoff-v7.xml](2026-11-08-acquisition-evidence/handoff-v7.xml) | 2 passed：同元数据的后续观察可重放绑定；失败交接显式转为已有文档复用且保留历史 |
| [unit-wiring-v3.xml](2026-11-08-acquisition-evidence/unit-wiring-v3.xml) | 5 passed：新增迁移后的文件纪律及独立 worker 启动兼容；最终定向 Ruff/格式检查通过，mypy 检查的 13 个源码文件无错误 |
| [full-migration-v2.json](2026-11-08-acquisition-evidence/full-migration-v2.json) | 两个本任务新库已升级至当前 head，三张获取表可见 |
| [check-resource-cleanup-v1.json](2026-11-08-acquisition-evidence/check-resource-cleanup-v1.json) | 仅回收本任务登记的两个库及两个低权限角色 |

新增获取持久化文件的 **11 个不同用例**均已在上述最终补测中通过。获取 Runtime 的传输和后续动作使用明确隔离的替身，证明事务及执行路由，不证明两个真实 MCP 服务共存、官方原件获取或 G1/G2 达标。原报告导出回归使用其真实 stdio/SQLite 链。

保留早期失败：`ingest-integration-v1.xml` 的错误文案兼容断言已修复；`persistence-v1.xml` 的 fixture 别名错误已修复；随后一次持久化检查在失败并发任务的 teardown 等待中被中断，未生成完整 XML，不计结果。`persistence-replay-v3.xml` 暴露的 P4 数据库运行类型约束已补迁移。未把历史失败或跳过删除为“全绿”。

## 接续顺序

先完成 WP02/WP03 的领域动作、真实 MCP 服务端与 API/worker 装配，使发现结果能够持久交给候选选择；再接统一 HTTP 账目、限速及有界下载，随后完成 P1 结果回读、正文身份核对和创建者访问发布。冻结候选后再消费预留独立原件；G1、G2 分开给出结论，不改动 P3/P5 的既有质量门。
