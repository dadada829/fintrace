# ADR-0072：官方年报获取实施

日期：2026-11-08。用户已采纳修订版 4，决策为 **Accepted**。本记录区分代码、工程检查和真实来源验收；**G1 获取链、G2 消费衔接均未关闭**。

## 当前实现

| 工作包 | 本次落地 | 尚未满足的退出条件 |
|---|---|---|
| WP01 | 冻结来源/容量契约、沪深北开发主体与独立预留名册；实际发现三家 FY2024 全文公告 | 自动化使用规则与生产来源资格、完整主体目录、解析容量测量仍开放 |
| WP02 | 获取三表、固定五步计划、创建幂等与时点冻结、P4 配置路由、P6 调用及审计同事务登记、P1 持久 `parse_only` 与原子交接 | 实际领域动作、两套真实 stdio MCP 同时装配、生产启动接线及完整暂停/确认/恢复尚未接齐；工作包未关闭 |
| WP03 | 真实 stdio 两项业务工具及 P6 回执查询、单机跨进程 HTTP 账目/共享限速、有界内部下载与内容寻址暂存；沪深北三家开发原件取得并原身份重放 | 尚未由完整 P4 获取计划驱动下载与 P1；生产来源资格、暂停/确认后的全链恢复仍开放 |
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

`search_reports`、`get_report_metadata` 是两项获取业务工具；`get_tool_receipt` 是沿用的 P6 对账协议。真实获取服务见 `app/mcp/acquisition_server.py`；Runtime 的产品装配仍需领域动作与独立 MCP pool 接线。测试用动作与传输替身只在测试文件内；未作为产品回退路径。

发现输入新增服务端 `acquisition_id`，作为来源 HTTP 账目的任务身份，避免不同创建者复用相同 request_id 时串账。Schema 与工具政策摘要随之变化；不改写旧任务的冻结计划或既有指纹。

### 真实来源请求与下载

`SourceStore` 使用显式初始化的单机 SQLite 来源账目；打开进程不自动创建空库。元数据与附件共享任务额度、跨进程文件锁和请求间隔，网络期间不持数据库事务。当前实现不支持多主机各自持账目的总限速；部署必须共用同一主机和来源根目录。

发送前持久登记请求；完整响应持久保存实际字节、摘要、状态、对端地址和 TLS 版本后可重放。中断请求保留已观察字节和未确认状态，不盲重发、不计为零消耗。MCP 调用同样先登记身份；开始但无完整回执的调用继续按 unknown 处理。

下载边界统一限定官方 HTTPS 主机、443 端口和附件路径，解析公网地址后连接该 IP，由原官方 hostname 校验 TLS；不使用环境代理、不跟随重定向或自动重试。实际官方请求回执保存了连接观察；网络限制通过防御代码审查确认，未开展攻击或漏洞复现。

暂存按实际接收字节执行单文件/元数据及总量上限，完成后原子转为内容寻址证据。`get_report_metadata` 回读原始官方响应，不另发网络请求。保留期清理由显式 `--cleanup-expired` 在同一传输锁下执行；只清字节，不清账目或补充额度。后台清理、P4 暂停/取消与清理归属的产品装配尚未完成。

## 来源与样本

冻结文件见 [名册](2026-11-08-acquisition-evidence/roster-v1.json)、[来源配置](2026-11-08-acquisition-evidence/source-policy-v1.json)、[来源核对](2026-11-08-acquisition-evidence/source-review-v1.md)。

| 范围 | 开发公司 | 真实发现的 FY2024 全文公告 ID |
|---|---|---|
| 沪 | 600519 贵州茅台 | 1222993920 |
| 深 | 000001 平安银行 | 1222806505 |
| 北 | 835185 贝特瑞 | 1223104318 |

