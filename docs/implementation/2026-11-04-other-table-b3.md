# ADR-0069 B3：年度费用与收益

当前状态（2026-11-05）：**v17 七指标资格、冷启动写入与真实来源消费通过；v18 引用详情投影与隔离交付树完整检查通过，B3 用户最终签收待确认**。独立 74/74 正例、2153/2153 反例；v17 空库 92/92 活跃值、查询和 P5 来源正确。后续 C5 的完整 Oracle 输入登记、显式年度利息费用消费及真实发布已通过；页面主场景 32/32、阅读补充 3/3 通过，见 [C5 当前记录](2026-11-05-other-b3-c5.md)。不将后续候选成绩改挂 v17/v18；用户签收、WR/F-03、正式评测与生产启用仍分别开放。

## 登记范围与退出要求

本阶段按 ADR-0069 §2.2 推进研发、营销、管理费用、利息收入/费用、投资收益和折旧摊销七个既有指标。仅支持原始 FASB us-gaap 绑定、同原件资源可解析的 HTML/iXBRL 附注，集团无维度的全年 duration 金额。标准概念、完整行列口径及全年依据必须同时成立。

费用不收资本化金额、预付款、准备余额或组成项；营销不以广告费或销售加管理合计替代；利息不以净利息、已付现金或资本化金额替代；投资收益保留原收益/损失符号，不拿单一投资种类冒充总额；折旧摊销不以累计余额、单项折旧/摊销或未来摊销预测替代。季度、中期累计、分部/主体组成、百分比、未知命名空间、自定义目标概念及无标签/PDF 来源保持拒绝。

先登记开发来源与实际概念，再冻结全部适用参考格和反例，之后实现规则和持久复查。每指标独立退出仍要求至少两个未参与规则修改的发行主体；公开历史开发原件不算正式未见集。工程、独立泛化、真库写入、实际补缺和 WR/生产分别记录，不以开发通过代替阶段验收。

## 实施证据

见 [B3 原始登记](2026-11-04-other-b3-evidence/registration.json)及[开发分母](2026-11-04-other-b3-evidence/development/independent-expected.json)。本次先检查已有实现，再修复年度补证与共享费用符号防线；复用年度来源、原格绑定与唯一 Committer，未升级证据/快照格式，未重跑 B2.3 原库。

已有实现的首检为 **566 passed / 19 failed**；开发资格初测为 **36/42 正例、440/440 反例**。CAT 原始表内 `Consolidated Results of Operations for the Years Ended December 31,` 和 SHW 紧邻表前 `STATEMENTS OF CONSOLIDATED INCOME` 未被年度补证采集。现按严格独立标题采集原表头或紧邻前块，仍校验原主体、全年 context 和列年冲突，不提升表权威度。开发资格恢复为 **42/42、440/440**；缺标题、叙述性提及、中期、错主体、错日期与错列年继续拒绝。

随后真实库发现 Oracle 主表把括号减项写成负利息费用，阻挡正确附注。新增共享防线只在唯一可见标准 FASB 费用绑定为正、且与负展示值等额时拒收错误负主表值；不自动改主表符号，不影响原始负费用或收益符号。提取和 Committer 均检查原始绑定，旧值仅可通过显式来源复查和版本链纠正。

已提交基线产品摘要为 `c517f320d19e77d9212e6dee72d965f74bc3f592523835b6fca41359e463409c`，见[候选快照](2026-11-04-other-b3-evidence/review/candidate-v2.json)；测试结束后的纯格式调整另存[格式快照](2026-11-04-other-b3-evidence/review/candidate-v2-formatted.json)，产品摘要未变。以下回归和真库成绩属于该基线及已注明的历史候选。

