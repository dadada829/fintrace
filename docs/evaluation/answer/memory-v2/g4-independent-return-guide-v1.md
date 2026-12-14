# G4 独立标注与签收回执

送审范围为五组各 12 个场景和 6 个权限与重放反例，共 66 题。题册和来源清单已绑定至下列空白表单，由独立侧按原件填写。 [题册及来源](g4-independent-handoff-v1.md)

| 文件 | 填写内容 |
|---|---|
| `gold-form.json` | 按题号和步骤填写 `expected`。可答步骤记录主体、期间、指标、口径、币种、单位、原值和对应 PDF 原格。`source_cells` 记录报告 ID、原件摘要、零基页索引和格坐标；同比题分别记录本期和基期。澄清、拒绝及隐藏内容按预期出口填写。`allowed` 和 `gold_episode_ids` 分别登记检查点可见候选及召回参考事件。 |
| `scoring-manifest-form.json` | 仅保留已签题作为正式独立组，按实际曝光检查填写 `exposure`，将 `score_step` 的 `expected`、`allowed` 和 `gold_episode_ids` 同步到正式判分题单。题号、脚本族、来源族由题册生成。 |
| `return-form.json` | 记录资料保管者、独立标注与复核人员、签收日期、已签和排除题号、分歧处理、标准答案和正式判分题单的文件 SHA-256。由保管者确认私有曝光范围和合格报告。 |

标注表中的步骤编号和选中材料以原题册为准。标准答案及含答案字段的判分清单由独立侧保管，交给运行方的是填完的 `return-form.json`。

从仓库根目录生成同版空表。

```powershell
.\backend\.venv\Scripts\python.exe scripts/adr0079_g4_handoff.py prepare <新输出目录>
```

核对返回的签收范围和每组缺额。

```powershell
.\backend\.venv\Scripts\python.exe scripts/adr0079_g4_handoff.py verify <签收回执.json>
```

