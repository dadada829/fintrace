# 实现与验证记录索引

本目录记录已授权的实现任务、阶段交付和真实测试输出。
设计取舍登记在 [ADR 索引](../adr/README.md)；明确要求 review 时才使用 reviews。

每条记录保留交付当时的状态与成绩；当前项目进度以 [TODO](../../TODO.md) 和 [路线图](../../ROADMAP.md) 为准。

| 文档 | 阶段（记录时） | 内容 |
|---|---|---|
| [代码审查缺陷修复](./2026-10-10-code-review-defect-fixes.md) | 工程质量修复；不改业务数字 | rerank 下标越界防御、ILLEGAL 裸 ValueError 改受控异常、rerank 诊断入 Bundle、探针子预算守卫、错误码语义、facts 写入门与读侧对齐、多处 IndexError/ZeroDivisionError/KeyError 兜底；2752 单元通过 |
| [P3 真实来源上下文与定位适配](./2026-10-10-p3-source-context-fix.md) | 来源交付修复；P3 未关闭 | 202/202 实测、来源组 77/203、完整来源 59/160；新增 34、退步 0；370 定向及 2,720 单元通过，旧文字/PDF 字形及正式门保留 |
| [P3 路由及计算交付修复](./2026-10-10-p3-routing-fix.md) | 路由 160/160；P3 未关闭 | 202/202 实测、负例无数值 42/42、计算精确 9/11、来源组 38/203；463 定向及 2,701 单元通过，保留真实期间和来源缺口 |
| [P3 数值变换误答修复](./2026-10-10-p3-numeric-request-fix.md) | 12 条错误金额消除；P3 未关闭 | 202/202 实测、42/42 负例无数值、状态 36/42；53 定向及 2,506 单元通过，候选与原生产版本分开核验 |
| [P3 公开工程预验收实测](./2026-10-10-p3-public-preaccept.md) | 202/202 执行；业务未通过 | 路由 74/160、已验证交付来源组 27/203、12/42 负例错误数值；同轮全部结果及两次原始快照保持，正式验收仍开放 |
| [P3 公开语料生产摄入与绑定](./2026-10-10-p3-public-corpus.md) | 24/24 报告、67,842/67,842 向量；157/160 绑定，37/42 负例前提 | 固定公开评测库、全部业务行 SHA256、独立原页定位及旧表坐标迁移；13 定向及 2,466 单元通过；缺口保留，正式验收未关闭 |
| [P3 IBM 六项补齐](./2026-10-10-p3-ibm-annotation-completion.md) | 40/40 正例、21/21 负例草案齐全；独立复核 0 | 官方同次申报附件及共享上下文关联、独立来源摘要，405/405 回读、48/48 来源组、55 项原字节保持；45 定向及 2,453 单元通过，正式条件仍开放 |
| [P3 六份私有报告及资格元数据](./2026-10-09-p3-six-holdout-inventory.md) | 来源资格声明 6/6；正式隔离未齐 | VM 六份文件/摘要实测、18 次普通角色拒绝、实际家族复核与六份收据，保留原 14/10/6 家族切分；资格/拒绝检查 16 项及定向回归 49 项通过 |
| [P3 公开 Train/Dev 160 题草案](./2026-10-09-p3-public-train-dev.md) | 工程来源核验通过；新增题目待独立复核 | 原 50 题保持；100/60 固定配额、203/203 来源组、131 个批准财务输入、跨页原表实测与独立复核册；正式密封仍开放 |
| [P3 公开 160 题复核与跨页冻结](./2026-10-09-p3-public-annotation-freeze.md) | 标注复核完成；运行 binding 待完成 | 实际“通过”绑定新增 110 题及跨页补充；旧 50 题审批保持、独立收据和冻结清单，14 项核验通过；正式密封仍开放 |
| [P3 剩余负例与私有标注准备](./2026-10-09-p3-remaining-annotation.md) | 请求/元数据安排完成；实际标注待完成 | 42 个公开负例草案、126 个批准输入引用、6 个真实输入零分母推导、六份私有来源的 40 正例/21 负例分配及匿名收据；10 项拒绝检查通过 |
| [P3 全部预登记来源摘要补齐](./2026-10-09-p3-public-source-completion.md) | 来源摘要 30/30；正式密封仍开放 | 四份公开原件及原 DOM/PDF 封面身份核验，原 26 条来源/14-10-6 家族/160 题保持，错年度 NVIDIA 缓存拒绝与原件回归；其余正式缺口保留 |
| [P3 负责人私有标注工作区](./2026-10-09-p3-owner-annotation-workspace.md) | VM 工具与空白项完成；实际标注待完成 | 固定公开工具包、61 个空白项、62 个 root-owned 0600 文件、186 次实际角色拒绝；空白组装/重复初始化拒绝，15 条定向与 2,423 条单元回归通过；账号不符错误计数作废并修复 |
| [P3 私有原件辅助标注与自动来源复核](./2026-10-09-p3-private-annotation-assist.md) | 23/40 正例、14/21 负例草案；独立复核 0 | 实际填入 37 个工作项、保留空白字节备份与 VM 复核册，321/321 回读、26/26 必需组、189/189 普通角色拒绝；17/7 未可靠补标，完整 corpus 及独立人工复核仍开放 |
| [P3 指南 v1 复核与冻结](./2026-10-09-p3-guideline-freeze.md) | 50 题复核门完成；正式密封仍未齐 | 实际用户“通过”结论绑定同一 50 题包，冻结规范正文、reviewed 收据及审批/摘要一致性 9 项通过；原草案保留 |
| [P3 50 题指南试点草案](./2026-10-09-p3-guideline-pilot-50.md) | 工程准备通过；独立复核待完成 | 四份已见 Train 原报告、四类 50 题、65/65 来源组、指南/复核册、43 财务输入及逐字重建；不代替指南冻结或正式密封 |
| [P3 Task 4 公开角色部署验收](./2026-10-09-p3-task4-role-pilot-acceptance.md) | VM 公开试点通过；正式隔离未齐 | 真实三个 UID、输入权限、16 路竞争仅一次消费、5 个账本事件、固定源码与镜像；保留 root SSH，正式消费为 0 |
| [恢复原 root SSH 登录](./2026-10-09-p3-root-ssh-restore.md) | 按用户要求恢复并在线核验 | 原公钥回填、全局/Match root 密钥与密码认证开启；新连接 UID 0，密码未修改，工程管理员隔离重新开放 |
| [P3 Task 4 负责人运行环境部署包](./2026-10-09-p3-task4-owner-runtime.md) | 包与本地验证已交付；控制台安装待执行 | 锁定源码/依赖、公开 Gold pilot、实际 UID 权限探针与并发消费检查；保持工程 root 入口关闭，正式密封仍未齐 |
| [P3 VM 内工程访问隔离修复](./2026-10-09-p3-vm-access-isolation.md) | VM 内边界修复通过；宿主机隔离未关闭 | CentOS 普通工程账号、撤销工程 root 密钥、禁用 root SSH，实测 sudo/Docker/私有路径/转发拒绝；保留控制台与 root-only 回退备份 |
| [P3 Task 4 家族切分/密封访问](./2026-10-09-p3-task4-split-seal.md) | 工具/公开验证完成；正式密封未齐 | 30 份元数据 14/10/6 草案、近重复/切片固定分母、私有入口与共用持久化账本；合格未见 0/6，正式题集/协议/私有隔离尚待完成 |
| [P3 Task 3 引用规范冻结](./2026-10-09-p3-task3-quote-contract.md) | 契约/漂移防线已完成 | 现有 quote-norm-v1 的实现 hash、字符/空白规则和 101 条固定样例；原文保留、同版本漂移拒绝、匹配入口强制校验；下一项 Task 4 split/seal |
| [P3 Task 2 证据覆盖](./2026-10-09-p3-task2-evidence-match.md) | 契约/离线重放已完成 | 四类统一覆盖函数、严格来源证明与固定分母；公开 HTML/PDF golden、错标版本修订及拒绝路径回归；正式验收仍待后续准备 |
| [F-02 进度文档同步](./2026-10-09-f02-progress-docs.md) | 文档核验 | 同步 P2 年度核心关闭、P3 工程与验收边界、已交付摄取/SSE 和下一步；保留历史记录 |
| [P3 F-01 协议预检修复](./2026-10-09-p3-f01-protocol-fix.md) | 修复与回归 | 必需验收门/预算/八项绑定改为严格嵌套契约；非法摘要和缺字段拒绝，真实草案仍待采纳与绑定 |
| [P2 第一批基线](./2026-09-28-p2-priority-implementation.md) | 历史快照 | P2 首轮代码与质量门基线；后续真实样本复核见本轮验证记录 |
| [P2 后续实现](./2026-09-28-p2-completion.md) | 进行中 | 能力交付范围、小阶段结果与尚未关闭的总验收项 |
| [A 股生产探针与金标准](./2026-09-28-p2-a-share-priority.md) | 部分完成 | 三家公司全文解析；150 条 2023/2024 source-cell 金标准匹配，字典全覆盖和港股待补 |
| [P3 实施方案 v1.3](./2026-10-04-p3-retrieval-plan.md) | 已采纳（P3 baseline） | 结构化优先证据检索层完整设计；三轮评审（G/R/F 系）与 2026-10-04 两轮复审修订后定稿 |
| [P3 Structured 路径首轮落地](./2026-10-04-p3-structured-path.md) | 进行中 | `app/rag/` 确定性解析 + 文档范围 Facts 查询 + Decimal 跨期计算 + §五 路由矩阵；55 单测与质量门通过 |
| [P3-1 FTS 步骤](./2026-10-04-p3-fts-step.md) | 进行中 | 环境指纹探针 + 带 pg_jieba 的 PG16 镜像构建定义 + 唯一 FTS 迁移（generated column + GIN）+ ORM 映射；隔离 schema 集成测试通过 |
| [P3 步骤 4 Vector 接线](./2026-10-05-p3-vector-step.md) | 进行中 | `nearest_chunks` 加性扩展（doc_ids/chunk_types）+ `rag/vector.py` 通道：证据空间过滤、模型契约显式失败、严格序、缺额三分；开发库只读集成测试 4 通过 |
| [P3 步骤 5 Lexical+RRF+fan-out](./2026-10-05-p3-rrf-step.md) | 进行中 | Lexical 查询路径（参数化 tsquery、双分支 AND）+ RRF 融合（每路 rank 保留、Top-100 first-stage）+ 四路独立会话执行器（故障隔离、共享嵌入）；隔离 schema 全链路集成测试通过 |
| [P3 步骤 6 Reranker 接入](./2026-10-05-p3-rerank-step.md) | 进行中 | `rag/rerank_stage.py`：同次 Top-10/Top-8 三层排名链、缺条校验降级（F-09）、失败原因码分类、请求预算跳过；12 单测通过 |
| [P3 步骤 7 前置：HTML 源锚点](./2026-10-05-p3-html-anchor-landing.md) | 进行中 | `blocks.source_anchor` 唯一迁移 + 生产收集器输出可重放锚点（完整元素链+链内序号）；11 份真实样本回归通过 |
| [P3 步骤 7 Hydration 本体](./2026-10-05-p3-hydration-step.md) | 进行中 | `rag/hydration.py`：批量装载（每类来源一轮查询）+ 四类来源回原文（quote 保真、多 locator、scope/hash 复核、六类受控失败、沿同次排名补足）；36 单测 + 隔离 schema 集成测试通过 |
| [P3 步骤 8 Evidence Evaluation](./2026-10-05-p3-evaluation-step.md) | 进行中 | `rag/evaluation.py` + `POST /retrieve`：EvidenceBundle（带类型证据/多 locator/数值槽三种合法配对）、四态充分性 × 三态健康 12 格组合表、按实际评分路径的校准门（默认未校准）、ADR-0002/0006 信封与失败出口；56 + 13 单测通过 |
| [P3 FTS 确定性镜像构建](./2026-10-05-p3-fts-image-build.md) | 进行中 | `infra/postgres/` 三源构建（pg_jieba/cppjieba/limonp，commit 钉死+sha256）+ `fintrace/pg16-fts:20261005` 已推 ACR 个人版（registry digest 已登记）、compose 已切 digest、init 已补 pg_jieba |
| [P3 工作交接（2026-10-05）](./2026-10-05-p3-handoff.md) | 历史交接 | 当时步骤 1~7 完成、FTS 环境供给闭环、六门验证全过、56 文件未提交；当时下一步为步骤 8 + 200 条 gold 标注线；含环境访问事实 |
| [P3 D2/D3 拍板清单](./2026-10-06-p3-d2-d3-decision-checklist.md) | 八项已采纳；名单/协议待冻结 | 新未见与 Structured 真值方案；扩容按实际 roster 重算比例；不扩展为 A/B 门槛已采纳 |
| [P3 独立评测实例 G1](./2026-10-06-p3-eval-instance-bootstrap.md) | 空库 schema 已通过；含后续校正 | 部署历史证据保留；只读复核列/索引与空库；历史记录；当前 Train/Dev 角色已就绪，私有部署/数据/消费仍待完成 |
| [P3 Task 0/1 与公开准备交付](./2026-10-06-p3-task01-bootstrap.md) | 工具/提议已交付；正式验收未启动 | 19 项策略提议、Gold schema/validator/38 项回归、真实生产 pilot、30 份来源候选、Train/Dev 运行角色与负责人私有启动包；原始证据单独封存 |
| [P3 Task 0 协议与 gates 草案](./2026-10-06-p3-task0-protocol-gates-draft.md) | v0.3 策略提议已齐、待采纳 | 区分继承与提议；性能/校准/统计/分母必填；准备、候选执行与评分分账；缺项阻断，不提前闭合 Task 0 |
| [P3 冻结评测库启动检查单](./2026-10-06-p3-freeze-bootstrap.md) | D2/D3 已采纳、G1 已执行；Task 0 未闭合 | 文档先分、真实生产、私有准备与消费、Phase A 库存、恢复纪律；[原审查](../review/2026-10-06-p3-freeze-strategy-review.md)与[新文档审查](../review/2026-10-06-p3-new-docs-review.md) |
| [P3 词法排序 A/B 评测计划](./2026-10-05-p3-lexical-ab-plan.md) | 审查修订（实验门待采纳/契约冻结） | 12 项计划问题已优化：文档家族先分、实际四路预算 40/30/40/30、引用/来源、BM25 统计、fingerprint 与一次批次；原 v1.1 归档按 ADR-0031 D5 免补，当前门仍须冻结；[审查记录](../review/2026-10-05-p3-lexical-ab-plan-review.md) |