| 验证 | 实测结果与适用边界 |
| --- | --- |
| 最终候选定向回归 | **723 passed，0 failed，0 skipped**；覆盖 B3、附注提交、借款来源纠正、事实优先级与真实主表提取，见[收据](2026-11-04-other-b3-evidence/review/duration-sign-final-tests-v2.xml) |
| 前一候选共享回归 | **2341 passed**，摘要 `6ac250b33de5064c663033e22034315ab44e424bb73f5722420d6f9b89d6982f`；发生在共享费用符号修复之前，不合并为最终候选全量成绩 |
| 静态检查 | 修改的五个产品文件及两个测试文件 Ruff 通过；四个 facts 产品文件 mypy 通过；B3 测试格式检查通过 |
| 持久资格与活跃值 | 自建 QA 库 9 份开发原件，**42/42 正例资格、440/440 反例拒绝、42/42 正例活跃值一致**，独立 reader/on 身份[修后回读](2026-11-04-other-b3-evidence/review/database-v1-resumed/completion-after-repair.json) |

复现最终定向测试（工作目录 `backend`）：`.venv/Scripts/python.exe -m pytest tests/test_note_durations.py tests/test_note_committer.py tests/test_debt_source_repair.py tests/test_facts_committer_rank.py tests/test_facts_extractor.py`。开发原件位于本地 `backend/var/samples`，并非随仓库分发的测试数据。

## 真实库接续与来源纠正

基线该次仅创建一个隔离 QA 库。首次完成 5 份，Oracle 摄取及事实作业完成后因活跃值不一致停止；保留[首次失败](2026-11-04-other-b3-evidence/review/database-v1/failure.json)。检查部分进度后复用该库与 Oracle 原摄取，接续完成 Oracle、CAT、SHW、AMGN，未重传已摄取原件。原 5 份和新 4 份使用不同生产器，属于**混合候选接续工程证据，不是同候选全量冷启动验收**；未执行重复上传专项。

[修前只读核对](2026-11-04-other-b3-evidence/review/database-v1-resumed/completion-before-repair.json)确认 3 条 Oracle 旧负利息费用。通过持久原格重新提取、显式 `revalidate_existing_sources=True`，将三年活跃值纠正为 **3514、3505、2755（USD million）**。原 3 条负值保留在版本链，其他事实和所有作业元数据保持不变；普通低优先级冲突拒收、伪造值拒收、事务回滚及重复提交幂等均实际通过，见[纠正结果](2026-11-04-other-b3-evidence/review/source-repair-v2/result.json)及[可复用脚本](2026-11-04-other-b3-evidence/review/repair-source-signs.py)。

修后为 9 documents、9 ingest jobs、10 fact jobs、**918 条事实记录 / 915 条活跃事实**；新增的 3 条记录是来源纠正版本，不能计作 3 个新增业务事实。42 个正例参考格也不等于 42 个自然新增事实。

## 独立首测与剩余退出缺口

规则调整前登记 20 家发行人，冻结 **78 正例、1148 反例**，首测仅 **30/78 正例、1148/1148 反例**。见[曝光与登记](2026-11-04-other-b3-evidence/independent-a/registration.json)、[冻结参考](2026-11-04-other-b3-evidence/independent-a/independent-expected.json)及[首测原结果](2026-11-04-other-b3-evidence/independent-a/initial-result.json)。这些公开原件曾用于余额指标，未用于本轮 B3 调规则，不能称正式未见集；首测摘要为前一候选 `6ac250…`，不改写为最终候选成绩。

| 指标 | 首测正例通过 | 成功发行人 | 未完成项 |
| --- | --- | --- | --- |
| 研发费用 | 3/18 | FORM | 独立两主体及剩余 15 格 |
| 营销费用 | 0/0 | 无 | 缺少独立正例覆盖 |
| 管理费用 | 6/6 | FORM、RGLD | 尚未完成该独立集写入及完整工程验收 |
| 利息收入 | 6/12 | FORM、GLW | 剩余 6 格 |
| 利息费用 | 15/24 | FORM、CMI、GLW、PYPL | 剩余 9 格 |
| 投资收益 | 0/3 | 无 | 3 格均未通过 |
| 折旧摊销 | 0/15 | 无 | 15 格均未通过 |

以上为独立 A 的首测快照，48 个缺失正例全部保留。接续已先登记 KO、CMI、DE、EMR、Ford、HON、ITW、PCAR 八家整发行人转开发，再修复局部日期、原年度标题、完整研发与工程行名、区域 Total、原绑定量级和 MD&A 章节状态；见[角色转换](2026-11-04-other-b3-evidence/independent-a/role-transition-v1.json)。