前期发现命令对三家公司各执行 2 次官方 HTTP 请求，原响应保存在 `backend/var/acquisition-20261108/live-discovery-*-v1/`；三家各两份公开开发快照进入 `backend/tests/fixtures/acquisition/`。接续实现已用真实 MCP 与内部下载器重新取得这三家的原件：

| 开发公司 | PDF 字节数 | PDF 页数 | 本次共享账目的 HTTP 请求 |
|---|---:|---:|---:|
| 600519 贵州茅台 | 3,626,217 | 143 | 3 |
| 000001 平安银行 | 1,945,169 | 296 | 3 |
| 835185 贝特瑞 | 2,846,643 | 226 | 3 |

本次合计 **9 次 HTTP 请求、8,431,797 字节**（含元数据），未确认请求为 **0**。三份 PDF 均可由现有 PDF 库打开，前三页可见 2024 与年度报告标题；这只是结构及封面观察，**不是 P1 完整解析、正文主体核对或访问发布**。原件仅存于 `backend/var/acquisition-20261108/source-v1/`，不提交原件。证据见 [source-live-v1.json](2026-11-08-acquisition-evidence/source-live-v1.json)。

同冻结身份重启 MCP 和下载进程后重放三家，下载回执均相同，总请求仍为 **9**，新增 HTTP 为 **0**；见 [重放记录](2026-11-08-acquisition-evidence/source-live-replay-v1.json)。这些是已曝光开发样本，不能计入独立 G1/G2。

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
| [source-unit-v2.xml](2026-11-08-acquisition-evidence/source-unit-v2.xml) | 27 passed：共享配额/限速、中断字节与 unknown、容量/保留期、真实获取 stdio 与报告导出共存/重启；包含原 12 项获取契约及 5 项报告 stdio 回归 |
| [source-persistence-v2.xml](2026-11-08-acquisition-evidence/source-persistence-v2.xml) | 12 passed：获取持久化及 Runtime 定向回归；新增不同创建者相同 request_id 的独立来源任务身份检查 |
| [source-quality-v1.json](2026-11-08-acquisition-evidence/source-quality-v1.json) | 本次定向 Ruff/格式、mypy 与依赖锁检查结果；只增 httpcore 直接依赖，未升级已锁定版本 |
| [source-resource-cleanup-v1.json](2026-11-08-acquisition-evidence/source-resource-cleanup-v1.json) | 回收本次登记的一个临时测试库，未改生产库 |

新增获取持久化文件的 **11 个不同用例**均已在上述最终补测中通过。获取 Runtime 的传输和后续动作使用明确隔离的替身，证明事务及执行路由，不证明两个真实 MCP 服务共存、官方原件获取或 G1/G2 达标。原报告导出回归使用其真实 stdio/SQLite 链。

保留早期失败：`ingest-integration-v1.xml` 的错误文案兼容断言已修复；`persistence-v1.xml` 的 fixture 别名错误已修复；随后一次持久化检查在失败并发任务的 teardown 等待中被中断，未生成完整 XML，不计结果。`persistence-replay-v3.xml` 暴露的 P4 数据库运行类型约束已补迁移。未把历史失败或跳过删除为“全绿”。

本次 [source-persistence-v1.xml.gz](2026-11-08-acquisition-evidence/source-persistence-v1.xml.gz) 为 **12 项环境 setup error**：新测试库未先安装完整迁移依赖，缺少 jiebacfg 与 FTS 函数，未进入测试逻辑。只在该测试库补齐至 head 后，原 12 项在 v2 全部通过；v1 原始记录保留。`source-unit-v1.xml` 为前期 22 项子集通过，不累计为新增验收数量。

## 接续顺序

继续实现 WP02/WP03 的真实领域动作及 API/worker 装配：P6 发现结果持久交给候选选择，下载动作以原 P4 指纹回读来源账目，完成后原子交给 P1。随后完成 P1 结果回读、正文身份核对和创建者访问发布。冻结完整候选后再消费预留独立原件；G1、G2 分开给出结论，不改动 P3/P5 的既有质量门。
