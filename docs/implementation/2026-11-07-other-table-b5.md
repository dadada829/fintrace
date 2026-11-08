# ADR-0069 B5：行业指标与特殊单位

2026-11-07 开工，B4 首批验收通过后进入 B5。**B5.1 贷款与存款、B5.2 集团年度净利息均通过冻结范围的独立资格和隔离真库验收**。手续费 v15 与欧洲年报表格来源工程验证已通过，五份完整原件 26/26 参考回读通过；收入、支出和净额独立覆盖仍为 0/2、1/2、0/2 家。已授权接入无表格标签年报的原文定位与回查，尚未实现。信用损失及每股收益仍开放。

## 首批 B5.1 合同（实现前登记）

- 来源：完整 HTML/iXBRL，同原件 FASB us-gaap 标准概念，复用 inline-source-v3 与唯一 Committer，不增加快照顶层字段或数据库迁移。
- `total_loans`：集团期末持有投资贷款账面余额，不含应计利息、已含递延项调整、未扣信用损失准备，标准概念 `FinancingReceivableExcludingAccruedInterestBeforeAllowanceForCreditLoss`。不混入扣准备后的净额、持有待售贷款、平均余额、承诺额度、资产质量组成、母公司或带维度余额。
- `deposits`：集团期末吸收存款负债总额，标准概念 `Deposits`。不接收资产端定期存款、计息/不计息/经纪/未保险/大额等组成、未来到期桶、平均余额或期间增减。
- 原始可见行列须独立证明完整口径和日期，标准概念不能覆盖矛盾的原文；净额、准备、发生额分别保留，不借短别名写进合计。裸 `Total` 须由完整贷款合计列或原表贷款主题与总计列共同证明；混合贷款/准备表只使用 Loans Total 列。年份分组列不能冒充期末合计。不能按公司或坐标放行。
- 原值、币种和倍率保留，不以净额推总额、不从差额造事实。首次/重复摄取保留主表，开发、独立发行人和自然新增分开记录。
- 每个指标至少两个未参与该轮调规则的发行主体；查看原文前登记来源，首次资格测量前冻结全部适用正反例。已有 B3/B4 银行来源只作开发，不重新宣称独立。

后续子批仍开放：净利息、手续费收入/支出/净额，信用损失当期计提与期末准备的分层；最后处理基本/稀释每股收益的币种/股单位。计算比率继续沿公式路径。本首批通过也不代表 B5 整体关闭。

## 实施与验收

规则已实现于 `note_banking.py`，抽取与持久 Committer 共用原始资格；后者在去重前从原表重建口径，拒绝同格改指标及伪报来源。不修改原金额、倍率或主表权威。共享来源语义门区分未扣准备贷款、扣准备净额及组成，字典同步明确 `total_loans` 的持有投资口径；旧贷款事实不自动重新解释。

真实银行续页需要原始列头与直接引言。C1 在修改采集/消费前登记两版[可选证据合同](2026-11-07-other-b5-evidence/format-contract-v2.json)：`inline-source-v3.scope_context.banking_header` 保存原表 ordinal、宽度、未经改写的表头、合并格和引言。正文、新附注或无关表截断继承；重复完整日期建立局部区域，不能从金额 context 借日期。续页只多出完全空白的尾列时保留原表头位置，任意尾列非空即截断。旧快照不改写；缺该可选证据的旧表仅保留自身已有证据支持的资格，不推断续页。

### 样本与历史失败

原件先登记，盘点原始可见格后冻结全部适用参考，再首次测量；SEC 单概念元数据只用于存在性筛选，不取其金额作答案。

| 批次 | 首次资格结果（正例；反例拒绝） | 后续角色 |
|---|---|---|
| a：HOMB | 4/8；341/341 | 词形失败后，发行人整体先转开发再修复；OZK 未取得原件，不记测量 |
| b：WSBF、OPHC | 0 正例；2/2 | 保留完整冻结分母，不增加正例覆盖 |
| c：FIBK、PFS、BHRB、HBT | 13/26；538/538 | FIBK、BHRB、HBT 整体转开发；PFS 首次 4/4，无规则调整反馈 |
| d：FFBC、FBNC、TCBK | 10/16；720/720 | TCBK 先转开发再修复；FBNC 首次 8/8；FFBC 无适用正例仍保留 |

截至 d 批的历史开发来源共九家（原 B4 四家及 HOMB、FIBK、BHRB、HBT、TCBK），冻结 **58 个正例、2146 个反例参考**。当时独立池含 PFS、FBNC 及无正例的 WSBF、OPHC、FFBC。FBNC 后因完整链路发现平均余额抢占期末值，已整体转开发；该旧独立覆盖及旧真库通过不作为最终验收，见下方接续。

盘点原始 JSON 共 91,130,816 字节，按[归档清单](2026-11-07-other-b5-evidence/inventory-archives-v1.json)无损压缩为 1,276,771 字节；六份 gzip 已核对原文和归档 SHA。原成功文件、旧预期、失败结果和角色转换均保留，未通过缩分母取得验收。

### 接续：撤回旧真库验收与补齐完整分母

旧候选 `bcfa510d…` 的真库测试虽退出成功，却允许 FBNC 的平均贷款余额作为主表冲突保留：6 条正例参考落到了两个错误活跃值。该成绩由 [业务拒绝收据](2026-11-07-other-b5-evidence/database-business-rejection-v1.json)明确撤回，原结果、schema 回收记录和 validation-v1 均原样保留。修复在原表完整平均余额标题可证明时，向已有行语义元数据登记 `banking_period=average`；抽取和持久写入口在权威排序、去重前拒绝。混合表的单个平均列不将整表标成平均；旧 L1 不自动升级。

| 接续批次 | 首次资格结果（正例；反例参考拒绝） | 后续角色 |
|---|---|---|
| e：STBA、AMAL、BMRC、CHMG、CZNC | 16/35；6131/6131 | 五家整体先转开发，再修完整贷款余额措辞、原主题与续页证据 |
| f：NRIM、PCB、ISTR、BCML、JMSB、OPBK | 16/24；6049/6049 | NRIM、PCB、OPBK 整体先转开发；ISTR、BCML、JMSB 首次全部通过并保留独立资格 |

