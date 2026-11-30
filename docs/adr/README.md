# ADR 索引

截至 2026-11-08，**other 的 B2、B3 整体验收关闭（用户确认），B4 首批三类现金支付验收通过**。**B5.1 贷款与存款、B5.2 净利息的独立与隔离真库验收通过**。手续费 v15 工程验收通过，独立支出覆盖为 1/2 家，收入和净额各为 0/2 家。WR/F-03、正式评测与生产启用单列。见[B5 当前记录](../implementation/2026-11-07-other-table-b5.md)。

PDF 正文恢复按 [ADR-0059](0059-p3-pdf-table-demotion-before-corpus-rebuild.md)及[实施记录](../implementation/2026-10-30-pdf-text-recovery.md)继续；ADR-0069 的扩展阶段 C 是 PDF 附注事实抽取，不替代正文修复。旧 other C0/C1 与 C2/C3 结果保留在[实施记录](../implementation/2026-10-30-other-table-repair.md)及[接续记录](../implementation/2026-10-30-other-table-admission.md)，不作为新泛化规则已通过的证明。

P5 R04 [0066 成本展示符号契约](./0066-p5-r04-qualified-cost-presentation.md)已采纳并完成[开发闭环](../implementation/2026-10-29-p5-qualified-cost-acceptance.md)：来源登记、版本4公式／报告、双八阶段及43完整分母通过；原生抽取、独立样本及阈值门保持。


架构决策记录（Architecture Decision Record）。每条 ADR 回答四个问题：
**背景 / 决策 / 备选方案 / 代价**。

写 ADR 的目的不是留档，而是**让"为什么"不随作者记忆蒸发**。
半年后回头看，或者面试时被追问，靠的就是这些记录，而不是重读一遍代码猜意图。

## 什么情况需要写 ADR

P5 R10 后继：[0063 业务、成本与规模政策提案](./0063-p5-r10-business-cost-and-size-policy-proposal.md)待负责人拍板；四案来源映射、两案准确期间和三案原生抽取缺口已形成[实施记录](../implementation/2026-10-25-p5-r10-business-comparability.md)，尚未签收画像、选择规模／统计参数或批准同业。

P6 当前实施：[0061 已签核报告的本地受管导出](./0061-p6-published-report-local-export.md)已采纳，前两阶段适配器代码与新候选工程资格已交付，见[新候选记录](../implementation/2026-10-23-p6-report-qualification.md)：新候选 1004 项冻结、11 组 755/755、Windows 实际导出/WAL ACL、原生备份恢复及独立延迟通过；4990 钩子单元。[Amazon FY2025 人工审阅入口](../implementation/2026-10-23-p6-human-report-review.md)已完成本人内容 approve（版本 1）与只读回收；[同版真实本机导出](../implementation/2026-10-23-p6-real-report-export-closeout.md)已由本人另行批准并实测收口；其他真实资源与生产资格仍开放，生产默认关闭。

P6 已采纳方案：[0057 工具治理、人工审批与可核验审计](./0057-p6-tool-governance-and-human-approval.md)，包含阶段准入判断、MCP/真实身份、P4 执行接线、拒绝与 unknown、外部锚定、最小审批页及六个工作包。WP01～WP05 代码与定向回归已交付，WP06 冻结和 `p6-gateway-v1` 总验收未完成；见[代码交付记录](../implementation/2026-10-19-p6-governance-delivery.md)。

P6 [六轮复审与优化](../review/2026-10-19-p6-plan-review.md)补齐十六项契约缺口：事务接线、并行/拒绝路由、请求与派生去重、许可/撤权/过期、跨 run 资源互斥、可信锚点延伸和旧 owner 迟发。原稿与各轮快照保留；本轮已落实其中已实现代码的接线与回归，40 单元矩阵、30 次 P6 进程终止、100 组秘密夹具及工作流内联挂起仍待实施。

当前 P5 决策：[0055 完整尽调业务架构与总体实施方案](./0055-p5-deterministic-diligence-foundation.md)及[完整实施分解](../implementation/2026-10-17-p5-overall-implementation-plan.md)。用户已授权并交付[P5.1 基础](../implementation/2026-10-18-p5-foundation.md)和[P5.2 首链](../implementation/2026-10-18-p5-first-chain.md)；后续[完整业务代码和八 State 工程](../implementation/2026-10-18-p5-business-delivery.md)已交付；真实在线及 M5 总验收仍开放。