## 提交后的共性修复与独立补充

基线已提交为 `acf72cb44273e710badb8672bc04606d5a6ef03e`，已随本地领先的 6 个提交 push 到 `origin/main`，远端 HEAD 已核对；未部署。提交钩子在隔离检出中通过；同产品分段接续已通过的文件前缀，期间只恢复路径边界、缓存、临时目录及缺失原始输入，不重放已消费保留集，也不宣称一次连续全量通过。见[提交校验收据](2026-11-04-other-b3-evidence/review/baseline-commit-validation.json)。其他任务修改及本节后续修复保留在工作树，未混入基线提交。

独立 B 在调规则前另登记 24 家历史公开发行人，冻结 74 正例、1119 反例，首次仅 **49/74、1116/1119**。3 格误收均为 NTAP 原引言明确限定固定资产相关的折旧摊销组成；不能被标准合计概念覆盖。先将 NTAP、APD、CTAS、NYT、SILC 五家整发行人转开发，再修复组成限制、日月顺序的财年声明、独立排版表年度标题、表体日期分区、完整主表费用列和完整 Product development 行名。资本化组成仍拒绝，明确列示的最终利息费用须有完整调节引言；季度声明优先于缓存年度标题拒收。见[首测](2026-11-04-other-b3-evidence/independent-b/initial-result.json)及[角色转换](2026-11-04-other-b3-evidence/independent-b/role-transition-v1.json)。

独立 C 另登记 9 家历史公开原件，冻结 3 正例、288 反例，首次 **0/3、288/288**。GMED 使用既有投资/借款路径已支持的官方旧 `numdotdecimal`，B3 未复用该验证；先登记整发行人转开发，再复用新旧 dot-decimal 等价校验，保留未知命名空间、未知变换和异常符号拒绝。原表混有每股金额时仍不提供整表量级证明。见[首测](2026-11-04-other-b3-evidence/independent-c/initial-result.json)及[角色转换](2026-11-04-other-b3-evidence/independent-c/role-transition-v1.json)。

此前 v7 工作树候选摘要 `66713eaf90ecaa7edbf96e96f9845dc79b85f8513e0788edbbba23cf34ae7fbe`，见[冻结快照](2026-11-04-other-b3-evidence/review/feedback-candidate-v7.json)。全部参考值均在测量前按原文冻结；未改分母或改失败正例为反例，未调用模型或数据库。

同候选实跑：**1890 passed** 的 B3/费用符号/转开发全格与快照回归，以及 **1624 passed** 的解析、单位继承、既有余额/投资/到期分层/Apple 共享回归；两组均 0 failed、0 skipped。八文件 Ruff 检查及格式检查、六产品文件 mypy 通过，代码、探针、参考答案和原件摘要在运行后未变。见[汇总收据](2026-11-04-other-b3-evidence/review/feedback-validation-v7.json)、[B3 回归](2026-11-04-other-b3-evidence/review/feedback-final-tests-v7.xml)及[共享回归](2026-11-04-other-b3-evidence/review/feedback-shared-affected-tests-v7.xml)。先前候选的 3373、1592 等成绩不合并为本候选全量成绩；所有失败记录保留。

| 全部原参考格复测 | 正例 | 反例 | 结果角色 |
| --- | --- | --- | --- |
| [A](2026-11-04-other-b3-evidence/development/followup-result-v7-a.json) | 78/78 | 1148/1148 | 含八家转开发，不冒称独立通过 |
| [B](2026-11-04-other-b3-evidence/development/followup-result-v7-b.json) | 74/74 | 1119/1119 | 含五家转开发，保留原 3 格误收 |
| [C](2026-11-04-other-b3-evidence/development/followup-result-v7-c.json) | 3/3 | 288/288 | 含一家转开发；无投资收益正例 |

