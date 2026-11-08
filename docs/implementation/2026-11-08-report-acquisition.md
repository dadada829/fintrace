# ADR-0072：官方年报获取实施

日期：2026-11-08。用户已采纳修订版 4，决策为 **Accepted**。本记录区分代码、工程检查和真实来源验收；**G1 获取链、G2 消费衔接均未关闭**。

## 当前实现

| 工作包 | 本次落地 | 尚未满足的退出条件 |
|---|---|---|
| WP01 | 冻结来源/容量契约、沪深北开发主体与独立预留名册；实际发现三家 FY2024 全文公告 | 自动化使用规则与生产来源资格、完整主体目录、解析容量测量仍开放 |
| WP02 | 获取三表、固定五步领域动作、P6 持久结果消费、真实 Runtime 装配、P1 原子交接与等待恢复 | 生产启动/API 接线及完整暂停/确认/恢复尚未接齐；工作包未关闭 |
| WP03 | 真实 stdio 两项业务工具及 P6 回执查询、共享 HTTP 账目与有界下载；P4 实际驱动公牛年报获取和完整 P1，原回执恢复不重复下载 | 生产来源资格、暂停/确认后的产品全链恢复仍开放 |
| WP04 | 从持久 P1 核对主体/财年/全文，绑定与步骤同事务发布，按创建者增加产品文档资格；真实产品列表/处理状态回查通过 | 获取 API 与正式 app 装配、来源停用后的未来消费接线尚未完成 |
| WP05 | 72 个不同定向检查通过；新开发公司完成真实获取及现有问答入口测量 | 实际数字问题返回主体歧义，未给出数字；未开始独立 G1/G2 测量 |

主要代码：`backend/app/acquisition/`、`backend/app/db/models/acquisition.py`、`backend/app/ingest/jobs.py`、`backend/app/runs/worker.py`。迁移顺序为 `20261108_2000_ingest_policy` → `20261108_2100_acquisition`；仅在测试库与随机测试 schema 执行，未做生产迁移。

### P1 处理与交接

- 处理策略和 `supersedes_id` 存于 IngestJob，所有共享 worker 按任务策略执行。获取的 `parse_only` 禁止向量化，不自动登记事实或索引；历史上传默认行为保留。
- P1 提供 session 级登记入口。获取关联、摄取作业和对应事件共享提交/回滚；SAVEPOINT 处理活动文件去重，不回滚外层事务。
- 恢复先读持久作业关联，不需要重新从同哈希历史中猜作业，也不要求仍有暂存字节。失败后显式登记后继尝试，历史关联保留。
- 已有同哈希文档直接登记复用及 doc_id，不制造新 Job；来源绑定仍为 `bytes_verified`，不得据此授予访问资格或冒称内容核对完成。

### 执行配置与治理

获取使用 `report_acquisition` + `acquisition-v1`；计划由服务端固定生成，公开 `/runs` 创建契约未放开任意获取计划。获取意图不占用 P5 的非空文档目标。

worker 以局部变量选定整套注册表与执行器，执行、恢复使用同一选择；未装配获取配置的 worker 不领取获取任务。现有报告导出的注册表保持独立。获取动作指纹包含工具政策、来源配置和审计链，既有治理动作的默认指纹保持兼容。

`search_reports`、`get_report_metadata` 是两项获取业务工具；`get_tool_receipt` 是沿用的 P6 对账协议。真实获取服务见 `app/mcp/acquisition_server.py`；`AcquisitionRuntime.from_source` 已装配独立真实 MCP pool 和领域动作，正式 app/API 启动接线仍开放。测试用动作与传输替身只在测试文件内；未作为产品回退路径。

领域动作见 `actions.py`。选择消费 P6 内联结果或受管产物；下载先登记 P4 发送意图，再交给共享来源请求器，完成绑定与预算结算同事务提交。已有发送意图只查原来源完整回执，缺失时保留 unknown 和消耗。内部 HTTP 在 P4 的 tokens/tool_calls 为 0，实际 HTTP/字节另按来源账目记录，不冒称 MCP 调用。取消后已完成的下载只结算，不提前绑定或授权。等待 P1 或确认时释放租约；待确认任务不由 scanner 反复领取。

