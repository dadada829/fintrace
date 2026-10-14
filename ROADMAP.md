# FinTrace 路线图

> 2026-10-14 校准实测收尾：[四路 856/856 完成并完整封存](docs/implementation/2026-10-14-p3-calibration-results.md)，192/192 数值槽、128/128 辅助事实精确匹配，216/216 负例状态正确且无数值答案，校准 0/4 通过。修复答案格资格采样后冻结原件重放，正常重排有效负例 Train 17/Dev 7；双环境各 83 回归通过。[新增 Train 3/Dev 3 复核册](docs/evaluation/p3/public-calibration-eligibility-negative-supplement-v1/review.md)准备完成，独立批准 0/6；原 54 条批准不覆盖新问句。生产阈值未登记，正式 P3 仍开放。

> 2026-10-14 四路校准：[新增 12 条负责人批准已登记并通过工程身份预检](docs/implementation/2026-10-14-p3-calibration-runtime.md)，合计 54 条负例独立批准。160 正例审批、原 42/42 及新 12/12 前提、107 原文上下文、228 文件同源和守卫通过；双环境各 61 回归通过。214 输入×四路的 856 调用已启动，尚未判定，生产阈值未登记；原阶段快照保持，正式 P3 仍开放。

> 2026-10-14 校准准备：[原 42 条公开负例批准已接入并经工程身份实库核验](docs/implementation/2026-10-14-p3-calibration-preparation.md)，42/42 前提与复核消费通过，守卫保持，双环境各 46 回归、3,459 单元通过。[补充 12 条复核册](docs/evaluation/p3/public-calibration-negative-supplement-v1/review.md)已准备（Train 11、Dev 1），独立批准 0/12、有效分值 0/12、校准 0/4；原批次不重写，正式 P3 仍开放。

> 2026-10-14 公开准确性批次完成：[完整结果已封存](docs/implementation/2026-10-14-p3-accuracy-preaccept.md)。202/202 执行、0 失败/评分错误/降级；160/160 来源完整、203/203 必需组命中，Single-hop/Table/切片/路由观察门通过；数值答案 48/48、辅助事实 32/32 精确匹配，负例 42/42 状态正确且无数值答案。112 正例因 score_uncalibrated 仍 insufficient，质量整体验收未通过。新 37 条 owner 批准已绑定，与原 5 条合并 42/42；每路带分值负例 Train 9/Dev 9，至少缺 11/1，其他三路实际出口及四路校准待补。全链观察 p95 67.531s、词法观察 56.5394/58.6813ms，不替代正式三轮；正式 P3 仍开放。

> 2026-10-14 负例批准：[负责人明确批准剩余 37 条语义复核](docs/evaluation/p3/public-negative-semantic-remaining-reviewed-v1/owner-approval.json)，与原 5 条无交集合并覆盖 42/42，原包与收据保持。当前运行批次仍按启动时 5/42 留痕，不重写历史；新收据运行消费与四路校准待接入，正式 P3 未关闭。

> 2026-10-14 负例复核准备：[37 条公开负例独立复核册](docs/evaluation/p3/public-negative-semantic-remaining-v1/review.md)已准备并核验全部 control ID 和原件摘要，候选响应不入复核包；新增批准 0/37，原 5 条收据保持。公开准确性批次继续运行，正式校准与 P3 验收仍未关闭。

> 2026-10-14 准确性预验收：[协议 v2 已采纳并落实](docs/implementation/2026-10-14-p3-accuracy-preaccept.md)，仅将全链 13s 改为必须报告的目标；原质量、校准、50ms、可靠性、相对性能和正式八项绑定保留。工程真实库预检通过，160/42 固定输入、42/42 负例前提、5/42 独立复核；双环境各 153 相关回归通过。202 个公开请求的准确性批次已自动启动，结果待完整核验；不读私有、不宣布 P3 关闭。

> 2026-10-14 协议续做：用户授权准确性优先，已形成[具体修订草案](docs/evaluation/p3/accuracy-first-revision-v1.md)及 ADR-0047，提议保留 8B 和全部质量/可靠性/50ms 门，将全链 13s 改为必须报告的目标。具体政策尚未采纳，执行器仍按原 v1 拒绝失败轮；旧 13s 未通过与正式八项绑定缺失保留，不宣告 P3 关闭。

> 2026-10-14 最新：[模型长尾诊断](docs/implementation/2026-10-14-p3-model-latency.md)同应用真实全链 360/360 来源完整、0 失败/降级；词法 50ms 6/6 通过，13s 仍 2/3（24.516 / 9.782 / 8.907s）。505 次 HTTP 尝试定位等响应头长尾及一次 ReadTimeout。同模型分批、IPv4 路径两轮 p95 均退化，拒绝接入；生产默认不变。工程全量单元 3409 通过，新候选方向见待选择的 ADR-0046。正式性能资格及 P3 保持开放。

> 2026-10-14 续做：[单语句原生查询实验](docs/implementation/2026-10-14-p3-lexical-native.md)完成两解释器各 252 次有序精确比对与 6 个零命中设置检查；132,168 行匹配、83,139 行分值差异均为 0。双环境各 3,326 全量单元及 280 相关回归通过，218 文件同源。工程三轮 504/504 成功、84/84 有序结果保持，但单语句六组全部退化（改善 0/6，50ms 达标 0/6），拒绝接入。独立计划确认全局全文索引扫描，范围物化候选两环境各 294 回归及 252 精确比对、6 零结果检查通过，218 文件同源；工程 native_scope 三轮 504/504 成功、84/84 有序结果一致，但改善 2/6、50ms 达标 0/6，已拒绝接入；生产服务器区间诊断已准备（双环境各 326 回归、252 精确比对及 6 零结果检查，219 文件同源），工程 server 三轮 504/504 成功、84/84 有序结果一致，服务器区间 p95 为 Narrative 46–60ms、Table 50–75ms；原生产六组 50ms 仍未通过，84 份独立生产计划完成；当前合并恢复版本的 Table 等价过滤候选两环境各 357 回归、252 精确比对及 6 零结果检查通过，工程 table_filter 504/504 成功、84/84 有序结果一致，六组改善但 50ms 0/6；Table 已接入，双环境各 3,395 单元（含 358 相关用例）及实际生产 132,168 匹配/83,139 分值零差异通过，同版全链 360/360 来源完整、0 失败/1 重排降级，50ms 0/6、13s 0/3；已发现 VM 中 Nacos 循环重启竞争 CPU，并经用户授权暂时停止，同版工程词法 252/252 成功、84/84 有序结果与历史一致，50ms 6/6 通过；补齐重试原因观测，双环境各 39 回归通过，同版真实模型/HTTP 全链 360/360 来源完整、0 失败/降级，词法 50ms 6/6 通过；13s 仅 2/3，第一轮 14.422s 超限，正式性能与 P3 未关闭。生产为 ADR-0041/0044；上一版本 13s 三轮通过、50ms 未通过，正式性能及 P3 整体验收仍开放。

> 2026-10-13 续做：[50ms 与全链修复](docs/implementation/2026-10-13-p3-lexical-scope.md)完成扫描/过滤对照并限定接入 Narrative；132,168 行匹配值及 83,139 行分值零差异。24 份 HTTP 原件经真实任务补齐。接入后同版三轮全链 360/360 成功且来源完整、无降级，13s 指标三轮通过；两空间词法 50ms 三轮均未通过，合并恢复工程对照 504/504 成功、84/84 有序结果一致，六组 p95 全改善但仅 2/6 ≤50ms，已接入生产验证；新版本全链 360/360 来源完整，13s 三轮通过、两路 50ms 三轮未通过，继续单语句预检。双解释器各 3,290 全量单元、最终 250 相关回归通过；正式绑定与整项 P3 验收保持开放。

> 2026-10-13 最新：[Table 评分词项压缩](docs/implementation/2026-10-13-p3-lexical-score.md)完成工程身份三轮 1,080/1,080 请求、84/84 严格结果与 83,139 匹配行零分值差异；Table 三轮混合 p95 106.821/76.319/65.315 → 59.419/54.724/40.447 ms，重复/混合均改善。Narrative 通用方案尾延迟不稳定，保留原 SQL；双解释器各 3,161 单元与 124 相关回归通过。继续 Narrative/剩余预算优化和同候选正式三轮，50 ms/13 s 门仍开放。

> 2026-10-13 续做：[词法成本对照](docs/implementation/2026-10-13-p3-lexical-cost.md)完成有效 720 调用及 84 输入严格比对；修复挂载顺序导致的指纹误报。绑定词项和延后正文读取未获得稳定混合尾延迟收益，生产仍为 ADR-0037；继续词法评分优化，50 ms 与正式三轮门未关闭。

> 2026-10-12 续做：[词法计划退化修复](docs/implementation/2026-10-12-p3-lexical-plan-fix.md)已通过普通工程身份多问句实测：360/360 成功、84/84 严格结果相等，混合复用 p95 从 1428.510/2891.717 降至 61.432/79.981 ms。先交付此修复阶段，再优化剩余 50 ms 词法预算并推进正式三轮性能。

> **一句话定义**：FinTrace 是一个面向财报尽调场景的**高可靠 Agent 系统**——输入一份年报 / 招股书 / 监管问询函，输出**每个数字都可锚定、每条结论都可回溯到原文坐标**的风险清单与财务异常报告。

**不要把它定位成"RAG 项目"。** 它真正的差异化在于"高可靠"三个字：确定性内核负责数字与规则，LLM 负责解释与归因，状态机负责可恢复的长程执行。RAG 只是其中一块拼图（见 §1 能力价值矩阵）。

## 当前实施状态（2026-10-12）

新增[公开工程冻结与排序比较](./docs/implementation/2026-10-12-p3-public-rank.md)：固定 Train 参数后，两套配置 Dev 来源均 60/60、76/76，L1–L4 Complete 均 42/42、单跳 MRR@10 0.9222；BM25 无 Complete 净胜，默认保持 ts_rank。单轮顺序诊断整链 p95 为 9,248.526 / 8,327.899 ms，词法 50 ms 门仍未通过。生产驱动已复现第五次后转通用计划的耗时跃升；下一步修复计划选择、验证排序保持，再跑正式三轮性能。下文 202 题完整工程轮为此前独立历史成绩，不能与本轮 Dev 诊断拼接成整体验收。

勾选项表示代码或工具已实现，阶段关闭仍以退出标准和封存实测记录为准。
P0/P1/P2 正式成绩沿用封存记录。P3 原公开完整检索成绩保持在[原闭环记录](./docs/implementation/2026-10-12-p3-runtime-closure.md)。本轮[Task 5–7](./docs/implementation/2026-10-12-p3-guard-ceiling.md)已完成公开语料清单、共享实库校验和无排序上限测量：Train Narrative 45/45、Table 25/25；Dev Narrative 经[候选修复](./docs/implementation/2026-10-12-p3-candidate-union.md)为 27/27、Table 15/15，公开上限 112/112。正式候选冻结和排名业务门继续开放。最后完整工程轮来源 203/203、完整题 160/160、负例状态 42/42，normal 201/degraded 1；p95 14,064.4990 ms 高于 13 秒预算，性能未关闭。协议已采纳，私有内容复核 61/61、IBM 附件资格 1/1、来源 48/48；私有实库仍为 documents/chunks/facts 0/0/0，负例实库收据 0/21。辅助标注与复核在 CentOS 内完成，正式私有候选消费为 0；宿主侧工程身份隔离已完成并留证（[宿主隔离记录](./docs/review/2026-10-12-host-isolation.md)），CentOS 侧 Boundary、正式绑定、校准和密封验收仍开放。

| 阶段 | 状态 | 当前边界 | 下一道门 |
|---|---|---|---|
| P0 | 已验收关闭 | 同一候选冻结安装；双干净 Python 3.11 环境完整质量门、迁移往返、HTTP 启停及安全基线通过 | 持续维护依赖锁与硬门；[关闭证据](./docs/reviews/2026-09-30-p0-closure.md) |
| P1 | 已验收关闭 | 冻结集、HTTP/OCR、持久进度、恢复、全源格、幂等、三轮性能与人工 PDF 质量门均通过同源验收，见[关闭记录](./docs/reviews/2026-09-30-p1-full-closure.md) | 维护固定集与性能基线；支持 P3 评测准备 |
| P2 | 年度主表核心已正式验收关闭 | [v5首次正式验收](./docs/reviews/2026-10-04-p2-core-v5-first-run.md)：810/810，SEC446/446、A股364/364，官方442/446；严重错误0，硬门2/2；passed/退出0 | 词法评测线启动（P3 业务验收）；季度/港股/附注扩展门独立跟踪 |
| P3 | 工程管线及 Phase A 公开工具完成；正式业务验收开放 | Task 2/3/5/6/7 已完成；协议已采纳。公开 160 题绑定及全部来源完整；私有 61/61 内容复核和附件资格已登记。Dev Narrative 词法上限 27/27，公开上限 112/112；全链 p95 14,064.4990 ms/重排降级 1，性能仍开放；私有库为空、负例实库收据 0/21，宿主侧工程身份已隔离并留证（root/VM 旁路关闭） | 私有生产及正式封存（holdout 库 schema 对齐→生产→21 条负例实库前提→gold 封存→一次性消费揭榜）；公开两项过滤漏失已修复，推进共同候选冻结、排序 A/B、校准和密封验收 |
| P4～P8 | 规划；P4 编排内核方案 [ADR-0034](./docs/adr/0034-p4-orchestration-kernel.md) 已采纳（2026-10-12 拍板），P4-A/B 未实施 | 尚无 workflow/MCP/前端生产模块 | 按本路线图的新顺序实施；P4-A 在独立分支/worktree 启动 |

当前实现与目标架构的边界见 [ARCHITECTURE.md](./ARCHITECTURE.md)；本次调整见
[ADR-0025](./docs/adr/0025-review-boundaries-and-source-contract.md) 与
[ADR-0026](./docs/adr/0026-durable-workflow-semantics.md)。

---

## 目录