f 在测量前冻结全部 **6073 条绑定参考（6061 个唯一源格）**，没有按当前命中生成答案。8 个漏收涉及贷款摊余成本列、`held-for-investment`/`Gross loans receivable` 及明确 `Total loans` 区域下的 `Subtotal`。规则仅接受完整摊余成本列，继续拒绝未偿本金、差额和公允价值列；Subtotal 还须最近原始独立小标题明确为完整贷款/存款、列为 Total，不能从其他区域借主题。登记见 [格式合同 v5](2026-11-07-other-b5-evidence/format-contract-v5.json)及各批角色转换收据。e/f 原始盘点另按[补充归档](2026-11-07-other-b5-evidence/inventory-archives-v2.json)无损压缩并核对原字节，原成功文件不覆盖。

当前开发集为 **18 家、117 个正例源格、12246 条反例参考（12236 个唯一反例源格）**。最终独立池保留所有未转开发来源的原冻结参考，含无正例来源，共 **12 个正例、2171 条反例参考（2163 个唯一反例源格）**；贷款由 PFS、BCML 两家覆盖，存款由 PFS、ISTR、BCML、JMSB 四家覆盖。重放不计为新一次独立试验或正式未见评测。

### B5.1 最终验证

候选 `e6bd0f91…` 的开发回归在 BHRB 续页宽度变异中失败：日期分支仍借用了不兼容表头的引言。原 [targeted-tests-v8](2026-11-07-other-b5-evidence/targeted-tests-v8.xml) 保留。按[格式合同 v6](2026-11-07-other-b5-evidence/format-contract-v6.json)统一验证继承证据的原始宽度、归档表头与额外空尾列，任何继承的日期、主题、列角色均通过同一兼容检查。未执行的真库计划 v3 保留为旧候选，最终使用 [v4](2026-11-07-other-b5-evidence/database-plan-v4.json)。

最终候选 `adea9c86…`：定向 **12919 通过**（含开发 117/117 正例、12246/12246 反例参考），共享 **792 通过**，两组有重叠、不相加。Ruff、格式和五个应用模块的 mypy 通过。同候选[独立重放](2026-11-07-other-b5-evidence/independent-acceptance-v2/qualification-v2.json) **12/12 正例、2171/2171 反例拒绝**，[逐指标发行人覆盖](2026-11-07-other-b5-evidence/independent-acceptance-v2/coverage-v2.json)均达标。

既有 QA 数据库中新建隔离 schema，首次摄取五份完整原件，保留自然主表。四家独立主体 12 条参考与 FBNC 开发回归 8 条参考均核对正确活跃值、P2 查询和 P5 原格。共 **20/20 参考、16 条唯一已核对活跃事实**，其中 8 条来自附注。按指标分开记录：

| 指标 | 正确参考 | 唯一已核对活跃事实 | 其中附注 | 同值主表参考 |
|---|---:|---:|---:|---:|
| 持有投资贷款期末余额 | 10/10 | 6 | 4 | 6 |
| 吸收存款期末总额 | 10/10 | 10 | 4 | 6 |

FBNC 2024/2023 两期的活跃贷款余额分别为 **8,094,676 / 8,150,102 千美元**，原平均余额错值未抢占。五份原件的重复执行均无新写入或替换，同格伪造指标均在去重前拒绝。模型调用为零，自有 schema 已回收。见[真库结果](2026-11-07-other-b5-evidence/database-result-v2.json)及[最终验证与复跑命令](2026-11-07-other-b5-evidence/validation-v2.json)。

8 条活跃附注事实是本次只读复核的来源统计，旧新完整库对照及业务净新增未测。此次未执行 B5 专属 HTTP 发布、浏览器或生产迁移；旧 L1 和历史 `total_loans` 的重建评估、WR/F-03、正式评测及生产启用继续单列。

## B5.2 开发盘点

从 [18 份已曝光原件](2026-11-07-other-b5-evidence/b52-development-registration-v1.json) 的 `other` 表盘点 [704 条可见绑定](2026-11-07-other-b5-evidence/b52-development-inventory-v1.json)，其中 `InterestIncomeExpenseNet` 52 条、`InterestIncomeExpenseAfterProvisionForLoanLoss` 37 条。净利息原文涉及对冲组成、带维度分部、归入 `other` 的原始主表，以及 WAL/CHMG 共五格带明确合并列、无维度的附注候选。后者仍须按完整年度和附注来源冻结参考；扣准备后的净利息行不能冒充净利息或信用损失计提。手续费标签中已有投资银行、保险、专业费等组成例，尚未登记集团收入、支出和净额的分别映射。本盘点不产生准入、不计独立样本，未修改 B5.1 验收候选。

## B5.2 集团年度净利息

集团年度净利息使用 `InterestIncomeExpenseNet` 和原文年度合计。显式合并列可继承兼容续页的原表头，期间取目标区域原文。分部对账中的 `Total`、带发行人名称的合并列及前文母公司范围冲突，须有同原件集团利润表的期间、币种、金额和标准绑定共同证明。单列收入费用附注以同原表的两条完整利息收支核对净额，事实取原有净利息格。无维度、原币、倍率、金额及来源仍由抽取和唯一写入口复查。见[初始合同](2026-11-07-other-b5-evidence/b52-net-interest-contract-v1.json)、[范围复查](2026-11-07-other-b5-evidence/b52-net-interest-contract-v2.json)、[年度区域](2026-11-07-other-b5-evidence/b52-net-interest-contract-v3.json)及[独立净利息披露](2026-11-07-other-b5-evidence/b52-net-interest-contract-v4.json)。

扣除信用损失计提后的净利息有独立概念和行义。共享来源门在匹配及持久写入前拒绝将该行写为计提前净利息、纯利息收支或计提金额。PFS 原先被这一行占用的计提事实已定位到错误来源，正确的 `Provision charge for credit losses` 原行仍缺独立映射，纳入信用损失子批。

| 独立批次 | 首次正例通过 | 首次反例拒绝 | 整体转开发的发行人 |
| --- | ---: | ---: | --- |
| [a](2026-11-07-other-b5-evidence/b52-independent-a/qualification-v1.json) | 3/9 | 277/277 | SNV、VLY |
| [b](2026-11-07-other-b5-evidence/b52-independent-b/qualification-v1.json) | 1/10 | 185/185 | SOFI、DFS、OFG、RNST |
| [c](2026-11-07-other-b5-evidence/b52-independent-c/qualification-v1.json) | 4/21 | 138/138 | NTRS、SCHW、RJF、BOH |