扣除 14 家转开发发行人后，当前剩余独立参考格为 **63/63 正例、1415/1415 反例**。研发 3 家、管理费用 2 家、利息收入 5 家、利息费用 9 家、折旧摊销 2 家，分别保留至少两家成功主体；**营销、投资收益各为 0 个独立正例**，因此不能宣布七指标独立验收通过。C 在 v7 时将 Publix 的 interest/dividend 参考为组成；该参考后按官方概念定义另存纠正，见下节。CRNT/SWTX 的混合财务口径仍不能冒充投资收益正例。见[逐指标与剩余资格汇总](2026-11-04-other-b3-evidence/review/feedback-status-v7.json)。这些公开历史原件仍不算正式未见集。

该时点下一退出要求是补营销及投资收益独立来源，并在最终稳定候选上完成适用 C4、持久 QA 复查和 C5 来源消费/实际补缺登记。本次后续资格复测不写数据库，不能升级先前混合生产器真库成绩。**B3 不关闭**，WR/F-03 与生产启用仍开放。


## v16：七指标覆盖、混合利息纠正与真实消费阻断

v16 产品摘要 `9fb130387d6e2830424a77f20b58e1ec4edb5c99852ded9fa02ae58cbc1bcb40`，见[冻结快照](2026-11-04-other-b3-evidence/review/feedback-candidate-v16.json)。后续修复完整研发/营销/投资收益行名、紧邻年度声明续行与排版标题、原始金额一致倍率，以及括号内母公司别名定义误触发范围的问题；不使用发行人、表序号或格坐标准入白名单。投资收益仍只映射注册的 `InvestmentIncomeNet`，不映射保险经营概念 `NetInvestmentIncome`，收益符号保留。

冻结参考有四项真实纠正，均另存且保留原首测，不计为产品修复收益：C 的 [v2](2026-11-04-other-b3-evidence/independent-c/reference-correction-v2.json)按官方概念定义接收完整利息股息；I 的 [v2](2026-11-04-other-b3-evidence/independent-i/reference-correction-v2.json)纠正 ELSE 缺少集团合并证明；M 的 [v3](2026-11-04-other-b3-evidence/independent-m/reference-correction-v3.json)依既有附注原始正绑定合同接收正费用，原 v2 错套主表负展示拒绝合同；P 的 [v2](2026-11-04-other-b3-evidence/independent-p/reference-correction-v2.json)补回原参考漏列的完整管理费用三格。M 的 v1/v2 均保留，不以更改答案制造修复成功。

17 批全部冻结参考复测为 **230/230 正例、4081/4081 反例**。真库发现 Datadog 混合收入后，先登记整发行人[转开发](2026-11-04-other-b3-evidence/independent-n/role-transition-v1.json)，再修复共享口径；它的三格不继续算独立成功。剔除全部转开发发行人后，独立分母为 **89/89 正例、2301/2301 反例**，见[逐格与角色汇总](2026-11-04-other-b3-evidence/review/feedback-status-v16.json)。公开历史原件不是正式未见集。

| 指标 | 独立正确正例 | 未参与规则调整的成功主体 |
| --- | ---: | --- |
| 研发费用 | 12/12 | EMN、FORM、INVZ、PM |
| 营销费用 | 6/6 | Allot、INVZ |
| 管理费用 | 15/15 | ACIC、Allot、FORM、INVZ、RGLD |
| 利息收入 | 15/15 | FORM、GLW、INTC、JNPR、PSTG |
| 利息费用 | 24/24 | ADSK、FORM、GLW、INTC、JNPR、PM、PSTG、PYPL |
| 投资收益 | 8/8 | ACIC、Everest、Kingsway |
| 折旧摊销 | 9/9 | EMN、INVZ、PM |

同候选非集成检查分别为 **2794、28、413、104 passed**，四组均 0 failed/errors/skipped：B3/转开发原格与提交仲裁、解析/快照/补充抽取、PDF/P2/P7/来源消费兼容、P5 冻结输入。Ruff 与格式检查 11 文件、mypy 9 产品文件通过；不是全量测试。见[规则与共享检查](2026-11-04-other-b3-evidence/review/feedback-validation-v16.json)、[413 项兼容收据](2026-11-04-other-b3-evidence/review/feedback-consumer-tests-v16.xml)及[104 项 P5 收据](2026-11-04-other-b3-evidence/review/feedback-p5-tests-v16.xml)。v12/v15 等历史成绩不合并为 v16 成绩；本次定向首测错误地要求混合收入必须产生 gap，及共享测试首次收集时误写文件名，均保留原失败，没有跳过产品失败。