独立侧在拥有私有附件时加上 `--gold <已封存的标准答案.json> --manifest <正式判分题单.json>`。工具会对照文件摘要、原题号和来源族，并逐题比较封存答案与实际判分输入。该检查属于首跑前的资料核对。 [G4 验收协议](../../fintrace-v1-acceptance.md#3-分阶段放行拟定值)

## 2026-12-10 逐题答案复核

按项目负责人指定的分工，由 Codex 依据原件标注、负责人复核。已完成全部 **66 道场景、211 个步骤**的标注。16 份官方 PDF 原件摘要一致，涉及 **36 个去重金额格**，同比题绑定同一报告的本期和比较列。M11 的招商轮船 2023 年报合并现金流量表题头核对为 PDF 第 110 页，金额在第 111 页。五组各 12 个脚本族通过题单结构预检。当前为待复核，产品请求和正式计分均为 0。 [逐题复核页](../../../../backend/var/g4-independent-20261207/owner-gold-review-20261210/review.html) · [核验记录](../../../../backend/var/g4-independent-20261207/owner-gold-review-20261210/review-check.json)

项目负责人随后回复「复核通过」。已封存 **66 道**的复核范围及题册、来源、答案摘要，复算 **16/16** 份原件摘要。已生成仅含操作与问题的运行题单。现有采集工具覆盖合成脚本和分项验收，整套 66 道真实 HTTP 首遍仍需接入会话、材料授权和回执采集。交接、判分及快路径计时工具的 **27 项**测试通过，正式请求与判分均为 0。 [负责人复核回执](../../../../backend/var/g4-independent-20261207/owner-gold-review-20261210/owner-review.json) · [运行题单](../../../../backend/var/g4-independent-20261207/owner-gold-review-20261210/runtime-scripts.json)

## 真实 HTTP 离线首遍

用隔离 PostgreSQL 通过正常摄取路径导入 **16/16** 份年报，提交 **2,341 条**活跃 Fact。正常应用启动后遍历 **66 道场景、211 个步骤**，封存 **474 次** HTTP 请求。四个澄清回填步骤因 API 未给出题册指定选项受阻。六道安全反例的 HTTP 结果和持久化状态逐项核对，覆盖跨用户、撤权、重置、同键重放、版本变化和发布前撤权。会话接口另有 **23 项**真库集成测试通过。采集阶段外部模型调用为 0，正式 G4 判分为 0。四道快路径补采 V1 侧回执，本轮不签收延迟门。 [采集器](../../../../scripts/adr0079_g4_http_collect.py) · [逐题核查](../../../../backend/var/g4-independent-20261207/http-first-v2-20261210/owner-gold-audit.json) · [封存汇总](../../../../backend/var/g4-independent-20261207/http-first-v2-20261210/verified-summary.json)

产品资格检查在主体解析前对整个会话材料执行单发行人约束。首遍共出现 **135 次** `profile_scope_ambiguous`，其中 **31 道**原应答题的判分步骤直接被这一检查拦截。修复应在材料准入时核对每份报告，在单轮执行时约束已解析的发行人及其原件范围。 [资格检查](../../../../backend/app/answer/a_share.py#L48) · [会话调用位置](../../../../backend/app/api/routers/conversations.py#L405)

## 多公司会话修复复测

会话逐份核对所选年报的身份、年份、权限和版本。通过核验的登记全称可参与主体匹配。明确点名、澄清回填和历史切换解析出发行人后，给取证服务传入该发行人的文档集合，发布时再次核对来源范围。新增真库回归覆盖上述路径，首轮 **205 项**定向测试通过，补全全称匹配后 **96 项**相关回归通过。 [修复入口](../../../../backend/app/api/routers/conversations.py#L405) · [单轮取证约束](../../../../backend/app/conversations/resolver.py#L687)

沿用同一语料和题面复测全部 **66 道题、211 个步骤**，留存 **478 次** HTTP 回执。原有 135 次 `profile_scope_ambiguous` 降至 0，原先因此被拦的 31 道应答题中有 **28 道**获得充分证据。应答题的充分交付由 **8 道增至 37 道**，原 8 道均保留。逐条核对 **162 个**已解析轮次和对应证据包，取证及发布来源均在该轮发行人的授权材料内。六道安全反例均通过状态与持久化核验。剩余差异包括金额与同比原格核验、历史召回、答案快照超限和冲突口径出口。外部模型调用与正式 G4 计分均为 0。 [修复前后对照](../../../../backend/var/g4-independent-20261207/http-scope-final-v2-20261210/company-scope-comparison.json) · [逐题核查](../../../../backend/var/g4-independent-20261207/http-scope-final-v2-20261210/owner-gold-audit.json)

## 2026-12-11 原表、同比和会话复测

原表扫描识别报表签章与有明确期初日期的政策调整附表。同比回读容许金额字框上下的空白，仍要求同份年报的唯一原格。单期金额在完整的事实和冲突复核后，可在金额一致且原格验证成功时引用对应报告期的年报。历史追问按同发行人、同指标和可比口径选择报告期。冲突口径直接澄清，年份选项来自当轮公司的已审核年报。无答案的超限快照仅保留诊断，已引用证据继续受发布约束。

用本轮未参与调参的 **8 份年报、6 家公司**完成 **15 道场景、37 个步骤、89 次 HTTP 请求**。四份报告的历史期序和冲突口径符合预期。三份报告的同比率及增减额与原格核对一致，一份因缺少已提交的本期 Fact 而未发布数字。两道缺少年份的题给出对应公司的正确选项，回填后都引用了原件。东航物流 2024 年经营活动现金流量净额在核对同额 Fact 后回引 2024 年报第 114 页。定向回归 **855 项通过**，独立延迟探针 **1 项跳过**。 [未调参年报核验](../../../../backend/var/g4-independent-20261207/followup-20261210/final-http-published-20261211/holdout-verification.json)

同一候选沿用封存语料和题面，完成 **66 道、211 个步骤、482 次 HTTP 请求**。应答题由 **37/46 提高到 46/46**，逐题核对金额、口径和原格。回应类型与预期不符由 **10 起降为 0**，快照超限由 **2 起降为 0**。历史召回及全部澄清选项通过复核，六道安全反例通过状态与持久化核验。两个按题意注入的执行失败均未写入答案或历史事件。**175 个**已解析轮次的取证范围、证据和已发布引用均绑定到单一发行人的授权报告。山东高速历史追问回到 2023 年报第 134 页。外部模型调用和正式 G4 计分均为 0。 [复测核验汇总](../../../../backend/var/g4-independent-20261207/followup-20261210/final-http-published-20261211/verified-summary.json)

## 2026-12-11 正式资格预检与延迟复核

正式资格预检未通过。原题及来源已在修复中曝光，正式签收和曝光登记未封存，独立计分分母为 **0**。沿用候选 `1613a7a91998` 对已经复核的原题重新采集和判分。五组各 **12/12** 道符合预期，安全反例 **6/6**，Recall@5 **100%（12 道）**，可答误澄清 **0/46**，越权检查点及意外执行错误均为 **0**。 [逐题复核与预检](../../../../backend/var/g4-independent-20261207/formal-review-20261211/review.md)

隔离会话服务和同机同库 HTTP 快路径分别测量 **40 对**。按逐对耗时差计算，新增 P95 分别为 **18.045 ms** 和 **22.691 ms**，均低于 50 ms。HTTP 的 V1 和 V2 绝对 P95 分别为 **163.370 ms** 和 **166.695 ms**，40 对答案和来源一致。两套探针均使用隔离测试材料，未调用外部模型。 [HTTP 探针回执](../../../../backend/var/g4-independent-20261207/formal-review-20261211/http-fast-path/report.json)

## 2026-12-11 新一批独立验收待复核

新题册包含 **66 道、222 步**，五个业务组各有 12 个脚本族，另有 6 道权限和重放反例。本机开发、校准、演示及已归档运行未发现本批发行人的使用记录。8 家发行人各提供 2023、2024 两份连续自然年度官方 PDF，覆盖 4 个非金融门类。三项基础指标在判分轮次各覆盖 8 家发行人。Codex 已标注 46 个不重复金额原格并复算 11 个同比步骤。项目负责人复核与本机之外的曝光确认待完成，产品请求、正式计分和外部模型调用均为 0。 [逐题复核页](../../../../backend/var/g4-independent-20261211/review-kit/review.html) · [复核包](../../../../backend/var/g4-independent-20261211/FinTrace-G4-review-v2-20261211.zip)

## 2026-12-11 新题正式首遍

项目负责人确认复核通过后封存 **66 道新题、16 份年报**。候选 `1613a7a91998` 使用隔离 PostgreSQL 和确定性会话 V2，采集 **222 步、494 次 HTTP 请求**。首遍 **23/66** 符合预期。精确主体、多焦点、复杂指代均为 **3/12**，历史召回场景和歧义处理均为 **4/12**，Recall@5 为 **33.3%（12 道）**，可答误澄清 **12/47**。四个回填步骤因未获得所需选项受阻。六道安全反例全过，另有 M23、M24、R31 的业务轮次在预期应澄清时给出答案。152 个已解析轮次的数据库证据与已发布引用均在当轮授权范围。外部模型调用为 0，本批未达标。 [封存与首遍逐题复核](../../../../backend/var/g4-independent-20261211/official-acceptance-20261211/review.md)

两套隔离快路径探针各测 **40 对**，隔离服务和同机同库 HTTP 逐对新增 P95 分别为 **16.892 ms** 和 **41.814 ms**，均低于 50 ms。四道登记的真实题中仅 **1 对**发布了可比证据，新增 **53.354 ms**。其他三对保留在分母，真实题快路径延迟门未通过。 [延迟明细](../../../../backend/var/g4-independent-20261211/official-acceptance-20261211/latency-review.json)

## 2026-12-11 跨年报修复与验证

问法解析支持带证券代码的公司简称、完整截止日、标点分隔和同比增减额，并检查主体、期间、口径及币种冲突。原表取证支持年报释义的单位分隔与自然年写法。报表仅印「元」时，可在同一份年报中核对记账本位币、折算政策和能够复算的合并附注。历史追问可提供已验证的全年期间选项。已解析但证据不足的轮次保留公司顺序，遇到同一公司的未决主题时要求澄清。

预先登记的 **4 份年报**来自 G3 资料库，未用于本轮规则调整。**19 个场景、27 步**经真实 HTTP 执行，**15/27** 步符合预期。七个冲突澄清全对，八个数值步骤与原格、授权来源和期间核对一致，来自万邦达与国民技术。博雅生物和国投智能仍有原表文本覆盖或人民币列示证据缺口。另有两组跨公司会话均验证了首家公司证据不足时的澄清行为。 [逐步核验](../../../../backend/var/g4-independent-20261211/generalization-repair/holdout-history-score.json) · [原表诊断](../../../../backend/var/g4-independent-20261211/generalization-repair/holdout-native-diagnostics.json) · [公司顺序核验](../../../../backend/var/g4-independent-20261211/generalization-repair/holdout-company-order-score.json)

候选 `599fc9ff0886` 对已揭榜的 66 道题完成 **222 步、496 次**真实 HTTP 请求，按原标准作开发复测。符合预期由 **23/66 升至 48/66**，Recall@5 由 **33.3% 升至 66.7%**，可答误澄清 **9/47**。六道安全反例通过，整套安全检查异常为 **0**。三个澄清回填仍受阻。165 个已解析轮次的取证和发布范围均符合各自授权。源库摘要一致，外部模型调用为 0。原表跨页布局、同比缺项和历史项回填仍有缺口，G4 尚未达到发布条件。 [开发复测评分及逐题明细](../../../../backend/var/g4-independent-20261211/generalization-repair/development-history-score.json)

会话定向回归 **160 项通过、1 项跳过**。全套复测之后重命名了一个局部变量。Ruff、mypy 和 **89 项**解析回归通过，五道受影响场景的 HTTP 结果、金额及引用来源与完整复测一致。 [复核对照](../../../../backend/var/g4-independent-20261211/generalization-repair/post-cleanup-verification.json)

## 2026-12-11 跨页原表、同版同比与历史回填

跨页核验使用同位页眉、分隔线及连续页码的组合证据。表后会计说明和折行签章仍需匹配各自的完整文本与物理位置。并排资产负债表独立核对左右日期列，并核对资产与负债权益的期末和比较期总计。人民币取证支持法定货币释义及附注中的期末折算政策和可复算金额。

同一公司选有多个财年的年报时，同比固定使用已授权且唯一的本期报告。专用同比 Fact 缺项时，正常会话可以引用该报告中同指标的本期原格与比较原格；已有事实发生金额冲突、原格不唯一或基期不符合要求时继续拒绝发布数值。新计算输入通过证据 ID 回查两个原格。历史回填保留单期值、同比率或同比增减额的选择。

本轮预先登记 **4 家发行人的 6 份报告**，来自此前 G1/G2/G3 资料库，未用于本轮调整规则。候选 `63e651ae81b6` 在该批年报上完成 **23/23 场景、29/29 步、81 次 HTTP 请求**。17 个直答、9 个同比步骤和 3 个澄清步骤符合预期，其中 4 次直答走原表回退，2 次同比使用新双原格回退。两类澄清回填均获得正确金额及来源，数据库取证范围核验异常为 0。 [金额、原格与回填明细](../../../../backend/var/g4-independent-20261211/cross-page-repair/holdout-final-verified.json)

同候选定向测试 **1,027 项通过、1 项跳过**，Ruff 和 mypy 通过。沿用封存的 **66 道题、222 步**做开发复测，共 **502 次 HTTP 请求**。原判分器要求同比输入绑定 Fact ID，按该判分器从 **48/66 升至 58/66**。据同一参考答案核对新增的双原格计算证据后，**62/66** 道符合预期。四道差额为已核对公式、金额、期间和两格引用的同比题。原先通过的场景均保留。Recall@5 为 **91.7%**，误澄清 **2/47**，澄清回填阻塞和安全检查异常均为 **0**。177 个已解析轮次的取证与发布范围均符合授权。源库摘要一致，模型调用增量与正式计分均为 0。 [原判分器成绩](../../../../backend/var/g4-independent-20261211/cross-page-repair/development-strict-score.json) · [双原格核验成绩](../../../../backend/var/g4-independent-20261211/cross-page-repair/development-native-score.json)

余下 E25 卡在利润表结束后跨页的会计说明，M28 和 X25 仍需澄清期间或主体，R30 在撤销其它报告授权后返回 403。须继续核验这些场景及正式发布门。

## 2026-12-11 跨页收尾、期间承接与撤权召回

合并利润表在前页尾部闭合时，可通过连续页码及下一张报表的起始位置核对下一页顶部的会计说明。只有说明内容、位置和边界均匹配时，才将其并入原表取证。期末余额转问现金流等期间指标时，由该发行人已核验的年度期间确定起讫日期。恢复历史问题后，省略主体和指标的同比追问继承已确认的会话条件。

多公司会话里，已核实答复及其历史记录依赖本轮取证和上下文实际涉及的文档。用户主动检索历史且未点名公司时，仅在仍有权访问的报告中查找；旧答复的来源被撤权后会隐藏，明确点名已撤权公司的请求仍返回 403。发布时仍复核文档身份及授权。

用预先登记的 **4 家发行人、6 份年报**验证，**11/11 场景、46/46 步、94 次 HTTP 请求**符合预期。共核验 33 个单期金额、4 个同比及 9 个撤权、隐藏和拒绝步骤，落库与授权来源检查异常为 0，外部模型调用为 0。跨页孤立说明的边界另以合成 PDF 验证，覆盖页码断裂、前页留白和夹有其他正文的反例。 [新年报逐步核验](../../../../backend/var/g4-independent-20261211/last-four-repair/holdout-frozen-score.json)

同一候选 `926973a9d09c` 对封存的 **66 题、222 步**做开发复测，共 **502 次 HTTP 请求**。原判分器成绩由 **58/66 升至 61/66**。另有 5 道同比题采用同份报告的两格原文作为计算输入，按封存参考答案核对金额、期间、公式和坐标后，**66/66** 道符合预期。Recall@5 为 **100%**，47 道可答题误澄清为 0，六道安全反例全部通过。180 个已解析轮次的授权来源检查异常为 0。源库摘要一致，外部模型调用与正式计分均为 0。 [原判分器成绩](../../../../backend/var/g4-independent-20261211/last-four-repair/development-strict-score.json) · [双原格核验成绩](../../../../backend/var/g4-independent-20261211/last-four-repair/development-native-score.json)

定向回归 **630 项一次通过、14 项按配置跳过**。一项测试首次在准备入库数据时出错，独立重跑通过。Ruff、格式及 mypy 检查通过。 [回归日志](../../../../backend/var/g4-independent-20261211/last-four-repair/regression.log) · [重跑日志](../../../../backend/var/g4-independent-20261211/last-four-repair/regression-rerun.log)

隔离服务和 HTTP 快路径各测 **40 对**，新增 P95 分别为 **22.699 ms** 和 **29.722 ms**。原登记的 **4 道真实题**均取得两组可比证据，新增 P95 为 **537.344 ms**，超过 **50 ms** 门槛。E21 为最大差值，V1 和 V2 的提交请求分别耗时 **4.939 s** 和 **5.476 s**，两组都未读历史。延迟仍是发布阻塞项。 [延迟配对明细](../../../../backend/var/g4-independent-20261211/last-four-repair/latency-review.json)

## 2026-12-11 真实题延迟诊断与修复

E21 的一次 V2 请求耗时 **3.289 s**，PDF 原表取证占 **2.806 s**，其中 PDF 工作进程占 **2.775 s**。另外，证券简称查询计划由文本页驱动，重复扫描版面块索引 **3,313 次**。改为先在已选报告和页范围内找候选、再校验来源类型和原生文字层后，同一 SQL 样本由 **148.727 ms** 降至 **2.069 ms**，返回相同三条声明。 [分段回执](../../../../backend/var/g4-independent-20261211/real-latency-repair/baseline-v2/E21.json) · [SQL 执行计划](../../../../backend/var/g4-independent-20261211/real-latency-repair/alias-plan-after.log)

PDF 表头定位和报告级列示复用一次文字提取，表格中的词按纵坐标缩小检查范围。E21 的冷扫描中，文字层提取次数由 **324 次降至 186 次**。四份对应利润表、现金流量表和资产负债表的完整取证结果保持一致。PDF 工作进程会复用同一摘要、同类报表下已成功核验的原表结果，每次仍先验证原件摘要。 [修复前 PDF 剖析](../../../../backend/var/g4-independent-20261211/real-latency-repair/before-pdf-profile.log) · [修复后 PDF 剖析](../../../../backend/var/g4-independent-20261211/real-latency-repair/cold-pass-pdf-profile.log)

候选 `986a0f6515de` 在未参与本轮优化的 **6 份年报**上通过 **11/11 场景、46/46 步**。原格、金额、授权和落库检查异常为 0。**418 项**定向回归以及 Ruff、mypy 通过。 [新年报核验](../../../../backend/var/g4-independent-20261211/real-latency-repair/holdout-final-score.json) · [回归日志](../../../../backend/var/g4-independent-20261211/real-latency-repair/regression-final.log)

最终候选按原协议重跑 **4 道真实题**，两组的金额、指标、期间与原格均与前一轮核验结果一致。隔离服务和 HTTP 探针各 **40 对**，新增 P95 为 **20.603 ms** 和 **32.106 ms**。同一工作进程预热两组后，四道真实题的新增 P95 为 **25.627 ms**，E21 的 V2 热请求耗时 **184.486 ms**。按原协议冷启动的新增 P95 为 **427.514 ms**，仍高于 **50 ms** 发布门槛。 [原协议复测](../../../../backend/var/g4-independent-20261211/real-latency-repair/final-latency/latency-review.json) · [热路径诊断](../../../../backend/var/g4-independent-20261211/real-latency-repair/warm-pairs/report.json)

冷启动配对的最大差值出现在 X32。另一次分段诊断中，该题 V1、V2 的请求分别耗时 **311.175 ms** 和 **404.461 ms**，其中事实证据组装与原表冲突复核合计分别耗时 **224.926 ms** 和 **254.450 ms**，发布分别耗时 **19.859 ms** 和 **26.442 ms**。 [V1 分段回执](../../../../backend/var/g4-independent-20261211/real-latency-repair/final-attribution-v1/X32.json) · [V2 分段回执](../../../../backend/var/g4-independent-20261211/real-latency-repair/final-attribution-v2/X32.json)

## 2026-12-11 事实证据组装与冲突复核冷启动修复

X32 的源格、同行格和表头格查询原先产生整表顺序扫描，检查约 **48.7 万格**。新查询先通过主键定位源格，再从相应表读取同行和表头，合并此请求中排名候选所需的格。实际执行计划返回相同 **27 格**，耗时从 **65.493 ms** 降至 **0.266 ms**。 [修复前执行计划](../../../../backend/var/g4-independent-20261211/cold-evidence-repair/cell-plan-before.log) · [修复后执行计划](../../../../backend/var/g4-independent-20261211/cold-evidence-repair/cell-plan-after.log)

事实证据组装和冲突复核在同一请求内共享已核验的 PDF 页，并检查新增的每一页。X32 原先依次读取第 127–128 页与第 127–131 页，复核现在只额外读取第 129–131 页。摘要不符或页码超界仍按原有方式退出。两次分段诊断中，V2 第二轮从 **466.603 ms** 降至最终候选的 **350.627 ms**，组装与复核合计从 **273.546 ms** 降至 **201.421 ms**。 [修复前分段](../../../../backend/var/g4-independent-20261211/cold-evidence-repair/baseline-v2/X32.json) · [最终候选分段](../../../../backend/var/g4-independent-20261211/cold-evidence-repair/after-final-v2/X32.json)

四个真实题按原协议进行首轮冷启动开发复测，新增 P95 为 **60.061 ms**，X32 是该轮最大差值。随后让每页的全文、数字词及原始行结构共用一次字层提取。对 5 份原件的 **263 页**，新旧的全文、词坐标和文字块完全一致。 [首轮延迟](../../../../backend/var/g4-independent-20261211/cold-evidence-repair/latency-review.json) · [逐页抽取对照](../../../../backend/var/g4-independent-20261211/cold-evidence-repair/native-text-modes.json)

最终候选在两批共 **12 份未用于本轮修复的年报**上验证，**34/34 场景、75/75 步**符合既有金额、原格与权限预期，落库来源异常为 0。**302 项**定向回归及 Ruff、mypy 通过。 [多公司与撤权验证](../../../../backend/var/g4-independent-20261211/cold-evidence-repair/final-multifocus-score.json) · [原格与同比验证](../../../../backend/var/g4-independent-20261211/cold-evidence-repair/final-original-score.json) · [回归日志](../../../../backend/var/g4-independent-20261211/cold-evidence-repair/regression-final.log)

最终候选 `06694d372b7e` 的 **4/4** 对真实题均取得可比证据，两组各题的金额、口径和原格沿用此前核验结果。隔离服务与 HTTP 探针各 **40 对**，新增 P95 分别为 **26.522 ms** 和 **33.520 ms**。真实冷启动新增 P95 为 **91.269 ms**，最大差值来自 E31，X32 为 **53.290 ms**。保留首轮记录；最终候选仍高于 **50 ms** 发布门槛。 [最终延迟](../../../../backend/var/g4-independent-20261211/cold-evidence-repair/final-latency/latency-review.json) · [原格一致性](../../../../backend/var/g4-independent-20261211/cold-evidence-repair/final-latency/evidence-comparison.json)

E31 的两次同版本 V1 冷启动补充诊断分别耗时约 **1.588 s** 和 **2.158 s**，其中 PDF 工作进程分别耗时 **1.479 s** 和 **2.061 s**。该对照记录相同版本下的运行波动，四对真实题的判分沿用原回执。 [首次 V1 回执](../../../../backend/var/g4-independent-20261211/cold-evidence-repair/e31-v1-control-1/E31.json) · [第二次 V1 回执](../../../../backend/var/g4-independent-20261211/cold-evidence-repair/e31-v1-control-2/E31.json)

## 2026-12-11 PDF 工作进程与真实题冷启动

对 E31 另做三次同版本 V1 冷启动分段。每次第三轮沿用首轮的 PDF 工作进程，进程外调度及传输约 **4–5 ms**，第三轮进程内用时 **1.591–1.651 s**。这三次未重现早先约 570 ms 的差值。可确认的成本主要在原页文字提取、表格识别和人民币列示复核。另一次性初始化开销主要出现在每次测量的首轮。 [进程分段记录](../../../../backend/var/g4-independent-20261211/native-cold-tail-repair/worker-comparison.log)

每份 PDF 在同次扫描内复用物理文字行、全文和文字块，用于报表边界、页脚、跨页排版和人民币列示核验。E31 第三轮的字层提取从 **394 次减至 227 次**；修复前后三次采样的进程内中位耗时分别为 **1.634 s** 和 **1.361 s**，其中人民币列示复核中位耗时从 **391.4 ms** 降至 **102.5 ms**。三次复测均得到相同数值与原件见证。 [修复后分段回执](../../../../backend/var/g4-independent-20261211/native-cold-tail-repair/candidate-2/E31.json)

未参与本轮修复的两批 **12 份年报**通过 **34/34 场景、75/75 步**，落库来源核验异常为 0。**368 项**定向回归以及 Ruff、mypy 通过。 [会话与权限](../../../../backend/var/g4-independent-20261211/native-cold-tail-repair/holdout-multifocus-score.json) · [金额与原格](../../../../backend/var/g4-independent-20261211/native-cold-tail-repair/holdout-original-score.json) · [回归记录](../../../../backend/var/g4-independent-20261211/native-cold-tail-repair/regression.log)

候选 `627f50cb488d` 按原协议复测全部 **4 对真实题**。两组的金额、口径与原格均和上一轮一致。隔离服务及 HTTP 探针各 **40 对**，新增 P95 分别为 **19.417 ms** 和 **32.417 ms**。真实题冷启动新增 P95 为 **166.395 ms**，四题逐对差值为 E21 **+166.395 ms**、E23 **+146.442 ms**、E31 **−210.512 ms**、X32 **+114.984 ms**。整体结果仍高于 **50 ms** 门槛。 [原协议复测](../../../../backend/var/g4-independent-20261211/native-cold-tail-repair/latency-review.json) · [原格一致性](../../../../backend/var/g4-independent-20261211/native-cold-tail-repair/evidence-comparison.json)

E21 的补充分段中，进程内扫描分别耗时约 **1.433 s** 和 **2.483 s**，调用中进程内扫描以外的时间约为 **2.891 s** 和 **4.143 s**。这组独立诊断同时观察到首轮进程初始化与扫描阶段的耗时波动，保留原协议的四对实测成绩。 [V1 分段](../../../../backend/var/g4-independent-20261211/native-cold-tail-repair/e21-followup-v1/E21.json) · [V2 分段](../../../../backend/var/g4-independent-20261211/native-cold-tail-repair/e21-followup-v2/E21.json)

## 2026-12-12 应用启动时初始化 PDF 工作进程

启用原表审计或回退的应用在开始接收请求前初始化一个 PDF 工作进程。初始化仅加载解析器并创建空白页，真实报告仍在授权请求中按原件摘要核验。初始化失败或超时时记录日志，应用继续启动，后续请求仍由原有预算和失败出口控制。

E21 的分段对照中，V2 首问从 **3.766 s** 降至 **1.483 s**，工作进程调用中扫描以外的耗时从 **2.470 s** 降至 **3.964 ms**。V2 应用初始化阶段从 **4.770 ms** 增至 **2.841 s**，该次测量中应用初始化与首问耗时之和从约 **3.77 s** 变为 **4.32 s**。V1 首问从 **3.954 s** 降至 **1.543 s**，应用初始化阶段从 **0.646 ms** 增至 **2.782 s**。首问仍需扫描报告并核验原格。 [基线分段](../../../../backend/var/g4-pdf-worker-startup-20261212/cold-baseline-v2/E21.json) · [候选分段](../../../../backend/var/g4-pdf-worker-startup-20261212/startup-candidate-v2/E21.json) · [启动耗时](../../../../backend/var/g4-pdf-worker-startup-20261212/startup-candidate-v2.log)

两批未用于本轮调整的 **12 份年报**通过 **34/34 场景、75/75 步**，授权来源与落库核验异常为 0。**351 项**定向回归通过，1 项整库迁移演练按其配置跳过。Ruff 和 mypy 通过。 [多公司核验](../../../../backend/var/g4-pdf-worker-startup-20261212/holdout-multifocus-score.json) · [原格与同比核验](../../../../backend/var/g4-pdf-worker-startup-20261212/holdout-original-score.json) · [回归日志](../../../../backend/var/g4-pdf-worker-startup-20261212/regression.log)

候选 `d5a7d8cf3509` 按原协议复测全部 **4 对真实题**，两组的金额、口径和原格均与前一轮一致。隔离服务和 HTTP 探针各 **40 对**，新增 P95 为 **10.818 ms** 和 **38.987 ms**。真实题逐对新增耗时为 E21 **−29.974 ms**、E23 **+188.270 ms**、E31 **+1,291.950 ms**、X32 **+28.288 ms**，新增 P95 仍高于 **50 ms** 门槛。 [四题复测](../../../../backend/var/g4-pdf-worker-startup-20261212/latency-review.json) · [原格一致性](../../../../backend/var/g4-pdf-worker-startup-20261212/evidence-comparison.json)

E31 补充分段中，两组第三轮均沿用各自首轮的 PDF 进程，均提取 **227 次**字层、识别 **6 次**表格。V1、V2 分别耗时 **1.784 s**、**2.484 s**，其中进程内扫描分别耗时 **1.675 s**、**2.351 s**，进程外调度和传输都约 **6–7 ms**。这组诊断的主要差异仍位于报告扫描。 [V1 分段](../../../../backend/var/g4-pdf-worker-startup-20261212/e31-after-v1/E31.json) · [V2 分段](../../../../backend/var/g4-pdf-worker-startup-20261212/e31-after-v2/E31.json)

## 2026-12-12 年报释义表扫描

上一轮 PDF 工作进程初始化改动已提交为 `fc3fb147`。较慢的 E31 分段中，V2 执行同一批表格识别和字层提取时分别多耗时约 **334 ms** 和 **149 ms**，进程 CPU 时间约多 **625 ms**。固定报告摘要、取证范围和进程启动方式，依次运行 V1、V2、V2、V1。两组扫描次数一致，V2 在第一对快 **18.891 ms**，在第二对慢 **99.931 ms**。运行时间随采样变化，早先慢样本的系统负载未单独测量。 [交错分段与证据对照](../../../../backend/var/g4-native-scan-tail-20261212/worker-summary.json)

E31 的释义页及允许的续页无受支持的单位行候选，但原路径在该范围运行了 **3 次**全页表格识别，释义检查耗时 **261–318 ms**。现在先用报告已读取的文字层检查是否有释义表头及可能包含单位行的页。只要有页同时含单位标签必需的「元」「万」，便按原路径检查栏位、续页、声明和歧义，允许单位文字分隔或折行。再次按相同顺序采集，E31 的全程表格识别从 **6 次降到 3 次**，字层提取从 **227 次降到 204 次**，四次进程内扫描中位耗时由 **1,383.034 ms** 降至 **1,088.643 ms**。两组各次金额和原件证据一致。 [分段记录](../../../../backend/var/g4-native-scan-tail-20261212/worker-comparison.log)

本轮改动前登记的两批共 **12 份年报**通过 **34/34 场景、75/75 步**。授权及落库来源核验异常和外部模型调用均为 **0**。**369 项**定向回归、Ruff 和 mypy 通过。 [会话与权限核验](../../../../backend/var/g4-native-scan-tail-20261212/holdout-multifocus-score.json) · [原格与同比核验](../../../../backend/var/g4-native-scan-tail-20261212/holdout-original-score.json) · [回归日志](../../../../backend/var/g4-native-scan-tail-20261212/regression.log)

候选 `df582d86371f` 沿用原协议采集 **4/4 对**真实题，两组各题的金额、口径和原格均与上一轮一致。隔离服务和 HTTP 探针各 **40 对**，新增 P95 分别为 **20.450 ms** 和 **20.895 ms**。真实题逐对新增耗时为 E21 **−145.218 ms**、E23 **+129.898 ms**、E31 **+55.411 ms**、X32 **+68.525 ms**。E31 的 V2 请求由上一轮的 **2.892 s** 降至 **1.208 s**。本轮真实冷启动新增 P95 为 **129.898 ms**，仍高于 **50 ms** 发布门槛。 [四题和探针复测](../../../../backend/var/g4-native-scan-tail-20261212/latency-review.json) · [原格一致性](../../../../backend/var/g4-native-scan-tail-20261212/evidence-comparison.json)

最大差值所在的 E23 另按 V1、V2、V2、V1 补采分段。两对 HTTP 新增耗时分别为 **−80.896 ms** 和 **+61.995 ms**，对应进程内扫描差值为 **−99.140 ms** 和 **+45.039 ms**。四次均提取 **299 次**字层并识别 **2 次**表格，进程内扫描约占最终请求耗时的九成，证据均与原协议实测一致。发布门沿用原协议回执。 [E23 补充分段](../../../../backend/var/g4-native-scan-tail-20261212/e23-diagnostic-summary.json)