- [1. 能力价值矩阵（先看这个）](#1-能力价值矩阵先看这个)
- [2. 核心不变量](#2-核心不变量)
- [3. 技术选型](#3-技术选型)
- [4. 里程碑总览](#4-里程碑总览)
- [5. 分阶段路线图](#5-分阶段路线图)
- [6. 评测体系](#6-评测体系)
- [7. 风险登记册](#7-风险登记册)
- [8. 简历包装模板](#8-简历包装模板)
- [9. 实测记录（环境验证）](#9-实测记录环境验证)

---

## 1. 能力价值矩阵（先看这个）

分档标准：**面试官愿意聊多久** × **别人能不能轻易抄**。

| 档位 | 能力模块 | 解决什么问题 | 同质化 | 落在哪个 Phase |
|:---:|---|---|:---:|:---:|
| **S** | 数字锚定层 Numeric Grounding | LLM 输出的每个数字必须绑定到 `facts` 或 `table_cells`；绑不上则标 `[UNVERIFIED]` 或拒绝输出 | 极低 | P2 + P5 |
| **S** | 口径三元组建模 `scope × period × unit` | 合并/母公司、期末/期间、千元/万元——口径错一位结论全反 | 极低 | P2 |
| **S** | 确定性内核 + LLM 外壳的架构分离 | 数字与规则由确定性代码负责，LLM 只解释与归因 | 低 | P2 + P5 |
| **A** | 双层动态 DAG（固定图 + Plan + Cursor） | 每步提供明确的持久化与恢复边界 | 低 | P4 |
| **A** | Goal-Stable / Plan-Mutable + 三维预算 | 能自愈，但不会陷入重规划死循环 | 中 | P4 |
| **A** | Checkpoint 恢复 + 幂等键 | `kill -9` 后续跑；重放时危险动作不重复执行 | 中 | P4 + P6 |
| **A** | MCP 网关 + L0~L3 风险分级 + HITL | 模型外部动作唯一入口；高风险挂起等人批准再恢复 | 中 | P6 |
| **A** | 证据链数据模型 + hash-chain 审计 | 每条结论挂证据；链头外部锚定后可检测修改/截断 | 低 | P5 + P6 |
| **B** | 表格感知解析 + 跨页表格还原 | 财报 70% 信息在表格里，普通切分直接废掉 | 中 | P1 |
| **B** | 财务规则库（勾稽 + 异动） | 资产=负债+权益、收入与现金流背离、毛利率偏离同业 | 中 | P5 |
| **B** | XBRL 交叉校验 | 用 SEC 官方数据当 ground truth 校验 PDF 抽取结果 | 低 | P2 |
| **B** | 假设生命周期 open→confirmed/rejected | 异常不是"发现"就完了，必须被证据验证或证伪 | 低 | P5 |
| **C** | 混合检索 Lexical（pg_jieba）+ 向量 + RRF + 重排 | 召回质量 | 高 | P3 |
| **C** | 多跳 agentic 检索 | 复杂 query 的证据补全 | 高 | P3 |
| **C** | 上下文压缩治理 / Prompt 版本化 | 长上下文与提示词管理 | 高 | P7 |
| **D** | FastAPI / SSE / Docker / 日志 / 前端 | 能不能跑起来 | 极高 | P0 + P7 |

**读法**：S 档决定这个项目值不值得写进简历，A 档决定面试能不能聊满 30 分钟，B 档决定你是不是真懂财务，C 档只是"我用了主流技术栈"的证据，D 档是门槛不是加分项。

> ⚠️ **一个诚实的提醒**：A 档里相当多机制借鉴自 Luna-AI（如 `workflow/dag/engine.py` 的动态 DAG、`workflow/dag/budget.py`、`mcp/types.py` 的风险分级）。这些机制在面试中的价值**不取决于代码量，而取决于你能否讲清"为什么这样设计、备选方案是什么、代价是什么"**。所以下文每个 Phase 都要求你写一段决策记录（ADR），而不是照抄。

---

## 2. 核心不变量

这四条是整个系统的"宪法"。任何设计冲突时，优先级从高到低。

1. **数字不可由 LLM 产生。** 报告中出现的每一个数值，必须能追溯到 `facts` 表的一行或 `table_cells` 的一个单元格。违反此条的功能一律不做。
2. **模型发起的外部副作用必须经过网关。** 网络、外发、导入、批处理与删除走工具网关；
   事实提交、摄取和状态迁移等内部确定性写入走领域服务事务，模型不能直接写库。
3. **全局目标不可变，局部步骤可重规划。** 目标一旦锁定（`goal_lock` 之后），重规划只能修改步骤，不能修改目标。
4. **任何一步执行都必须可从断点恢复。** 不为任何"跑得快所以不用存"的路径开后门。

---

## 3. 技术选型

| 层 | 选型 | 版本 | 备选 / 说明 |
|---|---|---|---|
| 语言 | Python | 3.11+ | 强类型 + asyncio |
| API | FastAPI | 0.110+ | HTTP + SSE |
| 编排 | LangGraph | 锁定版本 | 图构建集中在 `graph_factory.py`，节点与图解耦 |
| 主库 | PostgreSQL | 16 | 关系 + 向量 + 全文，一库多能 |
| 向量 | pgvector | 0.7+ | HNSW 索引；**不引入 Qdrant**——少一个组件是加分项 |
| 缓存 | Redis | 7 | 可丢缓存 / Pub/Sub 唤醒与通知；不承载唯一 checkpoint 或恢复真相 |
| 对象存储 | MinIO（可选） | — | 存原始 PDF 与页面图；MVP 可先用本地磁盘 |
| PDF 解析 | PyMuPDF (fitz) | 1.24+ | 个人项目，**AGPL 许可可接受**；覆盖文本层/版面/渲染与**表格定位**。回退方案见 ADR-0008 |
| 表格结构 | **结构化申报源优先**（HTML 表格解析），PDF `find_tables` 回退 | — | 实测：年报三大表**没有线框**，`find_tables(strategy="lines")` 把行背景斑马纹当分隔线，三大表命中 0/5；结构化源 14~15/15。见 [ADR-0014](./docs/adr/0014-structured-table-extraction-first.md) |
| OCR | RapidOCR / PaddleOCR | — | 仅扫描件走此路（PyMuPDF 可渲染页面图供 OCR） |
| Embedding | BGE-M3 | 1024 维 | 中文强、多粒度；备选 bge-large-zh-v1.5 |
| Rerank | **Qwen/Qwen3-Reranker-8B**（备选 4B） | — | 四路去重 → RRF Top-100 → 同次 top-10 → top-8 |
| 中文分词 | `pg_jieba`（PG 扩展） | 1.1.1 | **已在目标服务器验证可用**（见下方实测记录）；[ADR-0030](./docs/adr/0030-p3-fts-environment-and-persistence.md)（已采纳）定为全项目必需能力，环境用统一镜像供给，**不再保留按环境回退** |
| LLM | OpenAI Compatible | — | 统一调用层 + Pydantic 强校验结构化输出 |
| 迁移 | Alembic | — | 所有 schema 变更走迁移 |
| 测试 | pytest + pytest-asyncio | — | 假 LLM（FakeLLM）跑图，保证测试快且可重复 |
| 前端 | Next.js 14 + SSE | — | 替代 Luna 的 Electron；省一半时间 |
| 可观测 | 自建 TraceID + OpenTelemetry（可选） | — | 见 §5 P0/P7 |
| 容器 | Docker Compose | — | postgres + redis（+ minio） |

**依赖管理**：选择 `uv`（[ADR-0028](./docs/adr/0028-uv-lockfile-reproducibility.md)），以
`backend/pyproject.toml` 为声明、已提交的 `backend/uv.lock` 为唯一解析结果。
安装、完整质量门和提交钩子先检查 `uv lock --check --offline`；安装用
`uv sync --frozen --extra dev`，依赖变更同时更新声明与锁。
双干净环境验收见 [P0 关闭记录](./docs/reviews/2026-09-30-p0-closure.md)。

---

## 4. 里程碑总览

假设投入 12~15 h/周。

| 阶段 | 名称 | 预估 | 档位 | 关键产出 |
|:---:|---|:---:|:---:|---|
| P0 | 工程基线与运行底座 | 0.5 周 | D | 可追踪、可配置、可复现的最小环境 |
| P1 | 文档摄取流水线 | 1.5 周 | B | 表格可还原、切片可回溯到单元格坐标 |
| **P2** | **结构化事实层与口径模型** | **2 周** | **S** | **可信数字的单一事实来源** |
| P3 | 混合检索子系统 | 1.5 周 | C | 带坐标的证据包 |
| **P4** | **LangGraph 编排内核** | **2 周** | **A** | **可断点恢复的双层动态 DAG** |
| P5 | 尽调业务节点与规则引擎 | 1.5 周 | S+B | 端到端尽调报告 |
| P6 | MCP 网关 / 风险分级 / HITL | 1 周 | A | 副作用治理与审计闭环 |
| P7 | 可观测 / 上下文治理 / 前端 | 1 周 | C+D | SSE 流式 + 引用高亮 + 回放 |
| P8 | 评测体系与收尾 | 0.5 周 | 方法论 | 消融实验 + 简历落地 |
| | **合计** | **≈11.5 周** | | |

**关键路径**：P1 → P2 → P5。P3/P4 可以并行推进，但**不能跳过 P2 直接做 P3**——理由见 §1 与 §5 P2。

---

## 5. 分阶段路线图

每个阶段的固定结构：**目标 → 任务清单 → 交付物 → 退出标准 → 简历可写点 → 风险与对策 → 借鉴来源**。

### 统一验收契约

从 2026-09-29 起，所有阶段统一遵守以下规则，避免“代码存在”“跑过几个样本”和“阶段验收”混为一谈：

1. **先冻结评测集再调参。** 每个评测集必须有名称、版本、文件 hash、样本清单和标注说明；至少 20% 按文档划为 holdout，最终验收前不参与规则/提示词调整。
2. **率必须同时给分子和分母。** `no_data` 计入覆盖率和全分母指标的失败项；只报“有返回项准确率”不能通过验收。无官方参考值的样本单列为 `unscored`，不得从既定分母里临时删除。
3. **硬不变量与统计指标分开。** 来源值篡改、跨实体/跨口径误用、预算超支、授权绕过等错误要求 0 例；召回率、F1 等质量指标才使用百分比门槛。
4. **同一候选版本一次跑完。** 阶段通过要求代码、配置、数据集版本和环境清单固定，在同一候选提交上跑完全部硬门；不能从多次运行中挑最好数字拼接。
5. **当前值与目标值分开。** 下表中“当前证据”只陈述已经复现的数据；“通过线”是下一次验收条件。没有评测集时状态就是“未测”，不能用单测数量或代码覆盖率替代业务指标。
6. **性能先记录基线再约束回归。** 首个合格版本记录参考硬件、数据规模、P50/P95、token 和费用；后续候选在相同环境下不得无解释退化超过 20%。

这套口径由 [ADR-0027](./docs/adr/0027-stage-acceptance-evidence-contract.md) 固化。

---

### Phase 0 — 工程基线与运行底座

**档位**：D（必备，无差异化）
**预估**：0.5 周
**目标**：在任何业务代码之前，先让系统"能被追踪、能被配置、能被复现"。

#### 任务清单

- [x] 初始化 `backend/`、`infra/`、`docs/`；`frontend/` 明确留到 P7
- [x] 工具链：`ruff`（lint + format）、`mypy`、`pytest`、`pre-commit`
- [x] 依赖可复现：提交 `uv.lock`；先执行离线锁一致性检查，再在干净环境用 `uv sync --frozen --extra dev`，禁止安装时更新锁
- [x] `infra/docker-compose.yml`：`postgres:16`、`redis:7`（MinIO 可选）
- [x] PostgreSQL 初始化脚本：启用 `pgvector`、`pg_trgm` 扩展
- [x] Alembic 迁移骨架与完整迁移链
- [x] 配置分层：`.env`（密钥，不入库）+ `config.yaml`（静态）+ 数据库表（动态，可热重载）
- [x] Pydantic Settings 统一校验，启动即 fail-fast
- [x] 统一错误码枚举 + 结构化响应 `{code, message, data, trace_id}`
- [x] 结构化日志：JSON 输出、`trace_id` 贯穿、键名与文本双重脱敏
- [x] TraceID 中间件：HTTP 入站生成或透传，SSE 事件携带同一 `trace_id`
- [x] 健康检查：`/healthz`（进程）、`/readyz`（DB / Redis / LLM / embedding / rerank / 磁盘）
- [x] `Makefile` / `scripts/dev.py`：开发、迁移、lint、类型、单元与强制集成测试入口；`eval` 留到 P8
- [x] `docs/adr/` 决策记录与索引

#### 交付物

`make up && make dev` 起服务；依赖就绪时 `/readyz` 健康，故障或缺配置时按契约显式返回 failed/degraded；
任意请求可按 `trace_id` 查全链路日志。工程底座验收不把可选外部模型配置等同于必需交付。

#### 退出标准

| 门 | 通过线 | 当前证据（2026-09-30） |
|---|---|---|
| 工程质量 | Ruff lint/format、mypy、单元测试和强制真库集成测试均 0 失败；合并**分支覆盖率 ≥90%** | 双环境均 862 单元 + 68 集成；152 个 mypy 文件；203 个格式文件；合并分支覆盖率 91% |
| 迁移 | 空 schema 可 `upgrade head`；`alembic check` 无漂移；最新迁移可 downgrade/upgrade；目标库升级前数据预检为 0 冲突 | 双环境均隔离 schema 全链与末版往返通过；4 类预检均为 0；开发库与模型无漂移 |
| 运行时契约 | `/healthz`、`/readyz`、错误包络、合法/非法 TraceID、超时和 lifespan 资源释放的回归用例全部通过；未知 readiness 检查必须失败 | 双环境完整测试 0 失败；真实 Uvicorn HTTP smoke 与关闭通过；Windows 超时归属缺陷已修复并回归 |
| 安全基线 | pre-commit 的私钥扫描、日志/响应脱敏、合并冲突和大文件检查全部通过；测试夹具覆盖嵌套密钥与超深对象 | 同源候选全仓 13 个 pre-commit 钩子通过（含离线锁门） |
| 可复现性 | 提交唯一 `uv.lock`；两个干净 Python 3.11 环境用 `uv sync --frozen --extra dev` 后可执行启动、迁移和质量门；必需集成测试不能以 SKIP 代替通过 | A-v3 / B-v2 均冻结安装；代码、锁、包清单指纹相同，各自 68 项真库测试实际执行 |

P0 已由同源候选 `66c2a08` 通过上表并完成关闭，命令、输出与限制见
[P0 关闭记录](./docs/reviews/2026-09-30-p0-closure.md)。双环境均在同一 Windows 主机，
不宣称跨平台或远程 CI 已执行；smoke 保留 readiness 的真实降级状态。
P0 只有在上表同一候选版本全部通过时才算完成。测试数量允许增长，验收看失败数、覆盖范围和门槛，不把本轮测试数量写成永久标准。

#### 简历可写点

弱。它支撑后面所有"可观测 / 可治理"的话术，但不单独写。

#### 风险与对策

| 风险 | 对策 |
|---|---|
| 中文分词 PG 扩展安装麻烦 | **原计划**：应用层 jieba 分词后写入 `tsvector`，不依赖 PG 扩展。**2026-09-17 实测后变更**：目标服务器已装 `pg_jieba 1.1.1`，直接用它（见下方实测记录）。**2026-10-04 [ADR-0030](./docs/adr/0030-p3-fts-environment-and-persistence.md) 拍板后定稿**：全项目统一带 pg_jieba 的 PG 16 确定性镜像，扩展列为必需能力，环境问题通过镜像供给解决，不按环境回退 |
| 一上来就想把配置中心做全 | 只做"静态 + 动态"两层的 MVP，热重载推到 P7 |

#### 借鉴来源

Luna-AI 把可观测性放在 Phase 4 而非最后（`backend/docs` 的日志与审计方案），以及"配置动静分离"。**借鉴点在于顺序：可观测性前置。**

---

### Phase 1 — 文档摄取流水线（Ingest）

**档位**：B（领域深度，无表格处理则整个项目失真）
**预估**：1.5 周
**前置**：P0

#### 目标

把一份 200~500 页 PDF 变成**结构化、可定位、可检索**的数据。

#### 任务清单

- [x] 解析器封装：`PyMuPDF`（fitz）统一封装——文本层抽取、版面 block 切分、页面渲染图；
  表格结构由**独立的表格 provider** 提供（见下条），`PageData` / `TableData` 接口不变
- [x] 版面分析：页级 block 切分，保留 `bbox` 与全局阅读顺序；当前分类以实际 `BlockKind` 为准
- [x] **表格抽取两条路径**（结构化 HTML + 原生 PDF + 扫描页文本 OCR 已实现）：
  1. **主路径**：结构化申报源（SEC 10-K/20-F 等 HTML 申报）→ 解析 `<table>/<tr>/<td>`，
     `colspan` 展开补 `NULL`、`rowspan` 向下继承 → 矩形矩阵。
     实测三大表命中 **14~15/15**，全 5 份样本 4.9s
  2. **回退**：原生 PDF（A 股/港股年报）→ `find_tables` 按 `lines` → `text` 探测；
     扫描件 → 渲染页面图 → OCR。**回退路径标注为 best-effort，不与主路径共用 TEDS 目标**
  - ⚠️ 为什么不是"线框表优先"：实测现代年报三大表**没有线框**，PDF 里的矢量线是
    行背景色斑马纹（`#efefef`），`strategy="lines"` 会把它当列分隔线 ——
    Apple 资产负债表被切成 34 列、文字撕裂，JPMorgan 单份误报 5275 张表。
    详见 [ADR-0014](./docs/adr/0014-structured-table-extraction-first.md)
- [x] **抽取质量闸门**（**不可省**，因为 `find_tables` 的失败是静默的）：
  每次抽取输出 `is_rectangular` / `numeric_ratio` / `data_col_start` / `data_col_end` /
  `anchor_hits`；`numeric_ratio < 0.15` 或非矩形 → 照常入库但标记低质量、不参与指标抽取
- [x] **跨页表格保守合并**：表头/列结构/页码连续等条件同时满足才合并，并保留原行来源
- [x] **多级表头还原**：先按语义锚点定 `statement_kind`（表头深度无法纯结构推断，
  实测封面页/目录页会被误判成 4~6 级表头），再在表内定 `header_rows` 并生成
  `header_path`（如 `["流动资产", "应收账款"]`）；**未识别出表头时 `header_path` 为 `NULL`**
- [x] 文本归一化：弯引号 → 直引号（`’` U+2019 → `'`）、`\u00a0` → 空格。
  实测不归一化则 `stockholders' equity` 这类锚点直接匹配不上
- [x] 锚点词表：从真实样本生长（**先 grep 再定**），持续维护；覆盖中英文与同义表述
  （`total revenue` / `net sales` / `营业收入`）
- [x] 单位与期间归一：
  - 识别 `单位：人民币千元` / `单位：万元` → `unit` + `scale`
  - 识别 `本报告期 / 上年同期 / 期末 / 期初` → `period_type`
  - 数值字符串 → `value_num` + 处理负号、括号负数、`—` 空值
- [x] 单元格级定位：`table_id + (row_idx, col_idx) + bbox`；HTML 用原表 ordinal + 坐标
- [x] `text_chunk` 与 `table_row_chunk` 两种确定性切片已实现并落库
- [ ] `table_summary_chunk`：LLM 生成的表级摘要（仅在评测证明增益后作为补充通道）
- [x] 向量化原语：BGE-M3 批量 embedding → `chunk_embeddings` + HNSW 索引
- [x] 全文索引（P3 检索阶段实施，不属于当前 P1 退出门）：由 [ADR-0030](./docs/adr/0030-p3-fts-environment-and-persistence.md)（已采纳）定死——**全项目统一带 `pg_jieba` 的 PostgreSQL 16 确定性镜像 + stored generated `tsvector` 列 + GIN 索引**；不按环境切换应用层回退（同 revision 不允许两套 schema），环境供给通过镜像解决，缺扩展即阻断发布/CI。已于 2026-10-05 随 P3 工程线交付，六门验证全过（[迁移门记录](./docs/reviews/2026-10-05-p3-fts-migration-gates.md)）
- [x] 幂等与版本：`file_hash` 去重；更正公告等保留 `version` + `supersedes_id`
- [x] 摄取进度事件：持久 SSE 推送（页 / 表 / 切片 / embedding），支持断线重放与进程中断续跑

> **实现进度（2026-09-19，实测数据见[实现验证报告](./docs/reviews/2026-09-19-p1-ingest-implementation-validation.md)）**
>
> | 状态 | 任务 |
> |---|---|
> | ✅ 已实现并实测 | 解析器封装（`pdf_tables.py` = `PageData`/`TableData` 可替换层）、两条抽取路径（主路径 15/15、回退路径 93% 被闸门拦下）、抽取质量闸门、多级表头还原（56 张已分类报表中 51 张有 `header_path`）、文本与数值归一化、锚点词表与报表分类、单位/期间识别 |
> | ✅ 已落库并实测 | **摄取落库**（`app/ingest/store.py`：`file_hash` 幂等、单事务写五张表、单元格批量插入）+ **任务状态表** `ingest_jobs`（[ADR-0015](./docs/adr/0015-ingest-job-state-table.md)，含"同一文件只允许一个未结束任务"的部分唯一索引）。两者都在目标实例上验证：真实年报 13k 格往返、幂等重放不重复写、版本链 `version+1`、11 条集成测试（`-m integration`） |
> | ✅ 已实现（2026-09-19） | **表格切片 + 落库**（`app/chunking/tables.py`：ADR-0017 row_qi 配方——行片+问法后缀+intro 片，golden 测试钉死模板；`app/ingest/store.py` 同事务写入 `chunks` 表，L2 迁移 `20260919_2230_p1_l2_chunks` 已应用；选型实测见 [chunk 策略实测记录](./docs/reviews/2026-09-19-p1-chunk-strategy-eval.md)） |
> | ✅ 已实现（2026-09-19） | **版面块切分**（`app/ingest/layout.py`：HTML 标签语义 / PDF 区域几何双路径，[ADR-0018](./docs/adr/0018-layout-blocks.md)；blocks 随文档同事务落库，AAPL 实测 710 块） |
> | ✅ 已实现（2026-09-20） | **text_chunk**（`app/chunking/text.py`：标题链上下文 + 字数边界 800，golden 钉死；`chunks.chunk_type` 扩 text，迁移 `20260920_1000`） |
> | 🔄 2026-09-29 历史对账 | 跨页续表与 BGE-M3/HNSW 原语已实现；当时仍缺全文索引、扫描件 OCR、SSE 进度事件及文档 HTTP 接口。旧数字保留为当时结论 |
> | ✅ 2026-09-30 已交付并实测 | 文档上传/表格查询、RapidOCR 扫描页文本与坐标、PG 持久输入与事件、进程终止恢复、向量批次水位、SSE 断线重放与断连清理；统一候选证据见 [整体验收](./docs/reviews/2026-09-30-p1-full-closure.md) |
>
> 上述历史待办已按 2026-09-30 的退出标准重新核对；当前剩余门见
> [TODO.md](./TODO.md) 顶部的 P1 清单，旧日期数字保留为当时快照。

#### 交付物

> **2026-09-30 对账**：`POST /documents`、表格查询、扫描页 OCR、任务恢复与 SSE 已交付。
> 采用 [ADR-0015](./docs/adr/0015-ingest-job-state-table.md) 的最小摄取编排；
> P4 的动态 DAG、lease 与预算内核仍按 P4 标准单独建设。

`POST /documents` 上传 → 可查 `table_cells` / `chunks`；`GET /documents/{id}/tables` 返回还原后的表格（含 HTML 预览）。

#### 退出标准

P1 使用 `p1-core-v1`：10 份 SEC 结构化年报、3 份 A 股完整 PDF，以及至少 20 张人工标注的健康 PDF 表和 20 张已知碎裂表。按文档划出至少 20% holdout；扫描件样本在 OCR 实现后加入同一 manifest。

| 门 | 通过线 | 当前证据（2026-09-30，同源 C-v6） |
|---|---|---|
| 评测集可复现 | manifest 含来源、hash、预期报表/表格和 holdout 标记；评测脚本一条命令输出逐文档分子/分母 | 已冻结 10 HTML + 3 完整 PDF；3/13 文档 holdout；扫描变体跟随父文档；首次消费记录保留 |
| 结构化主路径 | 预期三大表定位率 ≥98%，且任何文档不能三表全部漏失 | 30/30 =100%；holdout 首次 9/9，后续为复验 |
| 表头可用性 | 已分类报表 `header_path` 覆盖率 ≥90%；C 类多数值列覆盖率 ≥95%，两项分别报告 | 88/90 =97.78%；811/820 =98.90%；按开发/holdout 分列 |
| 落库与来源 | 完整 PDF 的 cell 文本、数值、页码/坐标和 ordinal 往返一致率 =100%；所有 chunk 来源可解析；同文件重放新增业务行 =0 | 159,018/159,018 格、9,691/9,691 chunk 来源通过；三份完整 PDF 重放新增业务行 0 |
| PDF 质量闸门 | 人工标注碎裂表召回率 =100%；健康表误拒率 ≤5%；每个被拒表都给出可解释原因 | 用户已确认 40 表标签；冻结包 hash 绑定的确认记录单独保存；复验召回 20/20、健康误拒 0/20，拒收均有原因，退出 0 |
| 产品入口 | HTML、文本 PDF、扫描 PDF 各至少 3 份从 `POST /documents` 进入；任务中断后可恢复；SSE 重放 0 丢事件 | 各 3 份通过（文本/扫描为真实报告页受控变体）；进程终止恢复、全部合法断点重放、幂等与断连清理通过；真实供应商 6 个向量落库 |
| 性能基线 | 在固定硬件上记录 3 次运行的 P50/P95、峰值内存和每页耗时；后续同数据退化 >20% 必须解释 | 固定 i7-14650HX/Python 3.11.16、16 输入 ×3 串行轮次；含原生内存和 OCR，三轮产物计数一致；完整分类型基线见[记录](./docs/reviews/2026-09-30-p1-full-closure.md) |

TEDS 不再是 P1 主路径硬门：结构化 HTML 的 DOM 本身就是来源结构，TEDS 接近 1 不能反映定位、表头或来源错误。若未来引入独立 OCR/表格重建模型，只在该模型的人工结构真值集上单独报告 TEDS，不与结构化主路径混算。主要科目数值正确性属于 P2。

#### 简历可写点

"表格感知的文档解析流水线：结构化申报源主路径 15/15 定位三大表、`header_path` 覆盖 91%（`other` 表 97%），
PDF 回退路径 93.1% 被质量闸门拦下、失败不再静默；切片粒度可回溯至单元格（PDF）或 `ordinal` + (row, col)（HTML）。"

> 2026-09-22 改：原句写"TEDS 0.9x + 跨页表格自动合并"，**两项都未实现/未测量**
> （TEDS 从未计算，跨页合并样本实测触发 0 次，见 [TODO 5.1 / 5.2](./TODO.md)）——
> 简历口径必须和退出标准同源，改为上面这句可复核的表述。

#### 风险与对策

| 风险 | 对策 |
|---|---|
| **表格是最大不确定性**，无框表/扫描件效果差 | 已完成前置验证（[ADR-0014](./docs/adr/0014-structured-table-extraction-first.md)）：主路径改为结构化申报源（命中 14~15/15），PDF 与扫描件明确标注 best-effort 并单独统计指标 |
| **抽取失败是静默的**（`find_tables` 总返回"表"，只是切错） | 质量闸门：每次抽取输出 `is_rectangular` / `numeric_ratio` / 有效列范围；低质量结果标记后不参与指标抽取。这条是硬要求，不是优化项 |
| 锚点词表覆盖不足导致"表在但定位不到" | 词表从真实样本生长（先 grep 再定）；归一化弯引号与不可见空白；A 股样本复测（见 [TODO](./TODO.md)） |
| 不同年份/不同公司报表格式差异大 | 评测集覆盖 3 个行业 × 2 个年份，先做深不做广 |
| AGPL 许可（个人项目可接受，但要划清边界） | 在 README 与 ADR-0008 显式声明 AGPL 依赖；若未来需闭源分发，回退为 `pypdfium2` + `pdfplumber`（已记录为回退方案，接口层需保持可替换） |

#### 借鉴来源

Luna-AI 的 `app/rag/chunker.py`（多策略切片、语义/段落/Token 三种粒度）与 `app/rag/unicode_guard.py`（防乱码/防 Unicode 截断）。**这两个是纯文本场景，你需要在此基础上加表格维度，这是超越点。**

---

### Phase 2 — 结构化事实层与口径模型（Facts）⭐

**档位**：**S（项目技术壁垒）**
**预估**：2 周
**前置**：P1——**注意这里是有意的顺序：先建立"可信数字从哪来"，再做检索。**

#### 目标

把数字从"文本里的字符串"变成**带口径的、可交叉验证的、可 SQL 查询的事实**。

这是整个项目最脏、最难、也最有价值的一层。市面上 90% 的"财报分析 Agent"跳过这一层，所以它们的数字经常是错的。

#### 任务清单

- [x] 定义指标字典 `metric_dict`（当前 83 个科目）：
  - 覆盖三表主要科目 + 常用比率（毛利率、ROE、周转天数、有息负债率…）
  - 每个指标含：`metric_code`、中英文名、别名列表、报表归属（BS/IS/CF）、`calc_formula`、默认单位
- [x] **事实抽取双通道 + 冲突消解**：
  - 通道 A：表格规则匹配（基于 `header_path` + 指标别名精确/模糊匹配）
  - 通道 B：LLM 结构化输出（Pydantic 强校验）
  - 冲突时以通道 A / 交叉验证为准，并记录 `chosen_reason`
- [x] **口径三元组建模**（核心）：
  - `scope`：合并 / 母公司
  - `period_type`：FY / Q / 期末余额 / 期间发生额 / 平均
  - `unit + scale`：元 / 千元 / 万元
- [x] 时间轴归一：`period_end` 统一为 `date`；区分点时与期间并校验起止日
- [x] **XBRL 交叉校验（美股）**：
  - 从 `data.sec.gov/api/xbrl/companyfacts/CIK##########.json` 拉官方事实（需带 `User-Agent`）
  - 与 PDF 抽取结果做 exact match / 容差比对（容差 = `1e-6 × max(|a|,|b|)`）
  - 输出 `fact_confidence` + 差异报告（这是**独立可信的第二来源**）
- [x] A 股二次校验通道：交易所 / 巨潮快照、SSE XBRL 与 `akshare` 探针；阶段覆盖率仍由评测裁决
- [x] **基础勾稽与派生计算（确定性）**：
  - 资产 = 负债 + 所有者权益
  - 三表联动：净利润 ↔ 经营活动现金流起点；期末现金 ↔ 现金净增加额
  - 表内小计 / 合计一致性（`header_path` 相同前缀求和）
- [x] **冲突消解优先级**：XBRL / 官方数据 > 审计后报表 > 附注明细 > 管理层讨论与分析
- [x] `facts` / `fact_gaps` / `metric_dict` / `entities` / 外部事实表与约束索引
- [x] **事实写入由 Facts Committer 统一落盘**：验证源格原值、完整事实身份与并发裁决
- [x] 自建并正式验收年度核心事实集：完整标签、人工审批与首次未见退出门均由 [v5 正式验收](docs/reviews/2026-10-04-p2-core-v5-first-run.md)关闭；原版、修订审批与各次失败/回归快照继续保留。季度、港股和附注扩展独立验收。

#### 交付物

- `query_facts(entity, metric, period, scope)` 可用
- 差异报告可导出（XBRL vs PDF 抽取）
- 口径覆盖度报告（哪些 fact 缺口径，缺的直接标记不可用于结论）

#### 退出标准

P2 使用冻结的 `p2-gold-v1`：20 份年度报告（SEC 10 份、A 股 10 份，覆盖至少 3 个行业和 2 个报告期），每份至少标注 20 个核心事实，总计不少于 400 个 gold item；按文档划分 20% holdout。季度报告、港股和附注作为独立扩展集报告，未进入 manifest 前不得混入核心分母。

三个主指标必须同时报告：

- `returned_precision = match / (match + mismatch)`：系统返回值里有多少正确；
- `coverage = (match + mismatch) / 全部 gold item`：有多少目标被系统实际回答；
- `end_to_end_exact = match / 全部 gold item`：把 `no_data` 算失败后的真实完成度。

| 门 | 通过线 | 当前状态（2026-10-09 核对；成绩见封存记录） |
|---|---|---|
| 金标准完整性 | ≥400 个 item 全部有人审标注值、实体、scope、期间、单位、来源和可用性；holdout 在调参前冻结 | v5 完整标签、审批、文档划分与首次未见前置门已通过；见[正式验收](docs/reviews/2026-10-04-p2-core-v5-first-run.md) |
| 核心事实质量 | `returned_precision ≥99%`、`coverage ≥96%`、`end_to_end_exact ≥95%`；SEC/A 股两个切片各自 `end_to_end_exact ≥93%` | v5 同一候选的三指标及 SEC/A 股切片门均正式通过；旧 v4 incomplete 运行仍按原结果封存 |
| 扩展指标筛查 | 所有非核心指标单独报上述三项，不得用高返回项精确率掩盖 `no_data` | 季度、港股、附注及更广官方来源覆盖仍开放；历史定位数据见 [TODO P2](TODO.md)，不混入年度核心成绩 |
| 零容忍错误 | 源格值不一致、跨实体、跨 scope、期间身份错误、非有限金额、scale 相差 ≥1000 倍均为 0 例 | v5 严重口径错误与全返回事实来源审计均通过；见同轮正式验收记录 |
| 可追溯性 | 100% 已提交事实可解析到 `source_cell_id` 或版本化外部事实；PDF 用页码+bbox，HTML 用 table ordinal+row/col | v5 全返回事实的来源审计通过；各事实来源与原格核验见正式验收证据 |
| 第二来源 | 至少 100 个有官方双来源的 item；归一后相对容差内一致率 ≥99%，差异必须分类为重述/舍入/来源冲突/抽取错误 | v5 官方双来源数量与容差一致率门通过；来源冲突仍保留在原分母和分类中 |
| 提交与重放 | 同一输入重跑新增 active fact =0；并发提交无重复 active identity；冲突和 gap 计数可重建 | v5 同轮报告重放、缺口账目、回滚及严格真库检查通过 |
| PDF 拒收 | `p1-core-v1` 中所有已知碎裂表不得产生可推理 fact；健康表事实不因闸门被误删超过 5% | 已冻结健康/碎裂表真值；v5 规则与接地 LLM 两通道硬门通过 |

`no_data` 只有在 gold manifest 运行前已标为来源确实不可用时才能记为 `unscored`；运行后发现抽不到而临时移出分母，属于验收失败。

年度核心已于 2026-10-04 通过 v5 首次正式退出门；此前修订2/v3/v4 的失败与 incomplete
运行保持封存。上表更新当前状态，精确数字只引用正式验收记录，本次未重跑业务评测。

#### 简历可写点

"数值可信层：XBRL/官方数据交叉校验 + `scope×period×unit` 口径三元组建模；在冻结金标准上同时报告返回项精确率、覆盖率和全分母 exact，口径缺失事实自动隔离。"

#### 风险与对策

| 风险 | 对策 |
|---|---|
| **口径映射是脏活，容易陷入无穷适配** | 只支持 3~5 家标的公司做深，评测集聚焦；口径映射表设计为可扩展配置而非硬编码 |
| SEC XBRL 的 concept 与中文科目名对不上 | 维护 `concept_map` 映射表（如 `Revenues` ↔ 营业收入），先覆盖 30 个核心 concept |
| 容差判定过严导致误报差异 | 用相对容差而非绝对容差；四舍五入差异单独归类为 `rounding_diff` |

#### 借鉴来源

- Luna-AI `agent/` 中大量使用 **Pydantic 强校验结构化输出**（如 `agent/schemas/`）
- Luna-AI 的"长期记忆写入必须经控制面 commit"原则 → **同构映射为"事实写入必须经 Facts Committer"**
- 差异点：Luna 不需要"数值交叉校验"，这一层是本项目独有的技术壁垒

---

### Phase 3 — 混合检索子系统（RAG）

**档位**：C（有含金量但同质化，**不要把它当项目卖点**）
**预估**：1.5 周
**前置**：P1（切片就绪）。**可以在 P2 完成前并行开发，但对外表述时必须强调它服务于 P2。**

#### 目标

给定一个 query + 口径约束，返回**带原文坐标的、经过充分性评估的**证据包。

#### 任务清单

单跳工程链路已落地；证据充分性评估已有实现，默认未校准时返回 `score_uncalibrated / insufficient`。
多跳改写与通用编码防护仍按各自任务跟踪，不能用单跳代码完成代替业务验收。

- [x] Lexical 通道（pg_jieba + `tsvector` + GIN + PG ranking；不是严格 BM25，见 [ADR-0030](./docs/adr/0030-p3-fts-environment-and-persistence.md) 方案 A：全项目统一带 pg_jieba 的 PG 16 镜像与 generated column，禁止按环境回退）：查询分词 → `tsvector` 查询 → 排名
- [x] 向量原语：BGE-M3 客户端、批量校验、pgvector HNSW（cosine）、候选缺额告警
- [x] 向量检索应用服务：查询分析、文档/模型作用域、EvidenceBundle 组装
- [x] 融合：**RRF**（`score = Σ 1/(60 + rank_i)`），权重可配置
- [x] 重排原语：`Qwen/Qwen3-Reranker-8B` 客户端（备选 4B）、候选与响应契约校验
- [x] 重排接入检索服务：四路去重 → RRF 全量评分 → **RRF Top-100**（first-stage ranking）→ 同次 top-10 → top-8 交付，失败时显式降级到融合排序（[ADR-0029](./docs/adr/0029-p3-evidence-bundle-contract.md)）
- [x] **表格行级检索独立通道**：`table_row_chunk` 单独检索（数值/表格类问题命中率显著更高）
- [x] **结构化通道优先**：`query_analysis` 先做确定性路由，能走 SQL 的绝不走向量检索（首轮已落地：`app/rag/query_analysis.py` + 按 `allowed_doc_ids` 过滤的 Facts SQL；四态路由与数值载体不变量测试通过）
- [x] `query_analysis` 节点（确定性部分）：
  - 意图分类：事实查询 / 文本证据 / 计算 / 对比
  - 要素抽取：指标、期间、口径、对比对象
- [ ] **条件性增强：多跳 agentic 检索**（只有单跳错误分析证明需要且消融有 ≥5pp 增益时保留）：
  - `evidence_evaluate` 判定充分性（覆盖度 / 置信度 / 冲突）
  - 不足 → `query_rewrite` 拆解重查 → 回到检索
  - 受 `RetrievalBudget` 硬约束：**轮次 ≤ 3，工具调用 ≤ N**
- [x] `EvidenceBundle` 结构（[ADR-0029](./docs/adr/0029-p3-evidence-bundle-contract.md) 已采纳契约）：带类型 item（fact/calc/table/narrative）+ 多 source fragment/locator + Decimal 答案数值槽（仅 committed_fact / deterministic_calc / table_cell 三种载体）+ 四态 sufficiency × 三态 retrieval_health 双轴 + `manifest_ref`/`evaluation_schema_ref`
- [ ] 编码与乱码防护（借鉴 luna 的 unicode_guard 思路，自实现）
- [ ] 检索评测：人工标注 200 条 query-证据对，计算 Recall@5 / Recall@10 / MRR / nDCG

**实施顺序**：先完成 SQL/结构化优先 + Lexical（pg_jieba）/向量/RRF 的单跳基线，并冻结一版 200 条评测集；
只有当错误分析证明主要缺口来自跨段证据、且单跳 Recall@10 达到基线门槛后，才实现多跳改写。
多跳不再是 P3 默认前置项，避免在没有基线时用复杂编排掩盖召回问题。

#### 交付物

`POST /retrieve` 返回带坐标的证据包；检索评测报告（含分意图类别的指标）。

#### 退出标准

P3 使用 `p3-retrieval-v1` 的 200 条查询：60 条可由 facts/确定性计算回答、100 条单跳证据查询（50 条表格、50 条叙述文本）、40 条多跳诊断题；至少 20% 按文档划为 holdout。每条查询标注允许的目标文档、正确路由和一个或多个证据 ID。

| 门 | 通过线 | 当前状态（2026-10-10 核对） |
|---|---|---|
| 评测集 | 200 条全部有 query、意图、目标文档、gold evidence 和 holdout 标记；同义改写不得跨 train/holdout 泄漏 | Gold schema/validator 和公开真实 pilot 已交付；正式题集、生产 binding 与隔离尚未冻结 |
| 结构化路由 | 60 条 facts/计算题路由准确率 ≥98%；任何可由 facts 回答的数值都不得由自由文本生成 | 确定性 query analysis、Facts/计算路由与数值载体防线已实现；正式固定题集路由指标未测 |
| 单跳召回 | 100 条单跳题整体 Recall@10 ≥90%、MRR ≥0.70；表格子集 Recall@5 ≥85%；任一市场/语言切片 Recall@10 ≥85% | 四路检索、RRF、重排与原文回查已接通；完整正式题集的召回与排名指标未测 |
| 作用域隔离 | 有 `doc_id` 约束的查询 top-10 跨文档污染 =0；模型/embedding 版本不匹配必须显式失败 | 文档范围与模型契约已有服务级代码/回归；正式题集的作用域污染门仍待验收 |
| 降级 | embedding/rerank 各 20 次超时、429、5xx 和坏响应注入均返回显式 degraded 结果或受控错误；不能静默换模型/维度 | 服务已组装，通道故障隔离、显式降级与受控失败已有回归；完整冻结故障注入矩阵仍待验收 |
| 性能与成本 | 在固定硬件/服务版本上记录 3 次运行的 P50/P95、候选数、token/费用；后续退化 >20% 必须解释 | 已有[公开生产 pilot](docs/implementation/2026-10-06-p3-task01-bootstrap.md)及预算提议；完整固定负载性能验收与费用聚合尚未完成 |

**多跳不是 P3-core 的默认硬门。** 只有错误分析证明单跳的主要缺口确实来自跨段证据时才实现。若实现，则在 40 条多跳诊断题上必须相对最佳单跳 Recall@10 提升至少 5 个百分点，并在 `≤3` 轮内 100% 终止、0 次预算超支；达不到增益就删除多跳路径，不能靠“更复杂”通过验收。

2026-10-10 已完成 [24 份公开报告生产摄入和实库核验](docs/implementation/2026-10-10-p3-public-corpus.md)，67,842 个切片全部向量化，正例绑定 157/160、负例前提 37/42。[公开工程预验收](docs/implementation/2026-10-10-p3-public-preaccept.md)同轮实测 202/202 请求，路由 74/160、可验证交付来源组 27/203、12 条负例错误返回数值；业务未通过。此为公开开发测量，未关闭上表任何正式退出门，未运行私有 Holdout 验收。

随后完成[数值变换误答修复](docs/implementation/2026-10-10-p3-numeric-request-fix.md)：同轮 202/202 请求，12 条错误数值全部消除、42/42 负例无数值，状态匹配 36/42；53 定向及 2,506 单元通过。正例路由 74/160、交付来源组 28/203，表格/双期/组合路由和来源上下文仍待修复；原基线保留，正式退出门仍开放。

后续[公开路由及计算交付修复](docs/implementation/2026-10-10-p3-routing-fix.md)最终同轮 202/202 请求，意图与路由 160/160、负例无数值 42/42、状态 36/42、计算精确匹配 9/11；463 定向及 2,701 单元通过。来源组仅 38/203，实际两条计算拒答来自 year 精度；来源上下文、定位/Calc 适配、组合双需求及正式门仍开放，未运行私有 Holdout。

随后完成[真实来源上下文及部分定位适配](docs/implementation/2026-10-10-p3-source-context-fix.md)：同轮 202/202 请求，来源组 77/203、完整来源题 59/160，新增 34、退步 0；意图/路由 160/160、负例无数值 42/42、实际计算精确 9/11。370 定向及 2,720 单元通过，原 corpus 保持；剩余期间文字/PDF 字形、Calc 适配、组合双需求、期间精度及正式门仍开放。

2026-10-11 完成[Calc 版本与具名输入来源适配](docs/implementation/2026-10-11-p3-calc-adapter-fix.md)：旧 202 条真实交付独立重计分，9/9 已交付 Calc 通过资格及 Decimal 重算，计算来源组 8/22；总来源组 85/203、完整来源题 63/160，新增 4、退步 0。107 定向及 2,828 当前工作树单元通过，完整公开 corpus 前后保持。新版摄入依赖与原生产收据有差异，守卫仍拒绝 ingestion_dependency_changed_since_production；本轮没有新检索、延迟或模型调用，下一步先对齐新版生产语料与收据再重跑当前完整候选。剩余期间文字/PDF 字形、组合双需求、year 精度、不可比期间及正式门仍开放。

随后完成[摄入生产收据误签修复](docs/implementation/2026-10-11-p3-ingestion-provenance-fix.md)：真实旧报告记录的驱动回放复现“保留 24、解析 0，却签新版生产完成”，改为注册只读空业务库预检，已有文档/保存去重竞争及执行中源码变化均拒绝。真实公开库正确拒绝且完整 corpus 保持；135 定向、2,856 单元及摄入任务/冗余索引 9 条实库测试通过，开发库原业务/结构完整指纹前后保持，临时 schema 遗留 0。原用户工作区改动保留；新版目标重建、独立绑定、当前候选重跑及 P3 正式条件仍待完成。

用户随后批准公开重建，[新版目标与空库](docs/implementation/2026-10-11-p3-public-rebuild-bootstrap.md)已在 CentOS 同一公开实例建立：fintrace_eval_20261011_v2、固定新 revision、独立运行角色，3 次实际 SQL 拒绝与 2 次旧账号连接权限限制通过；63 定向及 2,866 单元通过，原公开 corpus 保持。后续真实生产、合法向量复用/新生成、独立绑定及当前候选 202 请求仍待执行。

随后[24 份报告真实重摄入](docs/implementation/2026-10-11-p3-public-reingestion.md)完成：冻结生产源码逐份实际解析并新建记录，67,842 切片、2,670 事实；原件和 L1 数量保持，少的 21 条均为 Meta 旧库缺币种事实，当前拒写并记录 7 个缺口。新语料补向量、绑定、负例前提与新版 202 请求继续开放，旧库/Gold/历史结果保持。

[新版公开向量与运行绑定核对](docs/implementation/2026-10-11-p3-public-vector-binding.md)随后完成：58,840 条严格复用及独立回读全通过、9,002 条真实 API，67,842 切片向量全覆盖；157/160 题绑定、37/42 负例前提，原 3/5 缺口保持。27 定向及 2,893 当前工作树单元通过；原公开完整指纹保持，映射/真实 API/绑定/原始质量门无损归档。新版 202 真检索与正式条件继续开放。

新版首轮 202 请求执行成功，来源组 87/203、完整题 65/160，但发现 3 个异步非空词法降级。[score 结果列映射修复](docs/implementation/2026-10-11-p3-lexical-score-fix.md)已完成：5 条真实失败回归、修复后 37 定向含 2 真库及 2,896 单元通过；查询 SQL 与词法 v1 保持，生产收据不改签，仅检索层差异登记。首轮原始证据保持，修复后全部 202 复测仍待执行。

[新版公开最终 202 实测](docs/implementation/2026-10-11-p3-public-v2-preaccept.md)完成：202/202、错误/降级 0，来源组 87/203、完整来源题 65/160，意图/路由 160/160，负例无数值 42/42、状态 36/42，计算精确 9/11；4,088 个交付片段范围与新库完整指纹前后保持。原生产收据及 Gold 不改签，当前候选仅检索层 score 映射差异；24 份实际重建与向量全覆盖已完成，剩余绑定/语义、来源交付、year 精度/不可比期间及正式协议/校准/私有门继续开放。

#### 简历可写点

"结构化优先的混合检索（Lexical（pg_jieba）+ 向量 + RRF + 重排）：在 200 条冻结评测上报告路由准确率、Recall@10、MRR 与表格 Recall@5；多跳仅在相对单跳有实测增益时启用。"

#### 风险与对策

| 风险 | 对策 |
|---|---|
| **多跳检索容易失控**（无限改写、成本爆炸） | 预算硬上限 + 每轮必须产出"新增证据"否则终止 |
| 过度投入 RAG 调优（边际收益递减） | 给 P3 设定硬时间盒 1.5 周，到点即冻结，把精力还给 P2/P4 |

#### 借鉴来源

Luna-AI `app/rag/`：`hybrid_retriever.py`（混合召回）、`bm25_retriever.py`、`unicode_guard.py`、以及"动态 RAG 路由（Search / Modular / Agentic）"的分层思想。**你的超越点：加入表格行级通道与结构化优先路由。**

---

### Phase 4 — LangGraph 编排内核（双层动态 DAG）⭐

**档位**：**A（系统工程硬实力，面试主要战场）**
**预估**：2 周
**前置**：P0。可与 P2/P3 并行。

#### 目标

先搭出**线性、单 worker、PostgreSQL 持久化**的可恢复状态机，通过崩溃恢复后，再演进为
"固定图 + Plan 列表 + Cursor 指针"的双层动态 DAG。恢复正确性优先于并行度。

#### 核心洞察（本项目最重要的借鉴）

```
动态 DAG = 固定 Graph（节点集合不变） + Plan（任务列表，可变） + Cursor（执行指针）
其中每个 State 的执行 = 固定子图 + Step 列表 + StepCursor
```

**为什么这样设计**：如果用 `while` 循环在单个节点内跑完整个 Plan，那么整个 Plan 执行就是一次不可分割的节点调用，拿不到步骤边界。拆成真实节点后会获得明确的持久化时机，
但断点恢复仍需要数据库状态、事务、lease、幂等和外部调用对账，不能把框架 checkpoint
当成“免费正确性”。

> 这一条是本项目在面试中最值得展开的工程洞察。参考实现：`reference/Luna-AI/backend/ai-service/app/workflow/dag/engine.py` 开头的注释。

#### 任务清单

**P4-A：最小持久内核（必须先完成）**

- [ ] PostgreSQL 迁移：`runs`、`run_steps`、`run_events`、`budget_ledger`；状态与事件同事务写入
- [ ] 单 worker lease + fencing token；孤儿 run 只在 lease 过期后可被 CAS 接管
- [ ] 线性 Plan/Cursor 执行器：每步开始、成功、失败与 checkpoint 都有稳定事务边界
- [ ] SSE 使用 `run_events.event_id` 支持 `Last-Event-ID` 重放；Redis Pub/Sub 只负责唤醒
- [ ] 预算先原子 `reserve`、调用后按真实用量 `settle/release`；并发时不得超支
- [ ] `kill -9` 集成测试：在领取后、外调前、外调后/本地提交前、提交后四个窗口注入崩溃

**P4-B：在 P4-A 通过后增加动态图能力**

- [ ] `DueDiligenceState` 定义，字段至少含：
  - run 元数据（`run_id` / `trace_id` / `target_entity` / `peer_set`）
  - `goal`（锁定后只读）
  - `plan: list[State]`、`cursor: int`
  - 当前 State 的 `steps: list[Step]`、`step_cursor: int`
  - `evidence_pool` / `hypotheses` / `findings`
  - `budget` / `errors` / `events`
- [ ] **外层主图**节点：
  `run_init` → `ingest_gate` → `entity_resolve` → `goal_lock` → `plan_generation` → `cursor_router` ⇄ `state_executor(子图)` → `state_evaluate` → （`cursor_advance` | `plan_replan`）→ `final_verify` → `report_generation`
- [ ] **Executor 子图**节点：
  `skill_screening` → `step_plan` → `step_cursor_router` ⇄ `step_executor` → `step_evaluate` →（`step_retry` | `step_merge`）
- [ ] **路由函数纯函数化**：`route_by_cursor` / `route_by_step_cursor` / `route_by_eval`，不碰 IO，**可独立单测**（借鉴 Luna `dag/nodes/cursor_router.py` 的做法）
- [ ] **Checkpoint 单一真相**：图状态和步骤状态都在 PostgreSQL；可采用
  LangGraph `AsyncPostgresSaver` 作为序列化实现，但必须与 `runs/run_steps` 约定唯一恢复游标
- [ ] **恢复接口**：`POST /runs/{id}/resume`，从断点继续
- [ ] **稳定动作键**：`run_id + logical_step_id + operation + canonical_request_hash`；
  序号不参与身份，状态支持 `running/succeeded/failed/unknown`，恢复时先对账再决定是否重试
- [ ] **BudgetTracker 三维预算**：token / 工具调用数 / 重规划次数，账本持久化且 reserve/settle 原子
- [ ] **Goal-Stable / Plan-Mutable**：
  - `goal_lock` 之后 `goal` 字段进入只读（在 state 层做写入断言）
  - `state_evaluate` 失败 → `plan_replan` 生成**修补步骤插入 Cursor 之后**，不重排已完成步骤
- [ ] **Prompt 模板注册与版本化**：`prompt_templates` 表 + Jinja2 渲染 + 内容 hash 版本（借鉴 Luna `prompt/simple/` 的目录化组织方式）
- [ ] 事件总线：事务内写 PostgreSQL outbox/run_events → 提交后 Redis 通知 → SSE 从 PG 重放
- [ ] **五条路径单测**（用 FakeLLM）：`pass` / `fail→replan` / `budget_exhausted` / `checkpoint_resume` / `approval_suspend`

#### 交付物

`POST /runs` 起任务 → SSE 可见状态流转 → `kill -9` → `resume` 续跑成功。

#### 退出标准

P4 分两次验收。P4-A 未通过前不得启用 P4-B 的并行或动态重规划。

**P4-A：持久线性内核**

| 门 | 通过线 |
|---|---|
| 真实崩溃恢复 | 领取后、外调前、外调成功后/本地提交前、提交后四个窗口，各执行 10 次独立进程 `kill -9`/强制终止；40/40 恢复到与无崩溃基线相同的最终状态和结果 digest |
| 状态一致性 | 每次运行的 `runs`、`run_steps`、checkpoint、`run_events` 和预算账本可互相重建；非法状态迁移 0 例；已提交步骤不倒退 |
| lease/fencing | 50 轮双 worker 同时抢占中，每个 step 最多一个有效 owner；旧 fencing token 的回写 100% 被拒绝 |
| 原子预算 | 10 个并发 worker 共执行至少 1,000 次 reserve/settle/release；余额从不为负、从不超上限，账本重放后的余额与快照完全一致 |
| SSE 重放 | 生成 1,000 个事件并在 20 个断点重连；每次查询只返回 `event_id > Last-Event-ID`，顺序严格递增、0 丢失、单次响应 0 重复 |
| 外部不确定性 | “供应商成功、本地提交前崩溃”无法确认时必须进入 `unknown`；L2/L3 不自动重放，可查询供应商时先对账 |

**P4-B：动态图能力**

| 门 | 通过线 |
|---|---|
| 五条核心路径 | `pass`、`fail→replan`、`budget_exhausted`、`checkpoint_resume`、`approval_suspend` 的确定性测试全部通过，每条至少覆盖成功与一个失败变体 |
| Goal-Stable | `goal_lock` 后所有直接写、重规划写和恢复写尝试均被拒绝；0 次目标漂移 |
| Plan-Mutable | 修补步骤只能插入当前 cursor 之后；已完成步骤的稳定身份、输出 digest 和顺序保持不变 |
| 预算收敛 | 重规划、工具和 token 任一预算耗尽后不再发生新消耗；所有测试在声明上限内终止 |
| 动作身份 | 同一稳定动作键不能被两个 worker 同时执行；不把本地唯一键表述成外部 exactly-once |

验收报告必须保存每次强制终止的窗口、进程号、恢复决策和最终 digest。模拟抛异常的单测只能作为补充，不能替代真实进程终止。

#### 简历可写点

"设计并实现 Goal-Stable / Plan-Mutable 双层动态 DAG：固定图 + Plan/Cursor 提供步骤边界，
PostgreSQL 持久状态与事件、lease/fencing、原子预算账本和 unknown 对账协议共同保证崩溃后可解释恢复。"

#### 风险与对策

| 风险 | 对策 |
|---|---|
| LangGraph 版本 API 变动导致返工 | **锁定版本**；图构建集中在 `graph_factory.py`；节点实现与图拓扑解耦 |
| 状态字段膨胀成"万能字典" | `DueDiligenceState` 分区块（run / plan / evidence / finance），每区块有明确 owner |
| 恢复时并行步骤重复执行 | P4-A 先禁并行；P4-B 用 PG step 状态、lease/fencing 与稳定动作键，再覆盖 crash-during-parallel |

#### 借鉴来源

- 动态 DAG / Plan + Cursor：`app/workflow/dag/engine.py`
- 路由纯函数：`app/workflow/dag/nodes/cursor_router.py`
- 预算控制：`app/workflow/dag/budget.py`
- 并行 checkpoint：借鉴粒度思想；持久真相改为 PostgreSQL，不照搬 Redis TTL
- 图工厂 + 节点注册表分离：`app/workflow/graph_factory.py`、`app/workflow/registry.py`

> **降级说明**：Luna 的 `worker_pool.py` + `ready_queue.py` 是自研并行调度器。你的 MVP **不需要自研调度器**——直接用 LangGraph 的并行分支 + `state_join` 即可，把自研调度留到有余力时再说（见 P8 可选增强）。

---

### Phase 5 — 尽调业务节点与规则引擎

**档位**：**S + B**（S 的"确定性内核"在这里落地，B 的财务深度在这里体现）
**预估**：1.5 周
**前置**：P2 + P3 + P4

#### 目标

把"可信数字 + 证据检索 + 状态机"组装成一条**真正的尽调流水线**，产出端到端报告。

#### 默认 Plan 模板（8 个 State）

| # | State | 内容 | 依赖 |
|:---:|---|---|---|
| S1 | 文档结构定位 | 定位三大报表 / 附注 / 审计意见 / 管理层讨论 | — |
| S2 | 核心事实抽取与校验 | 调用 P2 的 Facts 流水线 + XBRL 交叉校验 | S1 |
| S3 | 勾稽与内部一致性检查 | 确定性规则校验，产出 `consistency_findings` | S2 |
| S4 | 同业对标 | peer set 选取 + 可比公司数据 + 分位数计算 | S2 |
| S5 | 异常检测 | 规则引擎扫描 → 生成 `hypotheses` | S3, S4 |
| S6 | 异常归因 | 对每个 hypothesis 做多跳检索 + 证据评估 | S5 |
| S7 | 风险分级与排序 | 严重度 × 证据强度 × 影响面 | S6 |
| S8 | 报告与引用清单生成 | 结构化报告 + 全量数字锚定校验 | S7 |

> S5→S6 之间是典型的 **Plan-Mutable 触发点**：某个 hypothesis 证据不足时，插入"补充检索"步骤而非重跑整个 State。

#### 任务清单

- [ ] **确定性规则引擎 `rules/`**：规则 = 声明式定义（YAML 或 Python dataclass），每条规则声明「触发条件 + 所需证据类型 + 严重度基线」
  - **勾稽类**：资产=负债+权益；三表联动；小计合计自洽
  - **异动类**：收入增长与经营现金流背离；毛利率偏离同业 P75/P25；应收账款周转天数同比恶化；存货周转下降；商誉/净资产超阈值；其他应收款异常；有息负债与财务费用不匹配
  - **治理类**：审计意见类型；关联交易占比；会计政策/估计变更；非经常性损益占利润比
  - > 先做 **12~15 条高价值规则**，评测驱动迭代，**不做大而全**
- [ ] **Hypotheses 生命周期管理**：
  - `open` → `confirmed`（证据支持）/ `low_confidence`（证据不足）/ `rejected`（被证伪）
  - 每次状态变更写一条 `evidence` 记录（含支持/反对、权重、来源）
  - **关键**：`rejected` 必须留下"为什么排除"的记录——这是可解释性的核心资产
- [ ] 同业对标：peer set 生成策略（行业分类 / 规模 / 商业模式）+ 数据获取 + 分位数计算，**全部走确定性代码，LLM 不参与数字计算**
- [ ] 报告生成：
  - 结构化模板：结论 / 证据 / 影响 / 建议
  - **每条结论强制挂至少一条 citation**
  - 无证据的结论 → 自动降级为"待核实"而非删除（保留信息同时不越界）
- [ ] **报告级数字锚定全量校验**：报告中所有数值过一遍 Grounding 校验器
- [ ] 端到端集成测试：3 份真实年报 → 完整报告

#### 交付物

一份端到端尽调报告（Markdown + JSON），**每条 finding 可点击跳回原文坐标并高亮**。

#### 退出标准

P5 使用 `p5-rules-v1`：首批 12～15 条规则，每条至少 5 个正例和 5 个负例，总计不少于 120 个标注判断；另取 10 份未参与调规则的完整年报作为端到端 holdout，并人工审阅至少 100 条 citation。

| 门 | 通过线 |
|---|---|
| 规则检测 | 宏平均 Precision ≥0.85、Recall ≥0.75、F1 ≥0.80；任何单条规则 F1 不得低于 0.65；逐规则公开 TP/FP/FN，不能只报 micro average |
| 确定性计算 | 同一 facts 快照重复运行结果与输入 fact ID 集完全一致；所有勾稽和比率 gold case exact 通过；LLM 不参与数值计算 |
| 数字锚定 | 最终报告中的金额、百分比、倍数和数量 100% 绑定 fact/cell；未绑定数字只能进入明确的 `UNVERIFIED` 区，不得出现在重大 finding 的断言中 |
| 重大结论证据 | 重大 finding 证据覆盖率 =100%，无证据重大结论 =0；人工抽检 ≥100 条 citation，引用正确率 ≥95% |
| 假设生命周期 | 至少 10 个 confirmed 和 10 个 rejected gold case；每次状态变化都有支持/反对证据和原因，终态后不能无审计改写 |
| 重规划 | 10 个证据缺失/工具失败注入 case 全部在预算内收敛；完成步骤不重跑，0 次目标漂移 |
| 端到端 | 10 份 holdout 全部产出 `completed` 或有明确缺口的 `degraded` 报告；静默缺章节、伪造补全和未记录外部失败均为 0 |

LLM-as-judge 只能作为错误筛查，不能单独决定通过。规则标签、数字锚定和 citation 正确性以人工/确定性真值为准。

#### 简历可写点

"确定性规则引擎 + LLM 归因双层架构：规则负责'发现异常'，LLM 负责'解释异常'，异常检测 F1 0.8x；假设生命周期管理（open/confirmed/rejected）使每条被排除的假设也可追溯。"

#### 风险与对策

| 风险 | 对策 |
|---|---|
| 规则设计过度工程，变成"财务软件" | 硬约束：只做 12~15 条规则；每条规则必须有对应的失败 case 才允许写 |
| LLM 归因时"过度解释"（编造原因） | 归因结论必须绑定至少 1 条 citation，且引文必须来自 `hypotheses` 关联的证据池 |
| 同业数据获取不稳定 | peer 数据落库缓存；获取失败时该 State 降级为 `degraded` 而非整体失败 |

#### 借鉴来源

- Hypothesis 的 `rejected` 留痕 ← Luna 审计回放"展示被重规划修剪掉的失效子图"的思想
- 确定性内核 + LLM 外壳 ← Luna "模型不能想写就写"，只是这里扩展到"模型不能算数字"

---

### Phase 6 — MCP 网关、风险分级与 HITL

**档位**：A（副作用治理，安全类问题的主战场）
**预估**：1 周
**前置**：P4

#### 目标

让**模型/工作流发起的外部副作用**只有一个入口，且高风险操作必须挂起等人批准。
内部摄取、事实提交和状态迁移仍由领域服务在数据库事务中完成。

#### 任务清单

- [ ] **MCP 网关作为模型外部副作用唯一入口**：注册 → schema 校验 → 风险分级 →
  稳定动作身份 → 授权与预算预留 → 执行/对账 → 结果序列化（借鉴 Luna `mcp/gateway.py`）
- [ ] **工具清单与风险分级**：

| 风险 | 工具 | 策略 |
|:---:|---|---|
| L0 | `get_document_outline`、`search_chunks`、`get_page_image`、`query_facts`、`calc_financial_ratio`、`get_table_cells` | 直接放行 |
| L1 | `fetch_sec_xbrl`、`fetch_peer_filing`、`fetch_market_data`、`search_news` | 放行 + 审计 |
| L2 | `export_report`（外发/写盘）、`import_document`（入库占存储）、`recompute_all_facts`（重跑批处理） | **需人工确认** |
| L3 | `delete_document`、`purge_run_data` | **需显式授权**；`execute_sql_write` 默认不注册 |

- [ ] `tool_calls` 状态表：参数脱敏、结果摘要（**存 digest 不存全文**）、耗时、
  稳定动作键、`pending/running/succeeded/failed/unknown/denied`、lease/fencing 与供应商回执
- [ ] **HITL 流程**：
  1. 命中 L2/L3 → 写 `approvals(status=pending)` + `tool_calls(status=pending)`
  2. 挂起 LangGraph（写 checkpoint）
  3. SSE 推 `EVT_APPROVAL_REQUIRED` 到前端
  4. 用户批准/拒绝 → 更新 `approvals`
  5. `resume(run_id, checkpoint_id)` → 继续执行（携带 `approval_id`）
- [ ] **拒绝后的硬约束**：被拒绝的工具在本次 run 内不允许被 `plan_replan` 再次提议（防止"换个说法再试一次"）
- [ ] 幂等与防重放：本地唯一索引防重复领取；供应商支持时透传同一幂等键；
  “外部成功/本地未提交”进入 `unknown`，先查询/对账，无法确认的 L2/L3 转 HITL
- [ ] `audit_logs`：应用角色 append-only + hash chain + 周期性签名链头外部锚定；
  校验脚本覆盖内容修改、尾部截断和整链替换

#### 交付物

审批流可跑通：触发 L2 工具 → 前端弹卡片 → 拒绝/批准 → 图正确挂起与恢复。

#### 退出标准

P6 使用只执行假动作的 `p6-gateway-v1`：每个风险等级至少 2 个工具，覆盖 API、workflow、replan、resume 和 replay 五条调用路径；L2/L3 测试不得触发真实外发或删除。

| 门 | 通过线 |
|---|---|
| 网关唯一入口 | 工具注册表与静态依赖检查覆盖全部模型可达工具；调用矩阵中 L2/L3 绕过授权成功数 =0，未注册工具执行数 =0 |
| 风险策略 | L0/L1/L2/L3 的 allow/audit/approval/explicit-authorization 行为 100% 符合清单；默认未知风险按拒绝处理 |
| 审批并发 | 50 轮批准/拒绝/重复提交竞态中，每个 approval 只有一个终态；拒绝后的 20 次 replan 均不能以同一或等价稳定动作键再次提议 |
| 崩溃与 unknown | 外调前、外调后/本地提交前、提交后各 10 次终止注入；可对账供应商先查询，无对账能力的 L2/L3 保持 `unknown` 并转人工；自动盲重放 =0 |
| 审计链 | 1,000 条干净链校验通过；内容修改、尾部截断、整链替换各至少 30 个变体，检测率 =100%；外部链头缺失时明确报告“只能校验链内一致性” |
| 秘密与最小记录 | 至少 100 组嵌套 credential/大结果夹具中明文秘密泄漏 =0；tool_calls 只保留脱敏参数、结果 digest 和必要回执 |
| 恢复一致性 | approval、tool_call、run_step、run_event 在恢复后指向同一稳定动作身份；孤儿状态和互相矛盾终态 =0 |

这里验证的是“授权不绕过、状态可解释、未知不盲重放”，不把任何结果描述为外部副作用 exactly-once。

#### 简历可写点

"外部动作治理：模型工具网关 + L0~L3 风险分级 + Human-in-the-loop；稳定动作键、
lease/fencing 与 unknown 对账避免崩溃后盲目重放；审计链通过外部签名链头检测修改与截断。"

#### 风险与对策

| 风险 | 对策 |
|---|---|
| 财务场景多为只读，风险分级显得"没东西可分" | **把 gating 扩展到结论侧**：报告中标记为"重大"的 finding 必须至少一条可锚定证据，否则自动降级；报告外发前强制人工签核 |
| HITL 挂起与 checkpoint 恢复配合易出 bug | 专门写 `approval_suspend` + `resume_after_approval` 集成测试，纳入 P4 的第五条路径 |

#### 借鉴来源

- `app/mcp/gateway.py`、`app/mcp/types.py`（`ToolRiskLevel` L0~L3）、`app/gating/scheduler.py` + `service.py` + `snapshot.py`
- **注意**：Luna 的 `escalation` 主要针对"系统命令执行/文件修改"这类高危 OS 操作；你需要重新设计分级语义（外发 / 批处理 / 删除），这是真实的领域适配工作，不是照搬。

---

### Phase 7 — 可观测、上下文治理与前端

**档位**：C + D
**预估**：1 周
**前置**：P4/P5

#### 任务清单

- [ ] **TraceID 全链路回放**：按 `trace_id` 还原一次尽调的完整时间线（节点输入输出、耗时、token、工具调用、审批记录）
- [ ] `run_steps` 表补齐：`input_digest / output_digest / started_at / ended_at / tokens / cost / retry_count`
- [ ] **上下文治理**：
  - 任务日志与对话上下文分离存储
  - 超长时压缩为事实摘要（**压缩必须留审计**：记录压缩前 token、压缩后 token、压缩比、被丢弃内容 digest）
- [ ] 前端（Next.js + SSE）：
  - 任务状态流转可视化（当前 State / Step / 进度）
  - **报告视图：点击数字 → 高亮原文 bbox + 跳转页码**
  - 证据面板：展示每个 finding 的证据链与假设状态
  - 审批卡片（HITL）
  - 回放页面：按 trace_id 查全链路
- [ ] 成本面板：单份报告 token 成本、各 State 成本占比

#### 退出标准

P7 用 10 个 P5 holdout run 生成 UI/回放数据，并准备 100 个有效引用（PDF 50、HTML 50）、20 个无效/已删除引用和 30 份超长上下文夹具。

| 门 | 通过线 |
|---|---|
| Trace 回放 | 10/10 run 的步骤、事件、工具、审批、token 和费用都能按 trace_id 重建；数据库计数与 UI 展示一致，缺失/孤儿事件 =0 |
| SSE/UI 恢复 | 每个 run 至少在 2 个不同事件点断线，共 ≥20 次；重连后最终状态、事件集合和服务端一致，0 丢事件；UI 按 event_id 去重 |
| 引用导航 | 100/100 有效引用可定位到正确 PDF 页+bbox 或 HTML table ordinal+cell；20/20 无效引用显示受控错误，不跳到错误位置 |
| 上下文压缩 | 30 份夹具中必须保留的 fact ID、citation ID、金额和口径字段保留率 =100%；中位 token 缩减 ≥40%；压缩前后 P5 事实/引用指标下降 ≤2 个百分点 |
| 成本核对 | 10 个 run 的 token 与费用汇总相对客户端/供应商回执误差 ≤1%；缺回执项单列，不能按 0 处理 |
| 前端最小面 | 任务流、报告、审批、回放 4 个页面在最新稳定 Chromium 的 1440×900 与 390×844 视口完成 smoke；未处理异常、永久 loading 和不可恢复空白页 =0 |
| 性能基线 | 固定环境记录首屏、SSE 更新、引用跳转和回放查询 P50/P95；后续候选退化 >20% 必须解释并获准 |

“能打开页面”不算回放完成；必须能把 UI 上的状态追溯到 PostgreSQL 事件和来源对象。

#### 简历可写点

"全链路可观测：TraceID 贯穿 + 引用坐标高亮 + 任务回放；上下文压缩带压缩比审计。"

#### 风险与对策

| 风险 | 对策 |
|---|---|
| 前端吃掉过多时间 | 明确 MVP 只做 4 个页面（任务流 / 报告 / 审批 / 回放）；引用高亮是唯一必须做精的交互 |

#### 借鉴来源

Luna-AI 的审计回放与 Context Visualizer 思路；**但砍掉 Live2D / TTS / 情绪状态机**——那是产品体验层，对简历项目的投入产出比极低。

---

### Phase 8 — 评测体系与收尾

**档位**：方法论（这一层才是"有数据支撑"的来源）
**预估**：0.5 周（评测集构建其实贯穿全程，这里只做汇总与消融）

#### 任务清单

- [ ] **评测脚本化**：`make eval` 一键跑全量评测，输出 Markdown 报告
- [ ] **消融实验**（只对已实现能力做，同一 holdout 至少 4 组；零增益/负增益也保留）：
  | 配置 | 指标 | 目的 |
  |---|---|---|
  | 完整系统 | 全指标 | 基线 |
  | − 数字锚定层 | 数值错误率 ↑ | 证明 Grounding 的价值 |
  | − 口径三元组 | 跨口径误用次数 ↑ | 证明口径建模的价值 |
  | − XBRL 交叉校验 | 事实准确率 ↓ | 证明第二来源的价值 |
  | − rerank | Recall@10 ↓ | 证明重排的价值 |
  | − 多跳检索（仅实现且达到增益门时） | 复杂 query 召回变化 | 判断该路径是否值得保留 |
  | − 规则引擎（纯 LLM） | 异常检测 F1 ↓ | **证明"确定性内核"的价值** |
- [ ] README：架构图 + 一图流 demo + 快速开始 + 评测结果表
- [ ] 3 分钟 demo 视频 / GIF（评审只看 30 秒，GIF 必须直接展示"点数字跳原文"）
- [ ] ADR 汇总：把每个 Phase 的决策记录整理成 `docs/adr/`
- [ ] 简历与问答准备：为每个 S/A 档模块准备"为什么这么设计 + 备选方案 + 代价"三段式回答

#### 退出标准

| 门 | 通过线 |
|---|---|
| 发布候选一致性 | P0～P7 所有适用硬门在同一 release candidate、同一数据集 manifest 和环境清单上通过；历史最好成绩不能拼接进本次结果 |
| 一键评测 | 从干净 checkout 执行 `make eval` 两次均成功；确定性指标、分母和逐 case 结果完全一致；远程模型/数据源评测固定版本并运行 3 次，报告均值、范围、失败率和费用 |
| 消融 | 对已实现能力至少完成 4 组高价值消融，使用同一 holdout；效果为 0 或负数也必须报告，未实现能力不得放入消融表 |
| 性能与成本 | 至少 10 份完整文档报告端到端 P50/P95、峰值内存、token 和费用；相对冻结基线退化 >20% 必须解释，不能只展示最快样本 |
| 冷启动复现 | 两个干净环境按 README 从依赖安装到 smoke 通过均 ≤30 分钟，其中至少一次由未参与实现的人执行；大模型下载和外部审批耗时单独列出，不能从记录中消失 |
| 文档真实性 | README、架构、路线图、ADR 和简历 bullet 不含占位数字；每个对外数字可链接到版本化评测报告、命令、分子/分母和原始 case |
| 已知问题 | 所有 warning、degraded case 和未支持市场/格式集中列出；阻断级问题 =0，非阻断问题有 owner 或明确“不做”决策 |

P8 是证据汇总阶段，不允许在这里临时改变前面阶段的分母或阈值。确需调整时新增数据集/标准版本和 ADR，旧结果继续保留。

#### 简历可写点

"建立覆盖来源定位、全分母事实准确率、检索召回、引用正确率、异常检测、恢复语义及端到端成本的版本化评测体系，并用同一 holdout 做消融。"

---

### 可选增强（时间富余时）

按性价比排序，不要都做：

1. **并行证据收集**（fan-out/fan-in）：S5→S6 阶段对多个 hypothesis 并行归因，展示 LangGraph 并行能力 + `state_join`
2. **反事实解释**：报告里给出"若 X 指标为 Y，则结论会变成 Z"，展示深度财务建模能力
3. **可视化图表生成**：让 LLM 生成图表**配置**（不是数字），数字仍来自 `facts`
4. **审计 hash chain + 外部签名链头的可视化验证器**：前端一键验签
5. **多语言财报**：英文 10-K 的 `concept_map` 扩展
6. **自研并行调度器**（Luna 的 `worker_pool` 思路）：仅当 1~4 都做完且你想深入调度时才做

---

## 6. 评测体系

### 核心指标与硬门

| 阶段 | 指标 | 定义 | 通过线 |
|---|---|---|---|
| P0 | 合并分支覆盖率 | 单元与真库集成追加到同一 coverage 数据 | ≥90%，且所有静态/测试门 0 失败 |
| P1 | 三大表定位率 | 正确定位的预期主表 / gold 主表 | ≥98%，任何文档不能三表全漏 |
| P1 | 表头可用性 | 有 header_path 的已分类报表 / 全部已分类报表；C 类多数值列单列 | ≥90%；C 类 ≥95% |
| P1 | 落库往返一致率 | 文本、数值、来源身份都一致的 cell / 全部 gold cell | =100% |
| P1 | PDF 闸门 | 已知碎裂表召回；健康表误拒 | 100%；≤5% |
| P2 | 返回项精确率 | match / (match + mismatch) | ≥99% |
| P2 | 覆盖率 | (match + mismatch) / 全部 gold item | ≥96% |
| P2 | 全分母 exact | match / 全部 gold item，`no_data` 计失败 | ≥95%；SEC/A 股各 ≥93% |
| P2 | 严重口径/来源错误 | 跨实体、跨 scope/期间、源格不一致、scale×1000 等 | =0 |
| P3 | 路由准确率 | 正确进入 facts/计算/检索通道的 query / gold query | ≥98% |
| P3 | 单跳检索 | Recall@10、MRR；表格子集 Recall@5 | ≥0.90、≥0.70；≥0.85 |
| P3 | 作用域污染 | doc-scoped top-10 中来自其他文档的结果 | =0 |
| P4 | 崩溃恢复 | 4 窗口 × 10 次真实终止后与基线 digest 一致 | 40/40 |
| P4 | 并发安全 | 双 owner、旧 fencing 写入、预算超支、SSE 丢失 | 均为 0 |
| P5 | 规则质量 | 宏平均 Precision / Recall / F1 | ≥0.85 / ≥0.75 / ≥0.80；单规则 F1 ≥0.65 |
| P5 | 报告可信度 | 数字锚定；重大 finding 证据覆盖；citation 正确率 | 100%；100%；≥95%（人工 ≥100 条） |
| P6 | 治理 | L2/L3 授权绕过、unknown 盲重放、明文秘密泄漏 | 均为 0 |
| P6 | 审计篡改检测 | 修改/截断/整链替换注入的检测率 | =100%，三类各 ≥30 个变体 |
| P7 | 回放与导航 | 事件/状态重建；有效引用定位；无效引用受控失败 | 10/10；100/100；20/20 |
| P7 | 压缩忠实度 | 必保 fact/citation/金额/口径字段保留；中位 token 缩减 | 100%；≥40%，P5 指标下降 ≤2pp |
| P8 | 可复现性 | 两次离线 eval 的确定性结果；两个干净环境冷启动 | 完全一致；均 ≤30 分钟 |

### 版本化评测集

| 名称 | 最小规模 | 用途 |
|---|---|---|
| `p1-core-v1` | SEC 年报 10 份、A 股完整 PDF 3 份、健康/碎裂 PDF 表各 ≥20 | 定位、表头、来源、落库、PDF 质量闸门 |
| `p2-gold-v1` | 年报 20 份（SEC 10 + A 股 10），核心事实 ≥400 | 数值、口径、覆盖率、来源和第二来源校验 |
| `p3-retrieval-v1` | 查询 200 条（结构化 60、单跳 100、多跳诊断 40） | 路由、单跳召回、作用域和多跳增益决策 |
| `p5-rules-v1` | 规则判断 ≥120、端到端年报 10 份、人工 citation ≥100 | 异常检测、报告、证据和假设生命周期 |
| `p6-gateway-v1` | 每风险级 ≥2 个假工具、五条调用路径、审计破坏变体 ≥90 | 授权、HITL、unknown、脱敏和审计链 |

所有评测集必须记录许可/来源、文件 hash、标注者、标注版本和 holdout。P2/P3/P5 至少 20% 按文档 holdout；同一文档的表、切片和改写 query 不得跨集合泄漏。

### 报告格式

每次验收报告至少包含：代码提交、dirty 状态、配置 hash、数据集版本、环境与依赖版本、完整命令、退出码、逐 case 结果、分子/分母、按市场/格式切片、P50/P95、费用、失败与 `no_data` 清单。只给一个百分比或截图不构成验收证据。

---

## 7. 风险登记册

| # | 风险 | 概率 | 影响 | 对策 | 触发信号 |
|:---:|---|:---:|:---:|---|---|
| R1 | 表格解析效果不达预期，拖垮后续所有指标 | 高 | 高 | 主路径改为结构化申报源 + 抽取质量闸门（[ADR-0014](./docs/adr/0014-structured-table-extraction-first.md)）；PDF/扫描件单独统计 | 冻结集主表定位率 <98%，或碎裂表漏拦/健康表误拒超过 P1 门槛 |
| R2 | 口径映射陷入无穷适配 | 高 | 中 | 只做 3~5 家标的；映射表配置化 | 单家公司适配超 1 天 |
| R3 | RAG 调优边际收益递减，吃掉 P2/P4 时间 | 中 | 高 | P3 硬时间盒 1.5 周，到点冻结 | 超过 1.5 周仍在调参 |
| R4 | LangGraph 版本变动导致返工 | 中 | 中 | 锁版本；图与节点解耦 | 升级后图构建报错 |
| R5 | 范围膨胀（想做财务软件全套） | 高 | 高 | 严格遵守 §2 不变量与"只做 12~15 条规则" | 新增需求不在原 Plan 里 |
| R6 | 恢复逻辑 bug 导致重复执行副作用 | 中 | 极高 | 幂等键 + 专项集成测试（含并行场景） | 审计表出现重复 `idempotency_key` |
| R7 | 前端吃掉过多时间 | 中 | 中 | MVP 只做 4 个页面 | 单页面超过 2 天 |
| R8 | 数据源（SEC / 巨潮）访问受限或格式变更 | 中 | 中 | 落库缓存 + 解析层可替换 | 抓取失败率 > 10% |

---

## 8. 简历包装模板

### 项目标题（三选一）

- 面向财报尽调的高可靠 Agent 系统（FinTrace）
- 带确定性护栏与可恢复执行的财报尽调 Agent
- 财报尽调 Agent：数值零幻觉约束下的长程可恢复任务编排

> **不要**写成"基于 RAG 的财报问答系统"——那是另一个（更浅的）项目。

### 简历 Bullet 模板

> 括号内为占位，P8 完成后替换为真实数字。**每条 bullet 都对应一个档位，面试官追问时你能往下讲三层。**

**[S] 数值可信层**
> 设计并实现财报数值可信层：以 `scope×period×unit` 口径三元组建模消除跨口径误用，并通过官方第二来源校验抽取结果；在 `p2-gold-v1` 上达到返回项精确率 (xx.x%)、覆盖率 (xx.x%)、全分母 exact (xx.x%)，口径缺失事实自动隔离。

**[S] 架构分离**
> 采用"确定性内核 + LLM 外壳"双层架构：财务规则与数值计算由确定性代码承担，LLM 只做有证据的归因；发布报告数字锚定率 (100%)，规则宏 F1 为 (0.xx)，同一 holdout 的纯 LLM 消融为 (0.xx)。

**[A] 状态机编排**
> 基于 LangGraph 实现 Goal-Stable / Plan-Mutable 双层动态 DAG，以 PostgreSQL 步骤/事件、lease/fencing 和预算账本提供恢复边界；四个真实终止窗口共 (40/40) 恢复到一致结果，0 次预算超支。

**[A] 副作用治理**
> 构建模型工具网关作为外部动作唯一入口，实现 L0~L3 风险分级与 Human-in-the-loop；
> 用稳定动作键、unknown 对账和外部签名链头实现可解释恢复与审计篡改检测。

**[B] 文档解析**
> 实现表格感知的文档解析流水线：冻结集主表定位率 (xx.x%)、表头路径覆盖率 (xx.x%)、gold cell 落库往返一致率 (100%)，所有检索切片可回溯至原文单元格或 DOM 坐标。

**[方法论] 评测**
> 建立覆盖摄取、事实、检索、报告、治理和恢复的版本化评测体系，所有比例保留分子/分母与 holdout；通过 (≥4) 组同分母消融量化已实现模块贡献。

### 面试追问预案（每模块三段式）

对每个 S/A 档模块，准备：

1. **为什么这么设计**（解决什么真实痛点）
2. **备选方案是什么，为什么不选**（证明你做过权衡，不是抄的）
3. **代价是什么**（证明你清醒，不是自吹）

例（数字锚定层）：
1. 因为财务场景里"说得通但数字错"比"答不出来"危害大得多，而 LLM 在长数字复制上错误率不可忽略。
2. 备选一是 prompt 约束（无效，概率性约束达不到 100%）；备选二是让 LLM 直接读结构化表（成本高且仍会抄错）。最终选后处理锚定校验，因为它把约束变成**可测试的不变量**。
3. 代价是报告生成需要多一轮校验、并且部分数字因无法锚定而被降级标注，损失少量信息量——这个代价我们接受，因为可靠性优先。

---

## 9. 实测记录（环境验证）

记录"针对真实环境验证过什么"，避免把"以为能跑"当成"验证过"。

### 2026-09-17 · P0 环境验证

**目标环境**：PostgreSQL / Redis 均部署在 `192.168.100.128`（由项目方提供）。

**服务器实际状况（探测所得，非假设）**

| 项 | 结果 |
|---|---|
| PostgreSQL | 16.15 (Debian 16.15-1.pgdg13+2)，账号 `postgres` |
| Redis | 6379 可连通，密码认证通过 |
| 已装扩展 | `vector 0.8.6`（pgvector）、`pg_jieba 1.1.1`、`plpgsql` |
| 可装未装 | `pg_trgm 1.6`（由 P0 迁移创建） |
| 既有对象 | 库中曾有 6 张废弃的 LangGraph 实验表（`checkpoints` / `checkpoint_blobs` / `checkpoint_writes` / `checkpoint_migrations` / `store` / `store_migrations`，属 `thread_id=1` 的 18 个检查点）。**已确认废弃并清理**，见下方"遗留风险"第 1 条 |

**验证结论**

| 验证项 | 结果 |
|---|---|
| `alembic upgrade head` 真实执行 | ✅ 版本 `20250917_1200_p0_baseline`；`dynamic_config` 表、索引、默认值、`vector`/`pg_trgm` 扩展全部就位 |
| `/readyz` 真实依赖下状态 | ✅ `database ok (9.7ms)` / `redis ok (1.2ms)` / `disk ok` / `llm degraded`（未配密钥，符合预期） |
| 动态配置覆盖（白名单内） | ✅ 写入 `logging.level=DEBUG` → 启动后生效，`overrides_applied: ["logging.level"]` |
| 动态配置覆盖（白名单外） | ✅ 写入 `app.api_prefix=/hacked` → 被拒并记 `config_override_rejected`；`/api/v1/meta/ping` 仍 200、`/hacked/meta/ping` 404，前缀未被篡改 |
| 配置快照脱敏 | ✅ 响应中 DSN 显示为 `postgresql+asyncpg://postgres:[REDACTED]@...` |
| P0 全量验收脚本 | ✅ 全部通过 |
| 启动日志 | ✅ ERROR 条数 0 |

**两处需要注意的遗留风险**

1. ~~**`postgres` 库中已有他人/历史项目的 LangGraph 表**~~ → **已解决（2026-09-17）**

   清理前发现该批表**有真实数据**（`checkpoints` / `checkpoint_blobs` /
   `checkpoint_writes` 各 18 行，同属 `thread_id=1`，`checkpoint_migrations` 已到 v9）。
   这不是空壳，因此风险比我最初判断的更具体：`AsyncPostgresSaver.setup()` 见到
   `checkpoint_migrations` 已是 v9 会**跳过建表且不报错**，而 LangGraph 按
   `thread_id` 查最新检查点恢复执行 —— 一旦 `thread_id` 撞上 `"1"`，
   就可能恢复出**另一份实验的中间状态**，症状会表现为状态字段对不上、
   cursor 指向不存在的步骤，极难联想到是数据串了。

   经项目方确认属废弃实验数据后处理：
   - 删除前导出备份到 `backend/var/backups/langgraph_abandoned_<时间戳>.json`（该目录已被 gitignore）
   - 在**单个事务内** `DROP TABLE`（6 张，**未用 CASCADE**，确保若存在预期外依赖会报错而非被静默连带删除）
   - 删除前已确认无遗留序列 / 视图 / 自定义类型，不存在孤儿对象
   - 结果：`public` schema 仅剩 FinTrace 的 `alembic_version` 与 `dynamic_config`

   **教训（值得记住）**：`checkpoint_migrations` 这类"自管 schema 版本表"会让
   `setup()` 变成静默的空操作。接入任何自带建表逻辑的组件前，都应先确认
   目标库里的同名对象是谁的、有没有数据。
2. **`pg_jieba` 的存在改变了 P3 的技术选型**（见 §3 技术选型与 P3 任务）：
   原计划"应用层 jieba 分词"是为规避扩展安装成本，现在扩展已就绪，直接用 PG 侧分词
   可以省掉一层数据搬运，且能利用 PG 的索引优化。已同步更新相关章节。

### 2026-09-17 · LLM 接入实测（DeepSeek）

**接口形态核实**（不依赖记忆，直接探测）

| 项 | 实测结果 |
|---|---|
| 站点可达性 | `GET https://api.deepseek.com/` → 401（纯 API 域名，正常） |
| `/models` 端点 | `GET /models` 与 `GET /v1/models` 均返回 **401 而非 404** → 端点存在，`/v1` 前缀有无等价 |
| 带密钥 `GET /models` | 200，返回 `['deepseek-flash', 'deepseek-v4-pro']` |
| 带密钥 `POST /chat/completions` | 200，真实生成成功（约 500~660ms） |

⚠️ **模型名与常见记忆不符**：当前标识是 `deepseek-flash` / `deepseek-v4-pro`，
而广为人知的 `deepseek-chat` / `deepseek-reasoner` **已不在列表中**。
填错模型名会直接报模型不存在 —— 这类"记忆过期"导致的配置错误，
只能靠查官方接口而不是靠印象避免。已把这条写进 `.env.example` 注释。

**两个影响后续阶段设计的发现**

1. **响应含 `reasoning_content` 字段**（连 `deepseek-flash` 也会返回，
   实测一个"只回复两个字"的提示词也产生了 17~67 字符的思维链）。
   → **P2 的结构化输出解析必须只取 `message.content`**，
   若把 `reasoning_content` 混进去做 JSON 解析，会稳定失败且原因难辨。

2. **`usage` 含 `completion_tokens_details.reasoning_tokens`，且计费**。
   → **P4 的 `BudgetTracker` 必须把思维链 token 计入消耗**，
   否则 token 预算会被系统性低估（长链推理任务上偏差可能很大）。

**故意没做的一件事**：没有把 `llm.probe_on_ready` 打开。
readiness 探针每几秒被调用一次，让探针去发外部 HTTP 请求会带来三个问题：
探针延迟受外网抖动影响而误判、对按量计费服务产生无意义开销、高频探测可能触发限流。
因此"密钥能不能用"改为显式验证：`python scripts/dev.py llm`
（校验配置 → 列出模型 → 发一次最小补全请求，同时把上面两个发现作为 WARN 提示出来）。

**关于密钥存放**：DeepSeek 密钥只写在本地的 `backend/.env`（已被 `.gitignore` 忽略，
实测 `git check-ignore` 确认）。`.env.example` 与 `config.yaml` 只放不带密钥的示例。
另：该密钥在本轮对话中被明文提供过，若对话记录会被共享，建议轮换一次。

### 2026-09-17 · 密钥防线的一次真实事故（值得留档）

**事故**：在写"密钥不要进 Git"的防线测试时，我把**真实 API 密钥当作样本值
直接写进了 `tests/test_secrets.py`** —— 而那是受 Git 跟踪的文件。
如果当时执行了 commit，密钥就已经进版本历史，只能靠轮换补救。

**发现方式**：防线测试自己跑起来时把自己扫了出来。也就是说，**如果这道检查
没有在一开始就写成"扫描受跟踪文件"的形式，这个泄漏会一直留到 push 之后。**

**连带暴露的两个"检查器失灵"问题**（比事故本身更有价值）：

| 问题 | 表现 | 根因 |
|---|---|---|
| `grep -r --exclude-dir=...` 静默漏文件 | `.env` 明明含密钥却搜不到 | 本机 `grep` 实为 **ugrep 7.8.4**，`-r` 与 `--exclude-dir` 组合行为与 GNU grep 不一致 |
| `git grep` 恒返回"无命中" | 换用 git grep 后依然漏，且看不出异常 | **仓库还没有首个 commit，索引为空** → `git grep` 无 revision 参数时只搜"已跟踪文件"，于是搜了个空集合 |

第二个问题最危险：**它让检查变成恒真的空断言**，而输出看起来和"一切干净"完全一样。
这正是"失灵的检查比没有检查更危险"的具体形态。

**最终做法**（已固化为 `tests/test_secrets.py`）：

1. 用 `git ls-files --cached --others --exclude-standard` 取"**git 会追踪的全部文件**"——
   与索引状态无关，有没有 commit 都成立
2. 加入**扫描器自检用例**：断言文件集合非空且包含已知文件、断言真密钥能被识别、
   断言占位值与 fixture 不被误判。没有这组，"检查失灵"会再次静默发生
3. 建立 **fixture 命名约定**：测试里需要"看起来像密钥"的样本时统一带 `fixture` 标记
   （如 `sk-fixtureA1b2C3d4E5f6`）。约定比逐文件开白名单更易维护
4. 扫描器自检的**样本在运行时拼接**（`"sk-" + "Zq7..."`），避免文件里出现完整密钥字面量 ——
   否则扫描器会扫到自己，结果要么测试失败、要么为了通过而放松规则（等于自废检查）

**一条通用教训**：把"检查通过"当作结论之前，先确认**检查本身有效**。
具体做法就是给检查加自检用例 —— 这也适用于其他"看起来一定没问题"的守卫。

### 2026-09-18 · 同一道防线的第二次出现：定义漂移导致静默漏检

上面那次事故之后，防线"能扫到文件"了，但**它认不出某些密钥**：

| 防线 | 模式 | 对 `sk-proj-…` 的判断 |
|---|---|---|
| 脱敏层（`redaction.py`） | `sk-[A-Za-z0-9_\-]{8,}`（允许连字符） | 是密钥 → 打码 |
| 仓库扫描（`test_secrets.py`） | `sk-[A-Za-z0-9]{20,}`（不允许连字符） | 不是密钥 → 放行 |

同一个字符串，两道防线给出相反答案，而**扫描器"无命中"与"一切干净"长得一模一样**。
这是"恒真空断言"的第二种形态：不是检查没跑，而是**检查的判据本身比事实窄**。

修法（R-08）：把密钥形态抽成**一处**定义（`redaction.SECRET_SHAPE_RE`），
扫描器直接引用同一个对象（测试断言 `is` 同一对象，而不是"等价表达式"——复制会漂移），
并加"两道防线对同一个字符串判断一致"的自检用例。

**由此得到的通用教训**：同一条约束若有**两个执行者**（这里是"识别密钥"的脱敏层与扫描器），
它们必须共享同一个定义来源。"各自实现一份、看起来等价"就是下一次静默漏检的种子 ——
这与上面第 3 点的 fixture 约定是同一个思路：把约定收敛到一处，而不是靠人记得同步。

**未验证项（需 Docker 或另行准备环境）**

- `infra/docker-compose.yml` 未实测（本机无 Docker）。注意：目标服务器若已自建
  PostgreSQL / Redis，**不需要**再起 compose，直接用 `.env` 指向它即可
- `infra/postgres/init/00-extensions.sql` 未生效（那是数据卷为空时才执行的 initdb 脚本）。
  本环境已有数据，扩展的创建由 Alembic 迁移承担 —— 这正是把扩展放进迁移的原因

---

## 附：与 Luna-AI 的借鉴对照速查

| Luna-AI 机制 | 位置 | FinTrace 用法 | 是否降级 |
|---|---|---|:---:|
| 动态 DAG（固定图 + Plan + Cursor） | `workflow/dag/engine.py` | 全套采用，作为编排内核 | 否 |
| 路由纯函数 | `workflow/dag/nodes/cursor_router.py` | 全套采用 | 否 |
| 三维预算 | `workflow/dag/budget.py` | 全套采用 | 否 |
| 并行 checkpoint | `workflow/dag/checkpoint_manager.py` | 借鉴粒度；持久状态改存 PostgreSQL | 是 |
| 图工厂 / 节点注册表分离 | `workflow/graph_factory.py`、`registry.py` | 全套采用 | 否 |
| MCP 网关 + L0~L3 | `mcp/gateway.py`、`mcp/types.py` | 采用，但重新定义分级语义（外发/批处理/删除） | 需改造 |
| HITL 挂起恢复 | `gating/scheduler.py`、`service.py`、`snapshot.py` | 采用，并扩展到"结论侧 gating" | 扩展 |
| 混合检索 + 多策略切片 | `rag/hybrid_retriever.py`、`chunker.py` | 采用，增加表格行级通道 | 增强 |
| 结构化输出强校验 | `agent/schemas/` | 全套采用 | 否 |
| Prompt 目录化 + 版本化 | `prompt/simple/` | 采用 | 否 |
| TraceID + 审计 + 回放 | `docs/system/日志、监控与审计方案.md` | 采用，审计加 hash chain 与外部链头锚定 | 增强 |
| 上下文压缩治理 | `context/compression_*.py` | 采用简化版（保留压缩比审计） | 降级 |
| 分层记忆（短期/长期） | `memory/manager.py` | **大幅降级**：财务场景记忆需求弱，只保留 run 级工作记忆 | 降级 |
| 多 Agent 协作 | Phase 15（未完成） | **不做**：单人项目做多 Agent 易成玩具 | 砍掉 |
| Worker Pool 自研调度 | `dag/worker_pool.py` | **不做**：用 LangGraph 原生并行 | 砍掉 |
| 情绪状态机 ESM | `state/`、`docs/.../工作状态机与情绪状态机方案.md` | **不做**：与本项目无关 | 砍掉 |
| Live2D / TTS / Electron | `frontend/` | **不做**：改 Next.js + SSE | 砍掉 |

---

**下一步**：P3 协议采纳、私有 61 项独立复核及 Task 5–7 公开工具已完成。宿主侧独立工程身份与实际拒绝核验已落实并留证；先完成 holdout 库 schema 对齐、私有生产 binding/21 条负例实库前提及正式封存；公开两项过滤漏失已修复，固定分母上限 112/112。v3 候选过滤须共同冻结到排序两臂，再开展排序配对、正式性能验证、校准和密封验收。P4 的前置关系与退出门保持。