正文核对见 `verification.py`，使用持久 blocks/tables 和原件摘要。身份取自封面或明确标题的公司信息章节；无数值的股票简况表即使被 P1 转为正文，仍可通过其明确表头、唯一交易所/代码行定位，不接受其他章节中的公司提及。合格后同事务写入 `content_verified`、创建者访问资格和最后步骤成功；报告身份通过不代表表格质量、事实生产或索引验收通过。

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

### 新用户场景：公牛集团 603195，FY2024

用户要求选未登记年报模拟真实提问。本次获取问题为：“帮我找公牛集团（603195）2024年的官方年报全文，我想接着问它的营收和利润。”获取要求由探针明确映射为结构化请求，**未实现或测量自然语言获取入口**。现有问答接口随后直接接收“公牛集团2024年营业收入是多少？”，未额外指定 entity、指标或答案。

在已查名册/测试资料中未发现该公司；下载后按实际文件 SHA 在当前配置业务库只读核查，同摘要文档数为 **0**。全部写入仅发生在本任务专用验收库，未向业务库登记。这个样本从首次失败起即为用户流程开发样本，不计为独立首次测量。

| 项目 | 实际结果 |
|---|---|
| 官方全文 | 公告 `1223284030`，PDF **1,515,956 字节、237 页** |
| 原件 SHA-256 | `a99c2b87f0157db947574d0b037c9525741fccef41f32b2bd4ccf7eebe5f3ebc` |
| 完整 P1 | **237 页、4,643 blocks、226 张保留表、11,123 单元格、1,722 chunks**；低质量表转正文等警告保留，不声称所有表均达质量门 |
| 获取发布 | 固定五步均成功，Run succeeded；正文主体 `cn-sse:603195`、FY2024 与全文证据一致；创建者列表 1 份、其他用户列表 0 份 |
| 外部消耗 | 目录准备 **1 次 HTTP / 148 字节**，获取任务 **3 次 HTTP / 1,522,305 字节**；合计 **4 次 / 1,522,453 字节**，unknown 0 |
| 修复后回读与重启 | 复用原请求、原件、完整 P1 和 doc_id；正文修复后新增 HTTP **0**，另进程重启回读新增 HTTP **0** |
| 下游状态 | facts/indexing 均为 `not_requested`，模型请求 **0** |
| 真实数字问题 | `/answers` HTTP 200，业务充分性 **ambiguous**；明确返回“主体无法唯一解析（缺 entity 或名字查不到），不查全库”，**0 引用、未生成数字答案** |

实测修复了两个共性漏收：① 官方目录的机构编号可为纯数字，不能要求旧交易所前缀；数字机构编号只作目录定位，交易所仍由正文证明。② 公司信息可位于第 5 页之后，股票标签和值可按整行表格排列，不能只靠封面前 5 页的相邻字段规则。没有按公司名、文件名或固定页码放行。对应真实目录响应、持久公司信息片段进入开发回归；目录不唯一、目录交易所前缀不符、目录条目/非公司章节及冲突封面继续拒绝。

初次目录失败及首次正文核对失败均保留。正文修复不改变 P1 解析器，最终候选对原来已完成的完整 P1 做持久回查，没有再次下载或重解析。`actions`/`content-v1` 契约兼容修复沿用原 Run；探针直接调用受信任 worker 入口接续，**不代表产品确认/resume API 已实现**。