候选 `f8b8d30c…` 的开发定向 **584/584**，涵盖 39 个正例及 540 条反例参考。贷款存款续页及平均余额兼容检查 **11/11**。保留的 25 份独立原件重放 **6/6 正例、340/340 反例**，FNB 和 AXP 各三格。转开发和无正例来源按原登记保留，重放沿用原分母。见[独立重放](2026-11-07-other-b5-evidence/b52-independent-acceptance-v1/qualification-v1.json)及[定向结果](2026-11-07-other-b5-evidence/b52-targeted-v3.xml)。

同候选共享检查 **3023/3023**。隔离 QA schema 首次摄取 FNB、AXP、WAL 和 RJF 四份完整原件，验证快照恢复、重复执行、伪造候选拒绝、P2 查询和 P5 原格回读。独立来源 6 条及开发来源 9 条共 **15/15 参考通过**，对应 **12 条唯一已核对活跃事实**，其中 6 条来自附注。FNB 和 AXP 的 6 条独立参考保留同值主表。模型调用为零，隔离 schema 已回收。见[真库收据](2026-11-07-other-b5-evidence/b52-database-result-v1.json)及[验证与复跑命令](2026-11-07-other-b5-evidence/b52-validation-v1.json)。

净利息冻结范围的独立验证和写入验收通过。活跃附注数量属于本次 QA 来源统计，历史新旧库业务增量、专属发布与浏览器、WR/F-03 及生产生效仍单列。

## B5.2 手续费开发来源

