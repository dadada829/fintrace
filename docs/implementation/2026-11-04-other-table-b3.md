# ADR-0069 B3：年度费用与收益

当前状态（2026-11-04）：**实施中，开发修复与原库来源纠正已验证，独立泛化未通过**。B2.3 经用户确认记为验收后，接续 B3；整个 B2 未登记的合同/递延税余额不因此关闭。

## 登记范围与退出要求

本阶段按 ADR-0069 §2.2 推进研发、营销、管理费用、利息收入/费用、投资收益和折旧摊销七个既有指标。仅支持原始 FASB us-gaap 绑定、同原件资源可解析的 HTML/iXBRL 附注，集团无维度的全年 duration 金额。标准概念、完整行列口径及全年依据必须同时成立。

费用不收资本化金额、预付款、准备余额或组成项；营销不以广告费或销售加管理合计替代；利息不以净利息、已付现金或资本化金额替代；投资收益保留原收益/损失符号，不拿单一投资种类冒充总额；折旧摊销不以累计余额、单项折旧/摊销或未来摊销预测替代。季度、中期累计、分部/主体组成、百分比、未知命名空间、自定义目标概念及无标签/PDF 来源保持拒绝。

先登记开发来源与实际概念，再冻结全部适用参考格和反例，之后实现规则和持久复查。每指标独立退出仍要求至少两个未参与规则修改的发行主体；公开历史开发原件不算正式未见集。工程、独立泛化、真库写入、实际补缺和 WR/生产分别记录，不以开发通过代替阶段验收。

## 实施证据

见 [B3 原始登记](2026-11-04-other-b3-evidence/registration.json)及[开发分母](2026-11-04-other-b3-evidence/development/independent-expected.json)。本次先检查已有实现，再修复年度补证与共享费用符号防线；复用年度来源、原格绑定与唯一 Committer，未升级证据/快照格式，未重跑 B2.3 原库。

已有实现的首检为 **566 passed / 19 failed**；开发资格初测为 **36/42 正例、440/440 反例**。CAT 原始表内 `Consolidated Results of Operations for the Years Ended December 31,` 和 SHW 紧邻表前 `STATEMENTS OF CONSOLIDATED INCOME` 未被年度补证采集。现按严格独立标题采集原表头或紧邻前块，仍校验原主体、全年 context 和列年冲突，不提升表权威度。开发资格恢复为 **42/42、440/440**；缺标题、叙述性提及、中期、错主体、错日期与错列年继续拒绝。

随后真实库发现 Oracle 主表把括号减项写成负利息费用，阻挡正确附注。新增共享防线只在唯一可见标准 FASB 费用绑定为正、且与负展示值等额时拒收错误负主表值；不自动改主表符号，不影响原始负费用或收益符号。提取和 Committer 均检查原始绑定，旧值仅可通过显式来源复查和版本链纠正。

最终产品摘要为 `c517f320d19e77d9212e6dee72d965f74bc3f592523835b6fca41359e463409c`，见[候选快照](2026-11-04-other-b3-evidence/review/candidate-v2.json)；测试结束后的纯格式调整另存[格式快照](2026-11-04-other-b3-evidence/review/candidate-v2-formatted.json)，产品摘要未变。

| 验证 | 实测结果与适用边界 |
| --- | --- |
| 最终候选定向回归 | **723 passed，0 failed，0 skipped**；覆盖 B3、附注提交、借款来源纠正、事实优先级与真实主表提取，见[收据](2026-11-04-other-b3-evidence/review/duration-sign-final-tests-v2.xml) |
| 前一候选共享回归 | **2341 passed**，摘要 `6ac250b33de5064c663033e22034315ab44e424bb73f5722420d6f9b89d6982f`；发生在共享费用符号修复之前，不合并为最终候选全量成绩 |
| 静态检查 | 修改的五个产品文件及两个测试文件 Ruff 通过；四个 facts 产品文件 mypy 通过；B3 测试格式检查通过 |
| 持久资格与活跃值 | 自建 QA 库 9 份开发原件，**42/42 正例资格、440/440 反例拒绝、42/42 正例活跃值一致**，独立 reader/on 身份[修后回读](2026-11-04-other-b3-evidence/review/database-v1-resumed/completion-after-repair.json) |

复现最终定向测试（工作目录 `backend`）：`.venv/Scripts/python.exe -m pytest tests/test_note_durations.py tests/test_note_committer.py tests/test_debt_source_repair.py tests/test_facts_committer_rank.py tests/test_facts_extractor.py`。开发原件位于本地 `backend/var/samples`，并非随仓库分发的测试数据。

## 真实库接续与来源纠正

本次仅创建一个隔离 QA 库。首次完成 5 份，Oracle 摄取及事实作业完成后因活跃值不一致停止；保留[首次失败](2026-11-04-other-b3-evidence/review/database-v1/failure.json)。检查部分进度后复用该库与 Oracle 原摄取，接续完成 Oracle、CAT、SHW、AMGN，未重传已摄取原件。原 5 份和新 4 份使用不同生产器，属于**混合候选接续工程证据，不是同候选全量冷启动验收**；未执行重复上传专项。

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

48 个缺失正例全部保留。已定位的形态包括：KO 局部完整日期未传播到目标列；PCAR/ITW 年度主表原标题缺失；CMI/F 完整研发与工程费用行名未支持；DE/EMR 区域 Total 未支持且存在 thousand/million 原始单位冲突；HON 审计财务部分误继承 mda 状态。目前未根据这些独立失败修改产品规则，未发生独立转开发；后续用于修复时须先按发行人登记角色转换并保留首测，再补独立来源。

接续顺序：先登记上述失败发行人转开发并修共性证据机制，再补营销及其他不足指标的独立来源；冻结稳定候选后补同候选受影响共享回归和 C4 作业专项，最后完成 C5 来源消费与实际补缺影响登记。**B3 不关闭**，完整 C4/C5、独立补缺收益、WR/F-03 和生产启用仍开放。本次未 commit、push 或部署。