### 原库增量及三条来源纠正

v15 在既有隔离库新增七份原件，持久资格 **34/34、363/363**，但活跃值仅 **31/34**：Datadog 主表 `Interest income and other income, net` 错占纯利息身份。见[原始失败](2026-11-04-other-b3-evidence/review/database-v15-incremental/completion.json)。v16 共享语义门只按完整原标签否定该混合口径；合法其他收益身份与普通来源权威排序保留。

仅用持久原格及显式来源复查，将 Datadog 三年利息收入纠正为 **155321、103459、34931（USD thousand）**。普通权威拒收、伪造值拒收、回滚和幂等均通过，旧行及版本链保留；其他事实、文档、摄取与事实作业全部列的摘要未变。见[纠正收据](2026-11-04-other-b3-evidence/review/mixed-income-repair-v16-retry1/result.json)。初版审计脚本误读 deferred 字段触发 MissingGreenlet，在写入前失败，保留失败后改用显式查询重试，未重传、重建或改写旧作业生产器身份。

原库最终为 **16 documents、16 ingest jobs、17 fact jobs、1407 条事实记录 / 1401 条活跃事实**。独立受限 reader/on 复查 **76/76 正例资格、803/803 反例、76/76 活跃值及查询来源**，见[实际回读](2026-11-04-other-b3-evidence/review/database-v16-recheck/completion-v16.json)。新增三条记录是纠正版本，不是三个业务身份净增；该库保留混合历史生产器，不能当作 v16 冷启动。

### C4 与 P5 真实消费边界

v16 在原隔离 QA 库的随机 schema 运行 **4/4 PostgreSQL 集成测试**，0 failed/errors/skipped。原 A17 控制组覆盖 11 项先后/冲突/回滚/并发/旧版本场景，加失败恢复和提交后响应丢失重放；另验既有 B2 fixed-zero 零值源格锚点（不作为 B3 零值正例）。见[收据](2026-11-04-other-b3-evidence/review/contract-v16/tests.xml)。这些故障场景不冒称在全部 230 个 B3 正例上逐格注入。

真实 P5 消费没有被单元回归代替。用现有 `app.diligence.snapshot.qualify_fact` 对原库 76 个正确活跃参考格检查，仅 **58/76 接收、18/76 拒绝**：MSFT/BABA/Apple/Oracle/TSEM 的原格是括号减项，B3 根据完整原始绑定记录为正费用，P5 仍要求事实值与原格数字直接相等。见[逐格失败](2026-11-04-other-b3-evidence/review/database-v16-recheck/p5-source-consumer.json)。这不是 B3 数值错误，也不能通过取绝对值、改原格、删失败或忽略 P5 校验解决。下一项需先定义显式归一证明及旧快照兼容合同，再补真实来源、伪造/丢失证明拒绝、冻结输入与报告来源联调。

**B3 不关闭**。后续按最终稳定合同补 C5 的真实快照/报告/浏览器消费；WR/F-03、正式资格与生产启用仍独立开放。本轮未将这些后续工作树修改冒称已提交或已 push。


## v17：净利息、混合单位与 P5 原值归一证明（2026-11-05）

本候选产品摘要 `f474fc9e9b52314583a3f1c5f7c1ae4ee2759fe1f6d92776df3b7b22f278e761`，见[冻结快照](2026-11-04-other-b3-evidence/review/feedback-candidate-v17.json)。v16 的首次空库试验保留：92/92 正例资格、800/800 反例正确，但活跃值仅 **89/92**，实际查询仅 **83/92** 正确，见[持久结果](2026-11-04-other-b3-evidence/review/database-v16-cold/completion.json)及[查询消费](2026-11-04-other-b3-evidence/review/database-v16-cold/query-consumer.json)。该失败不因后续修复改写。