2026-10-19 在 ADR-0055 补充段落金额来源的实现细化：独立冻结账册、完整原文/数字位置和单位核验、旧输入身份兼容；[两条 R12 准入与 65 项增量验证](../review/2026-10-18-p5-development-expansion/r12-admission-v1/README.md)已完成，未新增独立 gold 或业务阈值。

P5 [方案自审与优化](../review/2026-10-17-p5-plan-review.md)保留原稿及八项修订：早期真实接线/标签验证、不可变补证输入、原子发布、创建去重、全分母统计及 peer/重放/资源边界；完整验收标准保持。

当前执行范围：[0052 基础 RAG 优先交付](./0052-p3-basic-rag-delivery-scope.md)已按负责人费用反馈收敛：先复用完整已有数据做离线回归，pro 仅用于必要缺口的有界补测；暂缓全量 pro Train/Dev 及重复三轮全链。当前修订和离线阶段新增付费调用上限 0，后续补测先明确单价与费用上限。原严格 P3 协议和历史结果保持，基础工程交付单独记录。

PDF 正文恢复的实施依据：[0059 低质量 PDF 表转正文](./0059-p3-pdf-table-demotion-before-corpus-rebuild.md)已采纳、待实施。按用户 2026-10-30 确认的[总推进方案](../plans/2026-10-30-project-integrated-implementation-plan.md)，先在独立新候选修复、后做 P3 总体验收；先完成代码及正文/续表/事实回归，再按新版本重建、校准及验收，旧封存保留。实施入口已并入[表格与正文统一修复方案](../plans/2026-10-28-other-table-facts-repair-proposal.md)的 WP 工作包；附注事实分支分别记录决策与验收状态。

最新采纳：[0051 原45窗口新型号有界试验](./0051-p3-support-model-capability-trial.md)：负责人明确允许deepseek-v4-pro；[45次实测](../implementation/2026-10-16-p3-support-model-pro.md)35有效/10失败，零调用恢复2项后仍有Intel误放行及8失败，拒绝推广。原完整定位输入及提示保持，不切生产。[0050](./0050-p3-frozen-question-conditions.md)已有失败方案及原ADR-0049绑定字节保持。

最新修复：[0050 原生来源选择与资格核验](./0050-p3-frozen-question-conditions.md)已完成[32调用内的定向回归](../implementation/2026-10-16-p3-native-support-contract-repair.md)：30新生成经无损解码均有效，4模型错误支持由程序转未知；未切生产，完整Train、冻结Dev和正式验收待做。原失败快照及ADR-0049/0051绑定字节保持。

最近实测：[0048 重排问句范围前缀对照](./0048-p3-rerank-scope-prefix.md)：186 调用完成，去前缀方案训练命中较低，拒绝推广，生产保持。

- 引入了新的外部依赖或技术选型
- 定下了一条别人可能想违反的约定（例如"所有路由必须走信封"）
- 做了一个有明确代价的取舍（例如"接受 AGPL"）
- 拒绝了一个看起来更主流的方案（拒绝的理由同样需要记录）

**不需要写**：局部重构、命名调整、纯 bug 修复。

## 索引