IFRS 2024 分类表分别声明 `FeeAndCommissionIncome`、`FeeAndCommissionExpense` 和 `FeeAndCommissionIncomeExpense`。这三个元素对应收入、支出和净额三种事实身份。五份开发用 20-F 的原始盘点有 **236 条绑定**，其中 **42 条**位于 `other` 表并具备可见、无维度年度 context。汇丰和德银提供三口径原格及括号支出，巴克莱提供同表的 IFRS 15 组成边界，桑坦德提供无行名合计和法定与管理结果的对账形态。UBS 的本次表格盘点未发现三个目标绑定。下一批需冻结真实集团年度正反例、币种和支出符号合同，再验证独立发行人和持久链路。见[官方元素定义](https://xbrl.ifrs.org/taxonomy/2024-03-27/full_ifrs/full_ifrs-cor_2024-03-27.xsd)、[开发登记](2026-11-07-other-b5-evidence/b52-fees-c0-acquisition-plan-v1.json)及[原格盘点](2026-11-07-other-b5-evidence/b52-fees-c0-inventory-v1.json.gz)。

原格已给出两个验收约束。汇丰、德银和巴克莱的括号支出对应正的借方绑定，须保留括号原文和独立的符号证据。德银 FY2023 的收入、支出、净额分别为 11,657、2,452、9,206 百万欧元，按两个已舍入的组成相减为 9,205。净额资格须以独立原格和范围证明为准。见[德银 20-F 原件登记](2026-11-07-other-b5-evidence/b52-fees-c0-registration-v1.json)。

### 手续费实现与验收边界

三个 IFRS 2024 标准元素分别映射 `fee_commission_income`、`fee_commission_expense`、`net_fee_commission_income`；抽取和唯一写入口共用原格资格。完整集团年度、收支及净额身份、币种、倍率、维度与组成列分别复查，净额不由收支相减生成。多级附注编号、页眉表中的附注标题、年度分区、完整服务手续费名称及匿名合计均从原始布局读取，无公司或坐标准入名单。

括号支出只在正借方标准绑定及完整口径成立时归一，保留原文。独立证明版本 `p5-b52-fee-expense-v1` 无损封存完整来源，恢复后重新判资格；编码上限仍为 2 MiB，仅该版本解包上限为 8 MiB，旧 B3/B4 版本不扩容。分部及相关方列不能因标准概念或相同金额获得集团身份；无行名净额须有同年度完整收支三行及独立主表净额，不能以自己的附注佐证自己。见[初始合同](2026-11-07-other-b5-evidence/b52-fees-contract-v1.json)及[边界补充](2026-11-07-other-b5-evidence/b52-fees-contract-v11.json)。

| 批次 | 首次正例通过 | 首次反例拒绝 | 后续角色 |
| --- | ---: | ---: | --- |
| 原开发五家 | 12/36 | 200/200 | 开发 |
| a | 0/62 | 524/524 | 九家有正例发行人整体转开发 |
| b：KB、WF、SHG | 0/27 | 982/982 | 三家整体转开发 |
| c：BSBR、BAP、BSAC | 0/12 | 805/805 | BAP、BSAC 整体转开发 |
| d：INTR、NU | 3/6 | 59/59 | INTR 转开发，NU 收入三格保留独立 |
| e：恢复的 IFS | 0/6 | 65/65 | IFS 整体转开发 |
| f：加拿大三家 | 0 正例 | 26/26 | 只有组成或扩展元素，不增加正例覆盖 |
| g：SUPV、BBAR | 0/18 | 197/197 | 两家整体转开发 |
| h：Kaspi、ICICI、HDFC | 0/6 | 234/234 | Kaspi 整体转开发，其余无正例 |
| i：BLX、PAGS、STNE | 0/9 | 63/63 | BLX 整体转开发，其余无正例 |
| j：XP | 0 正例 | 21/21 | 佣金收入为组成，佣金与激励成本为较宽身份 |
| l：SMFG | 0/3 | 65/65 | 发行人整体转开发，隐藏排版美元符号与可见日元冲突，币种修复待办 |

所有角色转换均在使用失败修规则前登记，原首测和完整分母保留，修复后只计开发回归。IFS 的中断与恢复收据保留；XP 最初候选编号有误且未取得原件，更正后另行登记为 j 批，旧错误计划及失败收据未改写。

完整开发回归 v5 的六个失败揭示参考答案错误：KB 表 1223 行 27、SHG 表 1896 行 21 的六个年度支出原格，被错误叙述为绑定收入概念并冻结为反例。原 HTML 与冻结盘点均明确绑定 `FeeAndCommissionExpense`。另存[原始标签及参考更正](2026-11-07-other-b5-evidence/b52-fees-independent-b/reference-correction-v1.json)和 v2 预期；原首测、原预期及失败回归均保留，完整分母未减。该更正不涉及产品规则、不计算法修复收益，也不把已转开发发行人恢复为独立。

候选 [v7](2026-11-07-other-b5-evidence/b52-fees-candidate-v7.json) 的应用源码与 v5 相同，修正后的开发分母为 **185 个正例、2856 个反例参考**，[定向检查](2026-11-07-other-b5-evidence/b52-fees-targeted-v6.xml) **3126/3126 通过**（包括完整开发源格、归一证明及币种检查），[共享检查](2026-11-07-other-b5-evidence/b52-fees-shared-v3.xml) **173/173 通过**；两组有重叠，不相加。Ruff、格式及四个应用模块的 mypy 通过。同应用候选[保留独立来源重放](2026-11-07-other-b5-evidence/b52-fees-independent-acceptance-v1/qualification-v1.json)通过 **3/3 正例、314/314 反例拒绝**。全部独立正例来自 NU 的收入；支出和净额均无独立正例发行人，三项都未达到每项两家的[覆盖门槛](2026-11-07-other-b5-evidence/b52-fees-independent-acceptance-v1/coverage-v1.json)。这是公开历史开发验证，不是正式未见评测。SMFG 的非自然年度完整原件已在 l 批先登记并冻结全部 68 条手续费绑定，再首次测量，结果为 [0/3 正例、65/65 反例拒绝](2026-11-07-other-b5-evidence/b52-fees-independent-l/qualification-v1.json)。[原文复查](2026-11-07-other-b5-evidence/b52-fees-independent-l/currency-review-v1.json)确认美元符号位于 `visibility:hidden` 的排版行，可见金额和绑定币种为 JPY；当前以 `unit_unsupported` 漏收。该发行人已在使用失败调规则前整体转开发，修复待办；原费用总支出和净额使用发行人扩展元素，仍不计本批三种标准元素的正例。后续三格失败不并入此前 v7 的 185/2856 开发成绩，也不增加独立覆盖。

[首轮真库计划](2026-11-07-other-b5-evidence/b52-fees-database-plan-v1.json)冻结五份完整原件及 **15 条参考**，覆盖德银括号支出与 2023 独立舍入净额、桑坦德匿名合计及法定净额、NU 独立收入、Kaspi 财报合计列和 BLX 无行名净额。首跑在同格拒绝事件的去重断言处失败，随后在独立保存点中逐个核对拒绝。第二次运行中断时仅有德银与桑坦德落盘，未产出完整结果。按两份原件的摘要、大小、发行人和测试实体核实临时 schema 归属后回收。见[中断收据](2026-11-07-other-b5-evidence/b52-fees-database-interruption-v2.json)。

### 手续费接续验证

候选 v8 从 HTML 币种线索中排除隐藏排版行，保留其网格、坐标和原文。SMFG 第 621 表以原始 JPY 单位复查，三个截至 3 月 31 日的完整年度收入格均通过，65 个反例均拒绝。Aegon 的 `On December 31` 行位于独立的年度手续费收入附注，三期均有完整年度 context 及同原件集团利润表的同额标准绑定。修复后通过 3/3 正例、71/71 反例。两家均保留 0/3 的独立首测并整体转开发。见[规则边界](2026-11-07-other-b5-evidence/b52-fees-contract-v12.json)、[SMFG 重放](2026-11-07-other-b5-evidence/b52-fees-independent-l/development-replay-v2.json)和[Aegon 重放](2026-11-07-other-b5-evidence/b52-fees-independent-m/development-replay-v2.json)。

n 批新登记六家发行人，120/120 反例拒绝。Sun Life 的独立 HTML 附件内有目标标签，引用的 context 和单位资源未随附件提供；按首批单原件合同保留为资源缺失反例。[合并独立池](2026-11-07-other-b5-evidence/b52-fees-independent-acceptance-v2/qualification-v1.json)涵盖 19 家发行人的 56 份原件或附件，3/3 正例和 434/434 反例通过。正例仍仅来自 NU 的收入，支出和净额均为零家，三项均未达到每项两家的[独立覆盖门槛](2026-11-07-other-b5-evidence/b52-fees-independent-acceptance-v2/coverage-v1.json)。

候选 v8 的[定向及共享检查](2026-11-07-other-b5-evidence/b52-fees-targeted-shared-v8.xml)共 **3399/3399**。其 7 份原件真库计划未执行，由包含 Westpac 的后续计划接替。

Westpac 2025 年报附注 4 含三种完整集团口径，附注 2 的法定净额列独立核对同原件集团利润表。首测 **0/12 正例、156/156 反例拒绝**，整家转开发。候选 v9 使用明确列报声明和同表一致的原始单位将裸 `$m` 识别为 AUD，保留显式币种与冲突单位约束。原 `Income Statements` 标题须配合独立年度声明和 `Consolidated` 列；分部附注只接收经主表原格复查的 `Income Statement` 列。开发重放通过 **12/12 正例、156/156 反例拒绝**。见[首测](2026-11-07-other-b5-evidence/b52-fees-independent-o/qualification-v1.json)、[边界](2026-11-07-other-b5-evidence/b52-fees-contract-v13.json)及[重放](2026-11-07-other-b5-evidence/b52-fees-independent-o/development-replay-v2.json)。

p 批从 SEC 季度申报索引另登记六家发行人。[首次测量](2026-11-07-other-b5-evidence/b52-fees-independent-p/qualification-v1.json)为 **0/9 正例、216/216 反例拒绝**。瑞典出口信贷公司附注 3 分别列报收入、借方支出和有负号绑定的净支出，三种原格均因附注语义资格漏收。q 批补取 Lloyds Bank 审计附件并登记 Fairfax。[首次测量](2026-11-07-other-b5-evidence/b52-fees-independent-q/qualification-v1.json)为 **0/9 正例、122/122 反例拒绝**，Lloyds Bank 的 `Total£m` 年度集团列未准入。两批的 18 个漏收均保留。同候选计入新增首测后合计 **3/21 正例、772/772 反例拒绝**，逐项发行人覆盖仍为 **1/0/0**。见[同候选独立覆盖](2026-11-07-other-b5-evidence/b52-fees-independent-coverage-v9.json)。

[真库计划 v4](2026-11-07-other-b5-evidence/b52-fees-database-plan-v4.json)纳入原五份及 Aegon、SMFG、Westpac 三份原件，共 **25 条参考**。v9 的[定向回归](2026-11-07-other-b5-evidence/b52-fees-targeted-v9.xml) **3371/3371**，包括全部 **203 个正例、3148 个反例**。[共享检查](2026-11-07-other-b5-evidence/b52-fees-shared-v9.xml) **197/197**，两组有重叠。Ruff 与六个应用模块的 mypy 通过。手续费及 B5 整体保持开放。

v4 在 NU 的 P2 活跃值唯一性检查处失败。NU 的审计主表与附注都报告 **1,886,032 千美元**，摘要表的 **1,886.0 百万美元** 因原倍率不同而占用独立事实身份。保留[业务拒绝收据](2026-11-07-other-b5-evidence/b52-fees-database-business-rejection-v4.json)并回收隔离 schema。NU 在修规则前[整家转开发](2026-11-07-other-b5-evidence/b52-fees-independent-d/role-transition-v2.json)，此前的独立首测仍为历史成绩。

v10 在普通 HTML 手续费抽取和唯一写入口统一要求原始财报权威，附注沿用原格复查。写入读取持久表的来源证明。较早的 HTML 表在没有保存财报权威证明时，需重新摄取后再写该类事实。见[合同补充](2026-11-07-other-b5-evidence/b52-fees-contract-v14.json)及[聚焦真库计划](2026-11-07-other-b5-evidence/b52-fees-database-plan-v5.json)。

v10 的 NU 定向 **25/25**，共享 **125/125**，其中两个用例在对齐 SQL 返回列数的测试替身后通过，应用候选未变。Ruff 和四个应用模块的 mypy 通过。聚焦 QA 完整摄取 NU、Kaspi、BLX 三份原件，**8/8 参考**通过，分别对应 3 条审计主表和 5 条附注活跃事实。NU 三个年度均只返回精确主表金额，伪造主表权威的摘要原格被拒绝。重复执行和 P2/P5 原格回读通过，模型调用为零，隔离 schema 已回收。八份原件的同候选全量复查仍待完成。见[验证汇总](2026-11-07-other-b5-evidence/b52-fees-validation-v10.json)及[真库收据](2026-11-07-other-b5-evidence/b52-fees-database-result-v5.json)。

NU 转开发后的[独立池重放](2026-11-07-other-b5-evidence/b52-fees-independent-acceptance-v3/qualification-v1.json)为 **0/18 正例、751/751 反例拒绝**。收入、支出、净额当前均缺少独立正例发行人。瑞典出口信贷公司与 Lloyds Bank 的 18 个漏收、完整同候选真库复查和独立覆盖均继续开放。

### 手续费同候选复查

瑞典出口信贷公司和 Lloyds Bank 家族已在修规则前整体转开发。前者用原附注的收支小节标题限定裸合计，净支出行须有标准净额概念及明确负号绑定。后者带币种和倍率的集团 `Total` 列须与同原件审计主表的标准绑定一致。三种口径仍各取原格。两处形态及拒绝边界的[定向检查](2026-11-07-other-b5-evidence/b52-fees-new-shapes-targeted-v12.xml) **176/176**。见[合同补充](2026-11-07-other-b5-evidence/b52-fees-contract-v15.json)。

新登记的 r 批[首测](2026-11-07-other-b5-evidence/b52-fees-independent-r/qualification-v1.json) **116/116 反例拒绝**，没有完整且受支持的正例。[保留独立池重放](2026-11-07-other-b5-evidence/b52-fees-independent-acceptance-v4/qualification-v1.json) **711/711 反例拒绝**，三种口径的独立正例发行人数仍为零。保留已转开发来源的原首测和原分母。

候选 v12 的[真库计划 v7](2026-11-07-other-b5-evidence/b52-fees-database-plan-v7.json)冻结此前八份及两份新修复原件，共 **31 条参考**。沿用同一 QA 数据库，三个随机隔离 schema 分别记录回执。候选 v11 在类型预检后被替换，其真库计划未执行。

v12 工程验收通过。完整定向与共享检查 **3665/3665**，包含 **224 个开发正例和 3325 个反例**。十份完整原件的隔离 QA **31/31 参考**通过，核对到 **30 条唯一活跃事实**，其中 **25 条来自附注**。重复执行、P2 查询和 P5 原格回读均通过，三个 schema 已回收。见[同候选验证汇总](2026-11-07-other-b5-evidence/b52-fees-validation-v12.json)。

SEC 附注披露索引筛出 151 份带目标标准标签的年报或修订年报，涉及 128 家发行人。仅用索引定位候选，金额和资格均以注册后的原件冻结。Marex 九个集团年度正例首测全部漏收，其中六格缺少表外年度标题识别，三格的 `income/(expense)` 行名未准入。计入 s、t 两批后，同候选独立结果为 **0/9 正例、908/908 反例拒绝**，三项独立覆盖仍为零。见[索引筛查](2026-11-07-other-b5-evidence/b52-fees-discovery-fsnds-v2.json)和[独立测量汇总](2026-11-07-other-b5-evidence/b52-fees-independent-coverage-v12.json)。

2026-11-08 接续。Marex 在修规则前[整家转开发](2026-11-07-other-b5-evidence/b52-fees-independent-s/role-transition-v1.json)。分部年度表题只用于紧接其后的原表，在合计列缺少年份时还须有同原件审计集团主表的精确标准绑定。`income/(expense)` 仍取原净额格的绑定与可见金额。Marex 的原参考和日期冲突检查共 **74/74**。候选 v13 的[完整真库计划](2026-11-07-other-b5-evidence/b52-fees-database-plan-v8.json)保留十份原件并加入 Marex，冻结 **34 条参考**。见[合同补充](2026-11-07-other-b5-evidence/b52-fees-contract-v16.json)和[定向记录](2026-11-07-other-b5-evidence/b52-fees-marex-targeted-v13.xml)。

v13 **工程验收通过**。同候选的完整定向与共享检查 **3739/3739**，覆盖 **233 个开发正例和 3388 个反例**。十一份完整原件在隔离 QA 中通过 **34/34 条参考**，对应 **33 条唯一活跃事实**，其中 **28 条来自附注**。Marex 的收入、支出和净额均完成写入、重复执行与 P2/P5 原格回读。三个 schema 已回收，模型调用为零。见[同候选验证汇总](2026-11-07-other-b5-evidence/b52-fees-validation-v13.json)。

独立验收仍开放。补齐首批分类表覆盖时间内的 SEC 索引后，累计检查 19 个发布批次，按三种标准标签定位 155 个年度申报或修订记录，涉及 130 家发行人。交叉核对 2025 年前两个季度的净额标签后，未增加候选原件。Genetic Technologies 的主表与分部附注对同一佣金金额使用了净额与支出两种标准概念，无法证明同一完整集团口径。Marex 整家转开发后，v13 的 38 家独立发行人合计 **894/894 反例拒绝**，收入、支出、净额分别缺少独立正例发行人，每项仍需至少两家。见[独立验证与来源筛查汇总](2026-11-07-other-b5-evidence/b52-fees-independent-coverage-v13.json)。

2026-11-08 补查 20-F、40-F 及其修订之外的 SEC 表单。在 19 个索引批次中定位 **107 个申报记录、47 家发行人**。其中 21 个净额标签命中，18 个来自已曝光的开发发行人家族，另外三个原件的净额标签绑定到咨询协议或承诺费回售金额。收入和支出按索引优先选取原件复查。Murano 年度主表的 `Fees` 与销售佣金、管理费及行政费用分别列示。Bioceres 的金融佣金为三个月和六个月口径，且可见数值所在原件不含独立上下文及单位资源。

同一 v13 候选新增登记 **21 份 HTML 原件、9 家独立发行人**，实测 **212/212 条冻结反例拒绝**，无新增正例。累积 **47 家、1106/1106 条反例拒绝**，手续费收入、支出、净额各为 **0/2 家独立正例发行人**。沿用已有 v13 工程及隔离 QA 结果。见[补充验收汇总及净额逐项处置](2026-11-07-other-b5-evidence/b52-fees-independent-coverage-v13-supplement-v1.json)。

同日续查剩余年报的收入、净额及主表支出命中，并补选其他表单。32 个申报记录取得 **39 份独立 HTML 原件**，含单独登记的 SEC iXBRL 附件。BMO 2025 年报的标准收入标签只覆盖证券业务佣金及手续费，承销费等收入另列，且数值附件与上下文及单位资源分属不同 HTML。SK Telecom 主表的佣金与客户合同获取和续约渠道相关。Okeanis 主表的佣金是经纪佣金，向租船人提供的佣金折让另计入收入。逐格测量覆盖本批所有能定位到表格坐标的目标标签格，叙述或隐藏标签另留原件记录。见[来源预检](2026-11-07-other-b5-evidence/b52-fees-independent-y/original-preflight-v1.json)和[资格回执](2026-11-07-other-b5-evidence/b52-fees-independent-y/qualification-v1.json)。

同一 v13 候选 **102/102 条新增反例正确拒绝**，累计登记 **64 家发行人**，通过 **1208/1208 条冻结反例**。手续费收入、支出、净额仍各为 **0/2 家独立正例发行人**。[SEC 数值索引交叉核对](2026-11-07-other-b5-evidence/b52-fees-discovery-fsnds-num-core-v1.json)覆盖 2024Q4 至 2025Q3 的 2730 个申报记录和三种标准概念，207 个命中全部已在展示索引登记。

### 集团年度费用按性质分类附注

补查余下 137 个 SEC 展示索引命中，登记 176 份 HTML 原件及单独附件。v13 在 DoubleDown、LG Display 和 Gravity 的年度合并附注上 **0/11 正例、17/17 反例拒绝**，其余冻结参考 **300/300 反例拒绝**。全部 19 批数值索引对照完成，7012 个申报记录中三种标准标签的 262 个命中均已在展示索引登记。见[原件登记](2026-11-07-other-b5-evidence/b52-fees-independent-z/registration.json)、[首测](2026-11-07-other-b5-evidence/b52-fees-independent-z/anchor-qualification-v1.json)、[其余参考首测](2026-11-07-other-b5-evidence/b52-fees-independent-z/remainder-qualification-v1.json)及[数值索引补查](2026-11-07-other-b5-evidence/b52-fees-discovery-fsnds-num-rest-v1.json)。

先将 [DoubleDown 整家转开发](2026-11-07-other-b5-evidence/b52-fees-independent-z/role-transition-v1.json)。费用性质分类表使用紧邻的原始年度题注和表尾覆盖成本及其他经营费用的合计说明，原行仍须是完整手续费及佣金支出。第一轮修复 **5/11 正例、17/17 反例拒绝**。随后将 [LG Display 整家转开发](2026-11-07-other-b5-evidence/b52-fees-independent-z/role-transition-v2.json)，修正合计行标签中带脚注和货币符号的识别。最终 v15 的[逐格复验](2026-11-07-other-b5-evidence/b52-fees-independent-z/anchor-qualification-v3.json) **11/11 正例、17/17 反例拒绝**。其中 Gravity 保留独立角色，**3/3 年度支出正例**和 **3/3 销售及管理费用子项反例**通过。支出已有 **1/2 家**，收入和净额各为 **0/2 家**。

v15 **工程验收通过**。定向与共享检查 **3764/3764**，Ruff 和两个变更模块的 mypy 通过。剔除转开发发行人后，[同候选独立池](2026-11-07-other-b5-evidence/b52-fees-independent-coverage-v15.json)登记 **122 家发行人**，复验 **3/3 正例、1511/1511 反例**。[隔离 QA](2026-11-07-other-b5-evidence/b52-fees-validation-v15.json)的 **14 份完整原件通过 43/43 条参考**，对应 42 条唯一活跃事实，其中 37 条来自附注。Gravity、DoubleDown 和 LG Display 的三份年报合计 9 条参考。重复执行和 P2/P5 原格回读通过，四个临时 schema 已回收，模型调用为零。

### 手续费来源接续审计（2026-11-08）

应用候选仍为 v15，源码摘要及两份费用测试原字节与冻结候选一致，复用其 **3764/3764** 和 **43/43** 工程结果，本轮不重复运行后端测试或重建数据库。[SEC 来源审计](2026-11-07-other-b5-evidence/b52-fees-source-audit-v1.json)重新交叉核对四组展示索引：**262 个命中中 232 个已登记，30 个属于开发发行人或已曝光家族，没有未登记命中**。Ericsson EX-15.1 的十个目标标签位于董事及委员会收费叙述中，无目标表格坐标、context 或 unit 资源，不计独立正例；v15 独立分母不变。该结论仅限已查 SEC 索引，不表示全球来源已穷尽。

[版本元数据筛查](2026-11-07-other-b5-evidence/b52-fees-version-discovery-result-v1.json)定位 IFRS 2023/2025 候选。取得 **13 个申报记录的 14 份 HTML 原件**，先登记再盘点，并在首次测量前[冻结全部 90 个目标绑定格](2026-11-07-other-b5-evidence/b52-fees-version-sources-v1/independent-expected.json)。Siyata 的净额标签是融资交易费，Biodexa 的是母公司审计费；Bank of Chile 三口径只绑定在主表；KEPCO 单独佣金分类沿用既有合并手续费边界，不改写其 IFRS 2024 原反例。Cibest 是已转开发 Bancolombia 的继承家族，预先排除。两版标准元素的金额类型、期间和借贷属性相同，仅代表结构核对，尚未完成新准则映射合同，也未扩展产品支持。

同一 v15 对上述新版本的[边界复核](2026-11-07-other-b5-evidence/b52-fees-version-sources-v1/qualification-v15.json)为 **90/90 拒绝**。这是未支持版本的拒绝检查，不合并到原 IFRS 2024 独立成绩，也不产生独立覆盖增长、写入事实或业务新增。当前手续费仍为 **收入 0/2、支出 1/2、净额 0/2 家**，手续费及 B5 保持开放。

[欧洲电子年报元数据](2026-11-07-other-b5-evidence/b52-fees-esef-feasibility-v1.json)最初仅取得 Nordea、Swedbank 和 Handelsbanken 的企业身份及申报地址。用户随后明确选择扩展欧洲电子年报；下述接入与验证单独绑定新候选，不沿用 v15 作为新来源成绩。

### 欧洲电子年报接入与首测

按实现前登记的[合同 v18](2026-11-07-other-b5-evidence/b52-fees-contract-v18.json)，接入瑞典语、IFRS 2022 的原始披露块及同原件显式续接链。新增校验过的 LEI 主体登记和迁移，保留原始 IFRS 企业名称来源；LEI 不写入 CIK、证券代码或按名称自动关联。原格仍与三种主表标准金额分别核对，净额不由差额推算，披露块不伪装成逐格数值标签。负展示支出使用独立的新 P5 证明版本。

Handelsbanken 预先登记为开发来源。[冻结参考](2026-11-07-other-b5-evidence/b52-fees-esef-development-v1/development-expected-v1.json)的 **6/6 正例、171/171 反例拒绝**通过。候选 `9a7eb39c…` 的新增及共享检查 **307/307**，另有 P5 企业名称兼容检查 **55/55**，Ruff、格式及 11 个受影响文件的 mypy 通过。[完整原件真库验证](2026-11-07-other-b5-evidence/b52-fees-esef-database-v1/result.json)通过 **6/6 条参考**，对应 **6 条唯一活跃附注事实**；原始输入恢复、LEI 作业、写入、重复执行、P2/P5 原格回读和迁移升级均通过，自有 schema 已回收。工程结果见[验证汇总](2026-11-07-other-b5-evidence/b52-fees-esef-validation-v1.json)。这不代表旧库业务新增或生产迁移已完成。

Nordea、Swedbank 先登记原件，再冻结 **8 个目标正例及 844 个反例**。[独立首测](2026-11-07-other-b5-evidence/b52-fees-esef-independent-a/qualification-v1.json)为 **0/8 正例、844/844 反例拒绝**，完整失败分母保留。Nordea 是欧元百万的净额单口径附注；Swedbank 是按列排列的三口径附注，其中 2024 支出与净额共享一个原始 HTML 单元格，两笔目标均保留，不按当前解析能力删去。现有首批适配未覆盖这些形态，不增加独立覆盖。

手续费仍未关闭：历史独立覆盖为 **收入 0/2、支出 1/2、净额 0/2 家**。后续使用失败来源修规则前，须先登记整家转开发；修复结果只计开发回归，再测未参与调整的发行人。信用损失和每股收益仍按原 B5 顺序开放。

### 欧洲年报表格来源复查与文本来源缺口

Nordea、Swedbank 在修复前整体转开发；SEB、Avanza 的[独立首测](2026-11-07-other-b5-evidence/b52-fees-esef-independent-b/qualification-v1.json)为 **0/12 正例、594/594 反例拒绝**，也已预先整体转开发。原首测及完整分母保留。按[合同 v19](2026-11-07-other-b5-evidence/b52-fees-contract-v19.json)与[v20](2026-11-07-other-b5-evidence/b52-fees-contract-v20.json)，补齐净额单口径、按列披露、集团/母公司列和原表内报表标题。Swedbank 同一物理单元格内的支出与净额只按真实文本分隔无损投影，保留原 td、两个片段及物理坐标；开发预期另存坐标更正，不覆盖独立首测。Avanza 的净额直接读取原附注，允许与两个已舍入主表金额的差额不同，不能用差额补写。

[真库 v2](2026-11-07-other-b5-evidence/b52-fees-esef-database-v2/cleanup.json)在 Swedbank 持久复查处失败：回读只恢复规范文本，丢失原文片段，返回 `source_mismatch`。失败及 schema 回收收据保留。修复从持久 TableCell 恢复原文差异，并增加原始片段回归。

候选 `0ec68842…` 的[工程验证通过](2026-11-07-other-b5-evidence/b52-fees-esef-validation-v2.json)：五家开发原件 **26/26 正例、1609/1609 反例拒绝**，定向与共享 **1775/1775**，既有手续费回归 **3671/3671**；两组分别记录，不与历史候选拼接。Ruff、格式与四个受影响应用文件的 mypy 通过。[完整原件真库 v3](2026-11-07-other-b5-evidence/b52-fees-esef-database-v3/result.json)的五份原件 **26/26 条参考**通过，对应 **26 条唯一活跃附注事实**；写入、重复执行、P2/P5 原格回读和迁移升级通过，自有 schema 已回收，模型调用为零。这不是生产部署或旧库新增收益。

Aktia、OP Osuuskunta 先登记瑞典语原件，人工冻结集团、母公司、分部及季度边界，再测同候选。[独立首测](2026-11-07-other-b5-evidence/b52-fees-esef-independent-f/qualification-v1.json)为 **0/12 正例、1435/1435 反例拒绝**。漏收涉及千欧元、按收支小节列示的合计、跨表披露及明确集团总计列；这些结果不增加独立覆盖。

另取得 Nordnet、SBAB、Resurs、Svea、Norion 五家完整电子年报。手续费附注为定位文本，没有可引用的原始表格单元格；逐份保留[批次 c](2026-11-07-other-b5-evidence/b52-fees-esef-independent-c/layout-gap-v1.json)、[批次 d](2026-11-07-other-b5-evidence/b52-fees-esef-independent-d/layout-gap-v1.json)、[批次 e](2026-11-07-other-b5-evidence/b52-fees-esef-independent-e/layout-gap-v1.json)的来源缺口。它们尚未作逐格资格测量，不计反例通过或独立成功。用户已明确授权把这类年报的原文定位与回查提前纳入当前 B5.2；该来源适配仍待实现，必须保留真实 DOM 锚点、原文区间及独立来源类型，不能伪造物理单元格或数值标签。手续费独立覆盖仍为 **收入 0/2、支出 1/2、净额 0/2 家**，手续费与 B5 保持开放。

### 定位文本来源与持久原文回查（2026-11-08）

按用户授权与实施前登记的[合同 v21](2026-11-07-other-b5-evidence/b52-fees-contract-v21.json)、[v22](2026-11-07-other-b5-evidence/b52-fees-contract-v22.json)，接通 `html_text` 来源及专用 P5 证明。保留真实披露块、续接节点、原 XML、原文与金额字符区间；重建逻辑视图后逐项核对主体、年度、单位和主表原始标准绑定。原件明确声明的数字变换分别解释；非数值披露块可绑定可见比较年度，但目标金额仍核对自身同年的主表 context。旧物理表格的期间合同不变。页面以“原文金额”展示和高亮真实行文，原始定位可展开查看，不冒称原表格单元格。

上述五家在实现前整体转开发。[C 批参考 v2](2026-11-07-other-b5-evidence/b52-fees-esef-independent-c/text-development-expected-v2.json)保留 v1 全部 52 条参考，开发诊断后另补 8 个数字独立成行的组成金额反例；不是实现前未见集。最终候选 `3fb66e53…` 的[开发实测](2026-11-07-other-b5-evidence/b52-fees-esef-independent-c/text-development-result-v2.json)为 **10/12 正例、48/48 反例拒绝**。SBAB 三口径和 Nordnet 收入、净额通过；Nordnet 两个支出目标仍缺完整标准绑定，原主表 `OtherFeeAndCommissionExpense` 不被改成完整手续费支出，也不由差额补数。既有五家表格来源在同候选定向回归保持 **26/26 正例、1609/1609 反例拒绝**；合计财务资格为 **36/38 正例**，未按测试断言通过掩盖两个原始正例失败。

[定向检查](2026-11-07-other-b5-evidence/b52-fees-esef-text-targeted-v3.xml) **1867/1867**、[受影响共享检查](2026-11-07-other-b5-evidence/b52-fees-esef-text-shared-v4.xml) **163/163** 通过，Ruff、格式和 13 个应用文件 mypy 通过。共享检查覆盖既有费用归一、银行和现金支付的 P5 输入；未重复完整 SEC 资格分母或全量后端测试。初次失败、旧声明类型兼容失败和检查范围调整另存于验证汇总，不拼接旧候选成绩。[前端 94/94 检查](2026-11-07-other-b5-evidence/b52-fees-esef-text-frontend-tests-v1.json)、类型检查和定向 lint 通过；默认构建遇到本地依赖目录解析问题，使用受支持的 `--webpack` 完成生产构建，未部署。

[真库验证](2026-11-07-other-b5-evidence/b52-fees-esef-text-database-v1/result.json)使用七份完整原件：**36/36 条已合格参考**写入与回读通过，对应 **36 条唯一活跃附注事实**；原分母的另 **2 条支出目标仍拒收**，没有作为通过格计入。重复执行、LEI 和来源类型约束迁移、P2/P5 回读通过，10 条文本金额的 DOM 定位经持久读侧复查并输出来源阅读 JSON。来源阅读使用明确隔离的合成报告壳，原件、持久格及原文证据来自真实数据库；这不替代报告实际发布或权限验收。模型调用零，自有 schema 已回收，未计生产生效或旧库业务新增。结果见[验证汇总](2026-11-07-other-b5-evidence/b52-fees-esef-text-validation-v1.json)。

新登记 Hoist Finance、Svensk Exportkredit、Enity 三份原件，先冻结原格参考，再测同候选。[G 批首测](2026-11-07-other-b5-evidence/b52-fees-esef-independent-g/qualification-v1.json)为 **0/11 正例、30/30 反例拒绝**：Hoist 的两个收入目标还受原件 `xml:lang=en` 与可见瑞典语不一致的语言合同缺口限制，不冒称已支持来源的泛化成绩；Svensk Exportkredit 的九格涉及三年列示、收入/支出小节和净额单口径主表；Enity 只有主表四格，没有可计本批正例的完整手续费附注。没有用本批修规则，首测及全部分母保留。

**手续费与 B5 仍未关闭**。历史独立覆盖仍为 **收入 0/2、支出 1/2、净额 0/2 家**；新开发来源和 G 批不增加独立成功。后续缺口包括 Nordnet 完整支出语义、Resurs/Svea/Norion 的无表格主表、F 批千欧元及跨表集团总计、G 批已登记来源形态。使用独立失败来源修规则前仍须先登记整家转开发，再找未参与调整的发行人；信用损失和每股收益继续开放。