先登记 PM 整发行人[转开发 v3](2026-11-04-other-b3-evidence/independent-b/role-transition-v3.json)，再修共享净利息边界：净利息收支不能占用纯利息费用，完整的扣除资本化利息后的费用仍可依据原始证据准入。先登记 ACIC 整发行人[转开发](2026-11-04-other-b3-evidence/independent-p/role-transition-v1.json)，再修主表量级证明：仅在损益表内排除由标准概念及完整 units 结构证明的每股/股数绑定，其他异常、未知概念、隐藏绑定及任意混合比率仍拒收；不改写既有 L1 单位。

17 批冻结参考仍为 **230/230 正例、4081/4081 反例**。剔除全部转开发发行人后，独立为 **74/74 正例、2153/2153 反例**，七指标各至少两家主体。研发 9、营销 6、管理 12、利息收入 15、利息费用 21、投资收益 5、折旧摊销 6 个独立正例；投资收益保留 Everest/Kingsway，折旧摊销保留 EMN/INVZ。见[逐格与角色汇总](2026-11-04-other-b3-evidence/review/feedback-status-v17.json)。公开历史原件仍不是正式未见集。

P5 按 ADR §7 的实施前合同保存可选版本化证明：负展示费用保持原格原值，完整附注与原始资源进入冻结快照，并重新核对 B3 资格及完整事实身份；不直接取绝对值，不接纳 B3 fixed-zero。缺失、损坏、金额/期间/范围/单位等不匹配证明仍拒收；旧 P5 快照摘要不变。报告来源只展开原值、合格值、变换和摘要，数字来源与依赖展开不复制完整原表；引用详情遗漏的补齐见 v18。原 QA 库当前 **76/76** 参考格通过真实来源校验与单事实 JSON 回放，原 18 个拒绝全部恢复，见[真实来源消费](2026-11-04-other-b3-evidence/review/database-v16-recheck/p5-source-consumer-v17.json)。这是混合历史生产器原库的读侧检查，不冒称新候选冷启动。

共享解析/快照/LLM、PDF/P2/P7/来源消费、事实作业合同及 P5 冻结与证明回归为 **568 passed、0 failed/errors/skipped**；16 文件 Ruff/格式和 13 产品文件 mypy 通过。完整 B3 回归为 **2968 passed**，同候选 PostgreSQL C4 为 **4/4 passed**，均 0 failed/errors/skipped，见 [B3 回归](2026-11-04-other-b3-evidence/review/feedback-final-tests-v17.xml)及 [C4 专项](2026-11-04-other-b3-evidence/review/contract-v17/tests.xml)。C4 仍以原 A17 为事务控制组，fixed-zero 为 B2 兼容检查，不冒称全部 B3 格逐格故障注入。Oracle 的真实 `read_snapshot` 取得 **63 条合格事实、0 缺口，12/12 B3 参考正确**，完整 JSON 回放、报告直接来源与依赖展开一致，见[完整快照消费](2026-11-04-other-b3-evidence/review/database-v16-recheck/p5-snapshot-v17.json)。快照约 2.45 MB，超过旧 Apple 样例的 1 MiB 配额；本探针显式采用 32 MiB 快照及 300 秒计算 QA 上限，不据此宣称旧配额或生产容量已覆盖。扫描容量及计算时限不足的两次中止均保留，不改写原库。v17 空库最终结果见下一节，不拼接历史候选成绩；实际发布报告 API/浏览器、WR/F-03、正式验收和生产启用仍分别开放。


### v17 空库与实际补缺完成

同一 v17 生产器在新建空 QA 库完成 16 份原件：**92/92 正例资格、800/800 反例、92/92 活跃值、92/92 查询值及完整来源，P5 来源 92/92**，全部上传、重复上传同文档和成功作业原样重放通过；事实总记录及活跃记录均为 **1377**。该批含全部剩余 13 家独立正例主体及 PM/ACIC/DDOG 开发回归，不将后三家重新算独立。见[空库收据](2026-11-04-other-b3-evidence/review/database-v17-cold/completion.json)、[查询消费](2026-11-04-other-b3-evidence/review/database-v17-cold/query-consumer.json)、[P5 来源](2026-11-04-other-b3-evidence/review/database-v17-cold/p5-source-consumer.json)及[完成汇总](2026-11-04-other-b3-evidence/review/feedback-completion-v17.json)。