探针：`scripts/acquisition_workflow_probe.py`、`scripts/acquisition_consumer_probe.py`。精简结论见 [workflow-acceptance-v1.json](2026-11-08-acquisition-evidence/workflow-acceptance-v1.json)，完整最终候选与首次失败/重启/消费证据见同目录 `workflow-*` 文件。三个冻结请求另保留无损 `.json.gz` 原始字节，供前驱状态摘要核对；可读 JSON 按仓库规范统一换行。问答路由与中间件为真实代码，临时 ASGI app 只绑定本任务库和关闭模型的配置，未做正式 app 启动或浏览器验收。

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
| [actions-affected-v3.xml](2026-11-08-acquisition-evidence/actions-affected-v3.xml) | 34 passed、2 skipped：领域动作、持久化、共享 P1、P4 和原报告导出恢复；上传产品两项需专用资源 |
| [actions-upload-v1.xml](2026-11-08-acquisition-evidence/actions-upload-v1.xml) | 在新登记低权限上传兼容库补齐上述 **2/2**；跳过不计通过 |
| [actions-unit-v2.xml](2026-11-08-acquisition-evidence/actions-unit-v2.xml) | 32 passed：来源、目录/选择契约、原报告 stdio 与 worker 启动；含纯数字机构编号回归 |
| [actions-final-v5.xml](2026-11-08-acquisition-evidence/actions-final-v5.xml) | 最终正文修复后 **11/11**：7 项领域动作重测、4 项真实公司信息片段及章节/冲突边界检查 |
| [actions-quality-v1.json](2026-11-08-acquisition-evidence/actions-quality-v1.json) | **72 个不同检查通过**；最终修复相关 43 项实跑，29 项未受两项修复影响的本轮兼容结果复用。定向 Ruff/格式、15 源码文件 mypy 通过；未跑全量 |
| [actions-resource-cleanup-v1.json](2026-11-08-acquisition-evidence/actions-resource-cleanup-v1.json) | 完成证据回读后，仅回收本任务登记的 2 个临时库和 2 个低权限角色；原件与来源账目保留 |

新增获取持久化文件的 **11 个不同用例**均已在上述最终补测中通过。获取 Runtime 的传输和后续动作使用明确隔离的替身，证明事务及执行路由，不证明两个真实 MCP 服务共存、官方原件获取或 G1/G2 达标。原报告导出回归使用其真实 stdio/SQLite 链。

保留早期失败：`ingest-integration-v1.xml` 的错误文案兼容断言已修复；`persistence-v1.xml` 的 fixture 别名错误已修复；随后一次持久化检查在失败并发任务的 teardown 等待中被中断，未生成完整 XML，不计结果。`persistence-replay-v3.xml` 暴露的 P4 数据库运行类型约束已补迁移。未把历史失败或跳过删除为“全绿”。

本次 [source-persistence-v1.xml.gz](2026-11-08-acquisition-evidence/source-persistence-v1.xml.gz) 为 **12 项环境 setup error**：新测试库未先安装完整迁移依赖，缺少 jiebacfg 与 FTS 函数，未进入测试逻辑。只在该测试库补齐至 head 后，原 12 项在 v2 全部通过；v1 原始记录保留。`source-unit-v1.xml` 为前期 22 项子集通过，不累计为新增验收数量。

新增领域动作初测的 [actions-v1.xml.gz](2026-11-08-acquisition-evidence/actions-v1.xml.gz) 为 **7 failed**：隔离测试传输缺少 MCP `ensure()`，未进入领域动作。补齐测试适配器后 `actions-v2.xml.gz` 的 7 项通过；最终相关项再次在 v5 通过。真实来源的两次业务失败另见 `workflow-directory-failed-v1.json` 与 `workflow-content-blocked-v2.json`，没有删除失败后只汇报成功。

## 接续顺序

补齐获取 API/正式 app 与独立 worker 启动装配，以及产品确认/resume/来源停用接线。消费侧沿用独立处理请求，将已核对的正文主体交给既有事实/索引流程，再复测真实数字问答和 P5；不能为让问答“看起来成功”而把获取的 `parse_only` 改成自动全处理。冻结完整候选后再消费预留独立原件；**G1、G2 仍未关闭**，不改动 P3/P5 的既有质量门。