本轮设计：[ADR-0022](../adr/0022-p2-pdf-continuation-and-period-coordinates.md)、
[ADR-0023](../adr/0023-p2-authority-history-and-calculation.md)、
[ADR-0024](../adr/0024-p2-external-validation-and-llm-channel.md)。

P3 设计：[ADR-0029](../adr/0029-p3-evidence-bundle-contract.md)（EvidenceBundle 契约）、
[ADR-0030](../adr/0030-p3-fts-environment-and-persistence.md)（FTS 全局环境策略），
均于 2026-10-04 拍板采纳；[ADR-0031](../adr/0031-p3-eval-corpus-and-freeze-strategy.md)
（评测语料选型与冻结策略）原决策于 2026-10-06 用户授权代拍板采纳；D2/D3 八项
补充方案已按拍板清单采纳，实际名单及 Task 0 当前协议未冻结；Train/Dev 角色与 Gold 校验工具已交付。
负责人 VM 私有空库已部署，VM 内工程 root/Docker 旁路已实测修复；宿主机隔离及正式私有角色/消费部署仍未关闭。

有具体数据的复测结果：[P2 验证结果](../reviews/2026-09-28-p2-validation-results.md)。

[P3 私有增量补标（2026-10-10）](./2026-10-10-p3-private-annotation-completion.md)：18/24 项已填入，IBM 六项待补充来源；34/40 正例、21/21 负例，37 原项字节保持，344/344 原件回读和 40/40 来源组通过；独立复核 0，正式验收未启动。