| 编号 | 决策 | 状态 | 关联阶段 |
|---|---|---|---|
| [0081](./0081-v1-release-support-profile.md) | FinTrace V1.0 Support Profile：A 股非金融、中文自然年度 PDF、人民币合并主表，20+8 指标与独立发布门 | 细则草案，未冻结或验收 | V1.0 产品发布，不改历史资格 |
| [0080](./0080-evidence-driven-agentic-rag-v2.md) | 证据驱动型 Agentic RAG V2：从“数值＋同报告披露”验证需求、原文见证和覆盖，再验证有界补证；持久执行待 ADR-0078 M3b | 提议，待采纳 | P3/P4/P7，承接 ADR-0078 |
| [0079](./0079-memory-v2-hybrid-layered-memory.md) | 会话记忆 V2：混合智能解析（确定性/召回/LLM 三路径）与来源感知的四层记忆（工作/情景/长期/任务），新增三张表、受控合并与独立评测 | 提议，待采纳 | 衔接 ADR-0077，P3/P4/P7/P8 |
| [0078](./0078-unified-answer-v2-trustworthy-analysis.md) | 智能问答 V2：统一问答工作台与授权原文高亮、数值证据准入与跨来源冲突、受控多步骤规划与 Claim 校验；三阶段一条产品迭代 | M1 隔离工程验收通过，[M2 截止时点下的历史 Fact](../implementation/2026-11-24-adr0078-m2-historical-facts.md) | P1/P2/P3/P5/P7/P8 |
| [0077](./0077-conversation-memory-v1.md) | 会话记忆 V1：PostgreSQL 会话持久化 + 确定性上下文解析 + 受控记忆提交；复用现有 /answers 执行链路；每轮重算授权 | 已采纳，PR-4 页面及真实财报数值用例 5 家 23 轮通过；归因工程验证通过，待同候选校准和独立验收 | P3/P4/P7，衔接 P2/P5/P8 |
| [0076](./0076-report-material-readiness-and-safe-reuse.md) | 年报材料按用途判定就绪与安全复用；共用于问答和尽调准备 | 提议，待采纳 | P1/P2/P3/P4/P5/P6/P7 |
| [0075](./0075-resumable-annual-report-question.md) | 自然语言定位年报、按需准备与可恢复问答；数值直答优先 | 已采纳；首期 M1，尚未验收 | P1/P2/P3/P4/P6/P8 |
| [0074](./0074-diligence-preparation-pipeline.md) | 财务尽调输入自动准备流水线；六阶段衔接 P1/P2/P3 → P5 冻结输入；M1-M4 四阶段 | 已采纳，M1 工程实现完成；真实材料准入未通过，默认关闭 | P1/P2/P3/P4/P5/P6/P7 |
| [0073](./0073-unified-intelligent-answer-deterministic-grounded-generation.md) | 统一问答的确定性数值与证据约束生成 | M1/M2/M3 冻结候选通过；M4 的 M1 隔离发布演练经关停修复补验通过，生产关闭 | P2/P3/P5/P7/P8 |
| [0072](./0072-report-auto-acquisition.md) | 官方年报发现与获取；复用已有问答/P5，补 P4 执行接线、P1 任务级处理与原子交接、内容核对及访问资格 | 修订版 4 已采纳；G1 开放，G2 的 v1 隔离确定性消费及只读交接批次通过，生产关闭（[实测](../implementation/2026-11-17-adr0072-gates-and-readonly-handoff.md)） | P1/P4/P6，衔接 P2/P3/P5/P7 |
| [0071](./0071-p7-creator-report-read-grant.md) | 发布事务内登记报告身份并授予服务端可证明创建者 `read`；幂等、不恢复显式撤权 | 已采纳；F2 创建者阅读闭环，F3 审批/回放复用（[记录](../implementation/2026-11-04-p7-frontend-f3.md)） | P7 F2/F3 |
| [0070](./0070-p7-input-authorization-and-budget-ceiling.md) | P7 已登记输入的当前主体创建授权与服务端预算天花板；创建事务内复核 | 已采纳；F2 创建前置；F2 页面/实时状态已完成（[记录](../implementation/2026-11-04-p7-frontend-f2.md)），正式验收开放 | P7 F2 |
| [0067](./0067-unified-evaluation-and-release-evidence.md) | 统一评测适配、发布候选与原始证据绑定、离线/正式模式及实验消费边界 | 修订版 2 提议，待采纳；已同步 P8 方案复审，尚未实施 | P8 |
| [0065](./0065-p5-r10-multisource-profile-binding.md) | R10 多来源画像证据包、冻结资格与输入版本兼容 | 已采纳；CRWD／OKTA完整开发画像已独立签收并登记，后继6缺口；S／RBRK、统计／生产仍开放 | P5 R10 |
| [0064](0064-upload-facts-production.md) | 上传后自动识别主体及持久事实生产 | 已采纳；最终开发验收关闭；含报告状态传递／范围拒绝，原85未验证保留，生产关闭 | P1/P2/P5 |
| [0063](./0063-p5-r10-business-cost-and-size-policy-proposal.md) | R10 六原则及 A 绝对十倍规模带 | 已采纳，仅开发候选；四案技术分带完成，画像／统计／生产未批准 | P5 R10 |
| [0062](./0062-p5-qualified-customer-receivables.md) | R07 客户分项资格与选择、空阈值计算、派生引用和信息截止 | 已采纳；A～E 实施及保留运行回读完成，正式门保持 | P5 D4 |
| [0059](./0059-p3-pdf-table-demotion-before-corpus-rebuild.md) | 低质量 PDF 表转正文，作为下一轮 P3 语料重建前置；保留旧封存并验证续表/事实兼容 | 已采纳、待实施；独立候选先修复与回归，重建后再做 P3 总体验收 | P1 / P3（P2 兼容） |
| [0058](./0058-p5-policy-change-timing.md) | R12 提示当期及已宣布未来重大变更，区分报告期、生效期间、预测/实际，关联同一事件 | 用户已采纳；类型及报告出口已实现，个案资格/独立 gold 另验 | P5 |
| [0057](./0057-p6-tool-governance-and-human-approval.md) | P6 总体方案：MCP/真实授权、P4 持久执行、拒绝与 unknown、签名锚点、最小审批页及完整验收 | 已采纳；WP01～WP05 代码交付，WP06 总验收开放 | P6 |
| [0056](./0056-p5-annual-period-comparability.md) | 已核验完整年度接受一天长度差；53/52 周标注并排除直接校准 | 用户已采纳；仅三个开发目标的离线政策，业务阈值仍开放 | P5 |
| [0055](./0055-p5-deterministic-diligence-foundation.md) | P5 完整架构与总体实施：十二规则、同业/假设/报告、持久八 State、独立生成计量、十二工作包与完整验收 | 业务/持久流程/受控出口/评测工具代码已交付；真实在线/M5 开放 | P5 |
| [0054](./0054-p4a-metered-retrieval.md) | P4-A OQ9 逐次发送守卫、真实用量、复合调用回执及 P3 降级后的计量复核 | 已采纳；代码与 HTTP 故障协议落地，真实供应商/P3 保护环境两门开放 | P4-A |
| [0053](./0053-p4b-workflow-engine-choice.md) | P4-B 三种编排方式比较；沿用 PG 内核和 asyncio，暂不接 LangGraph | 已采纳用于代码实现；双层原生流程落地，生产默认关闭 | P4-B |
| [0052](./0052-p3-basic-rag-delivery-scope.md) | 基础 RAG 优先交付，完整旧数据离线回归，必要缺口另列预算 | [基础模块已交付](../implementation/2026-10-16-p3-basic-rag-delivery.md)，新增付费0；严格P3资格继续单独跟踪 | P3 |
| [0051](./0051-p3-support-model-capability-trial.md) | 停止叠加失效审查；另一可用型号仅试原45窗口，不切生产 | 45次完成；方向误放行及契约失败仍在，拒绝推广，生产保持 | P3 |
| [0050](./0050-p3-frozen-question-conditions.md) | 条件锚定与原生来源选择，限定方向/工程资格；保留失败及原生分值 | [新契约定向回归通过](../implementation/2026-10-16-p3-native-support-contract-repair.md)，4模型错误支持由程序转未知；完整Train、Dev及生产验证待做 | P3 |
| [0049](./0049-p3-quoted-support-verification.md) | 概率证据增加带原文依据的支撑核验，保留原生评分与准确性门 | 已采纳（2026-10-15），Train 隔离试验执行中 | P3 |
| [0033](./0033-p3-public-corpus-rebuild.md) | 新版公开语料独立重建与严格目标登记 | 已采纳 | P3 |
| [0034](./0034-p4-orchestration-kernel.md) | P4 编排内核：持久线性内核先行（四表 + lease/fencing + 预算账本 + 四崩溃窗口），检索语义透传 | 已采纳（2026-10-12 拍板） | P4 |
| [0001](./0001-record-architecture-decisions.md) | 用 ADR 记录架构决策 | 已采纳 | P0 |
| [0002](./0002-unified-response-envelope.md) | 统一响应信封 + 自动信封化路由 | 已采纳 | P0 |
| [0003](./0003-trace-id-via-contextvar.md) | TraceID 用 contextvar + 纯 ASGI 中间件 | 已采纳 | P0 |
| [0004](./0004-three-layer-configuration.md) | 三层配置 + 动态覆盖白名单 | 已采纳 | P0 |
| [0005](./0005-liveness-vs-readiness.md) | liveness 与 readiness 语义分离 | 已采纳 | P0 |
| [0006](./0006-segmented-error-codes.md) | 分段错误码 + 启动期三表自检 | 已采纳 | P0 |
| [0007](./0007-degrade-instead-of-fail.md) | 依赖不可用时降级而非失败 | 已采纳 | P0 |
| [0008](./0008-pdf-parsing-pymupdf.md) | PDF 解析选 PyMuPDF（接受 AGPL） | 已采纳 | P1 |
| [0009](./0009-pgvector-over-qdrant.md) | 用 pgvector 而非独立向量库 | 已采纳 | P3 |
| [0010](./0010-dynamic-dag-plan-cursor.md) | 动态 DAG = 固定图 + Plan + Cursor | 已采纳 | P4 |
| [0011](./0011-deterministic-core-llm-shell.md) | 确定性内核 + LLM 外壳 | 已采纳 | P2/P5 |
| [0012](./0012-entity-tables-by-phase.md) | 实体表按阶段分期建立 | 已采纳 | P1~P6 |
| [0013](./0013-request-timeout-middleware.md) | 请求级超时用纯 ASGI 中间件落地（不摘白名单） | 已采纳 | P0 收尾（P4/P7 受益） |
| [0014](./0014-structured-table-extraction-first.md) | 表格抽取以结构化数据源为主路径，PDF 识别降为回退 | 已采纳（修正 ADR-0008 的部分前提） | P1 |
| [0015](./0015-ingest-job-state-table.md) | 摄取任务状态独立成表（`ingest_jobs`），与 L1 分离 | 已采纳（补 ADR-0012 的实体表清单） | P1 |
| [0016](./0016-other-table-header-path.md) | `other` 表表头探测：强路径不动，弱路径加目录/封面/深度三道否决器 | 已采纳（五轮实测调参后实现，两批 10 份样本多数值列覆盖 879/907（97%），三大表 100/102） | P1（chunker 前） |
| [0017](./0017-table-row-chunk-format.md) | `table_row_chunk` 文本模板：一行一片、年份启发式分层（row_qi 配方）、值用 `value_num` | 已采纳（三策略检索实测后采纳：row 胜出，summary 被数据否决，cell 记为备选通道） | P1（chunker） |
| [0018](./0018-layout-blocks.md) | 版面块切分：HTML 标签语义 / PDF 区域几何双路径启发式 | 已采纳（blocks 随文档落库，标题树覆盖有限为已知代价） | P1（text_chunk 前） |
| [0019](./0019-embedding-via-cloud-api.md) | 向量化走云端 OpenAI 兼容 API（BGE-M3）+ `chunk_embeddings` 表（HNSW/cosine） | 已采纳（实测：密钥/维度/语义区分度/落库往返/HNSW 计划均通过，见 ADR 实测记录） | P3（向量通道） |
| [0020](./0020-rerank-via-cloud-api.md) | P3 重排走云端 `/rerank`（Qwen3-Reranker-8B）+ `nearest_chunks` 的 HNSW 候选集契约（ef_search + iterative_scan + 缺额告警） | 已采纳（四模型两真实案例 A/B：8B 两案第一、4B 备选、bge-reranker 与 0.6B 淘汰；候选集缺额实测 LIMIT 100 实返 35。2026-09-21 修订：加 `hnsw.iterative_scan` 机制保证，同查询 38/50 → 50/50） | P3（检索-重排） |
| [0021](./0021-facts-layer-schema.md) | 事实层口径模型、表结构与 Facts Committer 唯一落盘入口 | 提议；实现及后续修订见 0023 / 0024 | P2 |
| [0022](./0022-p2-pdf-continuation-and-period-coordinates.md) | PDF 期间映射用金额文字坐标；续表保守合并并保留原行来源 | 已采纳；阶段验收进行中 | P2 |
| [0023](./0023-p2-authority-history-and-calculation.md) | 跨表权威度、版本链替换、历史 row chunk 回填与 Decimal 计算 | 已采纳；阶段验收进行中 | P2 |
| [0024](./0024-p2-external-validation-and-llm-channel.md) | SEC / A 股独立校验、期间身份与 LLM 坐标建议通道 | 已采纳；阶段验收进行中 | P2 |
| [0025](./0025-review-boundaries-and-source-contract.md) | 解析边界、来源契约与 app 资源归属 | 已采纳 | P0～P2 |
| [0026](./0026-durable-workflow-semantics.md) | PostgreSQL 作为工作流恢复真相；Redis 只做可丢通知 | 已采纳（P4 实现约束） | P4/P6/P7 |
| [0027](./0027-stage-acceptance-evidence-contract.md) | 阶段验收采用版本化评测集、固定分母、holdout 与零容忍硬门 | 已采纳 | P0～P8 |
| [0028](./0028-uv-lockfile-reproducibility.md) | 用 `uv.lock` 固定 Python 依赖，离线锁门后 frozen sync | 已实施，双干净环境验收通过 | P0/P8 |
| [0029](./0029-p3-evidence-bundle-contract.md) | P3 带类型、可追溯与双状态轴的 EvidenceBundle 契约 | 已采纳（2026-10-04 拍板） | P3（P4/P5/P7 消费） |
| [0030](./0030-p3-fts-environment-and-persistence.md) | FTS 全局环境策略与唯一派生持久化模型（全项目方案 A） | 已采纳（2026-10-04 拍板） | P3-1 |
| [0031](./0031-p3-eval-corpus-and-freeze-strategy.md) | P3 评测语料与冻结策略：独立实例、30 份规模目标、流水线 Facts；旧四份已消费，新增未见与 Structured 真值、扩容比例与私有准备 | 原策略及 D2/D3 八项已采纳；G1/Train-Dev 角色就绪，Gold 工具交付；roster/私有隔离/Task 0 未冻结 | P3 业务验收 |