逐一比较同一原件的原始主表候选与真实 note 活跃值，实际补足 **54 个唯一事实**，其中 **45 个仍具独立资格**。收益来自利息收入/费用、管理、研发和营销；本样本未证明投资收益或折旧摊销的主表补缺收益。没有删除主表或改原件制造增长，也不据此推算生产增量。旧 v16 的 89/92 活跃值、83/92 查询失败永久保留。

## v18：引用详情只投影摘要，冻结报告保持原样

仅 `app/diligence/report_reader.py` 的读侧产品代码改变，摘要 `6b246c6e53d0c5ac6602cccbf75adc9d733567415936fde24afcae60731521f6`，见[读侧冻结](2026-11-04-other-b3-evidence/review/feedback-candidate-v18.json)。引用详情须先按完整原始来源唯一匹配冻结事实，再使用与数字声明相同的归一摘要。缺失事实、错文件或错格身份明确拒绝；旧无证明来源保持行为，原始报告产物及发布摘要不被展示投影改写。

**153 passed、0 failed/errors/skipped** 的 P5/P7 受影响定向检查、两文件 Ruff/格式及读侧 mypy 通过，见[测试收据](2026-11-04-other-b3-evidence/review/citation-reader-tests-v18.xml)。真实持久 Oracle 来源的同一冻结事实摘要未变，引用详情从 **797303 字节降至 2436 字节**，不再重复完整证明；原报告信封不变，见[v17 遗漏](2026-11-04-other-b3-evidence/review/database-v16-recheck/p5-citation-projection-v17.json)与[v18 投影](2026-11-04-other-b3-evidence/review/database-v16-recheck/p5-citation-projection-v18.json)。发布信封是明确隔离的服务测试夹具，不能冒称完整实际报告发布或浏览器验收。

v17 资格、C4、空库及查询结果保留其生产器身份；v18 没有改写入路径或资格规则，不重建 L1/事实，也不将 v17 成绩拼成 v18 同生产器冷启动。现有 P5 规则尚未直接消费这些新增费用指标，本批不为制造报告收益扩展规则。实际发布报告/浏览器、WR/F-03、正式验收及生产启用仍分别开放；完整提交校验结果见下一节。

## v18 交付校验

隔离交付树的完整非集成集合 **19078 passed、0 failed/errors/skipped**。按同一冻结候选接续：首次通过的 64 个完整测试文件共 14420 项，恢复路径后整文件重跑失败模块及剩余 4658 项；合并逐文件计数和唯一用例身份与完整收集集合一致，仅既有两个用例的收集期随机 UUID 参数按原测试生成方式归一。不是一次连续全量运行，也未计入中止的重复前缀。普通提交钩子全部启用，静态、依赖锁、JSON、密钥和 2 MiB 大小检查均通过。256 个 Python 产品源码文件原始字节与提交 blob 一致，产品摘要仍为 `6b246c6e…`。见[交付校验收据](2026-11-04-other-b3-evidence/review/submission-validation-v18.json)。

主工作区另有未跟踪 P3 归档测试因既有 corpus/environment 指纹变化失败，本批未修改或删除；隔离校验只覆盖本次交付树，不能冒称整个脏工作区通过。隔离首轮因外部目录联接触发 P2 路径边界，已改为仓库内原始输入副本并逐文件核对字节；Windows 临时编译使用任务专属目录。原失败日志、分段 XML 和环境恢复收据均无损保存，未重放正式已消费保留集。

本次提交合并交付此前未提交的 B3 来源资格、P5 显式归一证明及 v18 引用摘要读侧修复。v17 空库仍按 v17 生产器报告，不以新读侧摘要追认；B3 正式验收、实际报告发布/浏览器、WR/F-03 与生产启用仍分别开放。