| [0032](./0032-p3-eval-policy-proposal.md) | P3 组采样统计、路径校准、真实 pilot 预算与 producer 兼容政策 | 已采纳；正式数据及运行绑定待齐 | P3 Task 0/1 |
| [0035](./0035-p3-lexical-candidate-union.md) | 词法候选始终合并严格查询与正文 OR，消除严格非空阻断来源 | 已采纳用于公开工程修复；正式候选仍待冻结 | P3 Task 7 |
| [0036](./0036-p3-public-rank-experiment.md) | 公开工程冻结、只读 stored-FTS BM25 Train 网格、同源排名与耗时定位 | 已采纳协议的工程执行；正式验收未关闭 | P3 排名与性能 |
| [0037](./0037-p3-lexical-custom-plan.md) | 词法调用期间限定 custom plan，成功后恢复原设置，保留失败及取消 | 工程身份实库对照通过；50 ms 及正式三轮门开放 | P3 性能修复 |
| [0038](./0038-p3-container-fingerprint-order.md) | 公开容器挂载指纹归一化无语义顺序，前后明细在拒绝前落盘 | 真实元数据回放、双解释器回归及 720 调用工程完整 guard 通过 | P3 性能复跑 |
| [0039](./0039-p3-lexical-score-operands.md) | 原候选过滤、Table OR 评分词项压缩及构造/设置合并往返 | Table 三轮 1,080 调用与全匹配分值通过；Narrative 原 SQL 保留，预算门开放 | P3 性能优化 |

> 编号说明：本目录（`docs/adr/`）是**详细决策记录**；[ARCHITECTURE.md §15](../../ARCHITECTURE.md) 是**架构级决策总览表**，
> 两者编号独立（例如本目录 ADR-0008 对应总览表的 ADR-07，文中已互相指认）。
>
> 0010 / 0011 是项目的核心技术主张，详细设计见 [ARCHITECTURE.md](../../ARCHITECTURE.md) 与
> [ROADMAP.md](../../ROADMAP.md)。在对应阶段开工前会补全实现细节与实测数据。
