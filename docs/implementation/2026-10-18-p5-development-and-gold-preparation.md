# P5 开发数据、gold 候选与在线前置

日期：2026-10-19。按用户指定顺序推进：补开发数据 → 真实 gold 与阈值 → 在线条件 → 正式验收。
这是当前准备结果，不是 P5 正式阶段关闭；未做真实模型调用、生产启用或新增外发。

## 当前进度

最新 [O 批与 R12 政策后继](../review/2026-10-18-p5-development-expansion/r12-timing-policy-v1/README.md)：用户采纳同时提示当期及已宣布未来重大变更，类型、生效期间、预测金额及报告出口已实现；80 项增量检查通过，含真实 PG 八阶段发布。两个负例草案及一个与 N1 同事件的未来正例来源视图继续等待个案独立资格，两个 Adobe 事项暂缓；独立 gold 与现行六份报告不增加。

| 顺序 | 实际完成 | 尚未关闭 |
|---|---|---|
| 1 开发数据 | 三份目标及 ADBE/ORCL/WMT 候选完成原件/副本/离线检查；另补 Atlassian、OpenText、Wayfair 三个报告家族的四份原件和规模初筛，Sonos 已浏览线索单列 | 同业业务画像/完整期间/比较政策未批准，正式准入为 0；AAPL 尚无已核验同业原件 |
| 2 gold/阈值 | 192 条候选已独立复核 56 项；可用规则 gold 52 条（14 正/38 负），四项保留提醒意见、标签暂缓，136 项尚未独立复核；R11 五条/R05 九组/R12 两条离线准入；完整年度一天容差已采纳，H 批十条 R09 正例全部保存，I/J/K 批共 22 项助手核对单列，累计 78 项有核对记录；J/K 十九项完整算式，重大性与阈值仍开放 | 各规则完整五正五负及其余缺失输入未闭合；R06 两正/零负、R09 十正/零负，阈值未校准，最终评测 gold 未冻结 |
| 3 在线条件 | 上次 2026-10-18 完成 Gmail 搜索及原询证线程回读；复核官方 embedding/rerank 接口文档；准备有限发送次数的预算草案 | 上次回读只有 1 封原发信、正式回函 0，本次未新查邮箱；总计费硬界、归因型号/价格、来源支撑资格和金额预算未闭合 |
| 4 正式验收 | 保留后续执行顺序和门槛 | 三份真实在线开发报告 0/3；最终候选未冻结，十份新未见年报未读取或运行 |

## 开发覆盖的实际结果

三份目标均仅使用已登记且已消费的公开 Train/Dev 来源，不读取 P3 私有 Holdout。
MSFT 是公开 Dev，通过显式选项启用；默认工具仍只接受公开 Train。新来源各有独立只读数据库及只读角色，保护源使用只读事务，新建副本保留供后续接入。
副本复用原向量，不产生新的 embedding 费用。原 AAPL 包及历史验收结果保持原样。

| 开发目标 | 表格事实 | 段落金额 | 拒绝/隔离事实 | 规则评估 | clear | triggered | unassessed | 未绑定财务数字 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| AAPL FY2025 | 94 | 0 | 0 | 32 | 13 | 0 | 19 | 0 |
| MSFT FY2025 | 94 | 0 | 6 | 32 | 9 | 0 | 23 | 0 |
| AMZN FY2025 | 102 | 4 | 0 | 32 | 4 | 1 | 27 | 0 |
| 合计 | 290 | 4 | 6 | 96 | 26 | 1 | 69 | 0 |

本表为 R12 准入后的当前结果。初始报告的 14 clear/82 unassessed、R11 后继的 17 clear/79 unassessed，以及 R05/期间政策后的 26 clear/70 unassessed 保留为历史快照；当前六份报告合计 38 clear/2 triggered/152 unassessed、575 条表格事实及 5 条段落金额。见[当前六份报告回放](../review/2026-10-18-p5-development-expansion/r12-coverage-v1/README.md)。

三份目标中 AMZN 的已复核 R12 产生一次 triggered；这不是异常检测质量通过。未评估原因包含缺少独立组成项、未配置阈值、现金完整性/披露核验缺失。
各包的 `coverage.json` 沿用 P5.1 的输入角色盘点契约，不用于判断规则是否已实现；实际十二规则执行结果以 `report.json` 为准。
例如 AMZN 没有合格的独立总负债、非流动小计及毛利输入，不能为了运行 R01～R04 补出自证的等式。
MSFT 的 6 条期间缺陷被单列为 gap，没有猜测起点。ADBE 另隔离 3 条同类事实。

三个 peer 候选分别保留 93、100、92 条合格事实。初始六包总计 551 条合格事实，六份 JSON/Markdown 在禁止 TCP 的条件下已重算并与保存结果逐项一致，未绑定数字均为 0；F 批后当前总数为 575 条。
来源合格不等于业务同业合格：当前引擎要求完整期间精确匹配，三个候选都没有与目标重合的年度期间，且画像/比较政策未获批准。
没有把不同财年改写成同一期间，也没有擅自放宽比较规则。

WMT 首次试跑显式使用 total revenues，与披露毛利的 net sales 口径不一致，产生三次 R04 误报。
原结果保留并标为拒绝；核对源格后使用显式 net_sales 生成后继包，三次 R04 均为 clear。它们不是三个真实财务异常正例。

机器结果及回读入口：

- [核验汇总](../review/2026-10-18-p5-development-expansion/verification.json)
- [当前复核入口](../evaluation/p5/development-expansion-v3/REVIEW.md)、[候选清单](../evaluation/p5/development-expansion-v3/manifest.json)
- [同业未准入原因](../evaluation/p5/development-expansion-v3/peer-comparability.json)
- [开发特征](../review/2026-10-18-p5-development-expansion/threshold-features.json)
- [后续来源及现金补充](../review/2026-10-18-p5-development-expansion/followup-v1/README.md)、[实际回读结果](../review/2026-10-18-p5-development-expansion/followup-v1/readback-verification.json)

当前合并本地开发清单为二十七份文件、二十六个报告家族，包含原六份、早期四份补充、J 批六份、K 批九份及 L 批两份，见[L 批合并消费清单](../evaluation/p5/development-expansion-v3/batches/r08-inventory-incident-v1/dataset-with-incident.json)。Wayfair 的 HTML/PDF 不能算成两份独立年报。
Sonos 只有已浏览线索，原件下载返回 451，额外登记为已消费家族；不据此声称来源资格或同业准入通过。
三个新增家族的期末日期与相应目标一致，但完整期间及披露日期尚未核验，收入规模也相差约 54～58 倍。
预审原件未登记为运行快照；R11 后继输入沿用原六包事实，未将这些预审原件计为新增运行事实。

现金补充从三份目标的实际现金流量表提取 33 个候选行，九个年度算式均数学平衡。
它们对应原有九个 R05 案例，不增加案例总数；用户已对[批次 F](../evaluation/p5/development-expansion-v3/batches/r05-cash-v1/STATUS.md)明确确认原文与现金范围一致、组成项完整、均未发现不平衡，九条开发负例已保存。
随后只读回查三份副本的 51 个源格与实际行片，新增 24 条离线现金事实、复用 27 条 CFO/CFI/CFF 事实，九组完整性回执准入；9/9 从未评估变为 clear。新事实只进入独立后继快照，未写源库。
AMZN FY2025 披露的期末现金及受限现金为 90,106 百万美元，不能用资产负债表现金及现金等价物 86,810 百万美元替代。
旧报告保持历史结果；当前后继报告与原输入分别保存，未改写旧快照。

## 独立复核和阈值

原准备包包含 2 条 R12 正例建议、29 条负例建议及 161 条未标注项。现已独立复核 56 项，R12/R06 各两条正例、R09 十条正例及三十八条负例，共 52 条可用规则 gold；另四项 G 批保留提醒意见、规则标签暂缓，136 项尚未独立复核。待取得规则标签总计 140 项。
两个 R12 案例分别是 AMZN FY2025 和 ORCL FY2023 的服务器使用年限变更及费用影响；用户已确认原文一致及影响值得提醒，开发标签已保存，运行数字资格另行补齐。
R01～R05 的真实异常正例不能用解析错误、混合口径或人工改值凑数；原计划中的五正五负门保持开放。

用户确认“由我独立复核”只指定责任，不等于批准具体标签。
用户后来简短回复“触发”，随后询问该词含义；[原上下文](../review/2026-10-18-p5-development-expansion/followup-v1/review-response-context.json)已如实保留，没有据此生成标签。
现在用[白话复核卡](../evaluation/p5/development-expansion-v3/REVIEW-CARDS.md)分别解释“原文是否确有变更”和“影响是否值得单独提示”，允许保留待核实。
解释后，用户对 A 分别回复“一致”“值得提醒”，对 B 回复“一致 值得提醒”；[累计记录](../evaluation/p5/development-expansion-v3/reviews/README.md)已保存实际答复、案例/原件/原文摘要和两条通过 `RuleGold` 契约的独立开发标签。
额外理由均未提供，保留 null，不由准备者补写，也不将具体案例判断推广为通用重大性阈值。
两条标签不直接登记为运行披露资格：原文财务金额仍缺合格事实绑定和逐数字分类，旧报告的未评估结果不改写。
[批次 C](../evaluation/p5/development-expansion-v3/batches/r01-equation-v1/README.md)将三个原报告、六个 R01 既有案例按正确日期筛出各自三个总额，六个算式均平衡。用户已整体回复“六行原文均一致，均未发现不平衡”，据此逐案例保存六条独立开发负例；绑定实际答复、批次、事实与源格身份，未新增案例或改写原报告。
[批次 D](../evaluation/p5/development-expansion-v3/batches/r02-r04-v1/README.md)展示五份原件中的十八个原案例：R02 四项、R03 两项、R04 十二项。18/18 数学平衡，WMT 使用 net_sales；用户已明确确认全部原文及口径一致、未发现不平衡，十八条开发负例已保存并通过累计核验。
[批次 E](../evaluation/p5/development-expansion-v3/batches/r11-audit-v1/STATUS.md)对应五个 R11 原候选，已从登记的只读副本提取财报意见全文及覆盖签署段的连续报告邻域，5/5 原文片段能在实际切片中回查。用户整体回复“复核通过”，已逐案例保存五条开发负例。
其后五条具体审计意见完成运行披露准入和独立离线重算。26 个数字只按明确英文日历日期语法分类；测试拒绝额外金额、注号和无效日期。资源文本上限仅增加实际新增引文 UTF-8 字节数，业务阈值未配置。五份后继报告仅对应 R11 从未评估变为 clear，其他规则结果与原报告逐项一致；旧文件不改写。

随后完成 [R12 逐数字准入准备](../review/2026-10-18-p5-development-expansion/r12-number-readiness-v1/README.md)：两条已复核完整段落逐字回读，18 处数字中 13 处日期、5 处财务金额分别固定角色、量级及字符区间。当时 `SnapshotFact` 只接受单元格来源，零准入结果保留准备时快照；13 项新增定向测试、禁止 TCP 回读及 Ruff 通过，未跑全量。

现已完成[两条 R12 离线准入](../review/2026-10-18-p5-development-expansion/r12-admission-v1/README.md)：在冻结完整输入中单列原生段落金额，保留原表格快照和旧输入身份；五个金额绑定真实完整段落/原始 chunk、精确字符区间、单位/倍率及期间。原用户判断和 Codex 金额标注分别记录，两项 R12 从未评估转为触发，其余规则不变。25 项新增单元检查、39 项受影响回归和一项真实 PostgreSQL 自有 schema 八阶段/原子发布通过；模型发送零，65 项增量检查全部通过。独立 gold 仍为 52 条，本地消费清单仍为 33 文件/32 家族，阈值、同业和在线门继续开放。

其后[N 批实际变更与未来范围](../evaluation/p5/development-expansion-v3/batches/r12-policy-events-v1/README.md)复用五份已消费原件，整理 Microsoft FY2023、Amazon FY2022/FY2024 三个业务候选、十一处当期实际影响及六个未来生效范围；跨页正文、净亏损改善、财政年度及预测/实际金额分别保存，未来范围不计整年报负例。22 项新增定向检查通过，旧运行及既有测试结果复用，未跑全量。补充来源案例累计七个；N1/N3 与原池同一主体/规则/期间的事件已关联，不能重复计独立标签。逐条回读原独立复核 gold 后，仍为 52 条、0/12 规则满足正负例最低计数；按规则配额缺 51 正/34 负，当前三份目标的五项数值阈值均未配置。原池 78/114、本地 33 文件/32 家族及六份运行报告结果不变。
两段完整原文已按旧块摘要回读一致，AMZN 的影响金额不再只依赖截断到 600 字符的引文。
支持分批复核；原文、坐标、事实身份和摘要已备好，不能让机器输出替代独立判断。
[批次 G](../evaluation/p5/development-expansion-v3/batches/r06-growth-v1/STATUS.md)六项已全部获用户确认原文一致、值得提醒，并采纳此前期间建议。六项实际判断完整保存；G2/G4 可直接对应当前 R06 正例，G1 有 53/52 周差异，G3/G5/G6 是现金流增长更快，四项暂不投射成单向规则标签，也不擅自改为负例。
[ADR-0056](../adr/0056-p5-annual-period-comparability.md)将本批已核验连续完整年度的一天差异纳入离线输入；五组接受、G1 排除直接校准。只用零阈值作边界诊断时，现有规则仍无法表达六项提醒，诊断阈值未进入运行输入，R06 两正/零负不足以校准。
[批次 H](../evaluation/p5/development-expansion-v3/batches/r09-goodwill-v1/STATUS.md)十项已全部独立复核并保存为 R09 正例，[完成记录及累计阈值约束](../evaluation/p5/development-expansion-v3/reviews/round-012/README.md)绑定各轮答复及实际金额、日期/口径，未写入业务阈值。十个时点来自五份年报，R09 负例仍为 0/5，完整门与校准继续开放，H 批无需重复。
[批次 I](../evaluation/p5/development-expansion-v3/batches/r06-direction-v1/STATUS.md)为 Oracle 两个年度及 Walmart 一个年度的三个原 R06 案例。用户授权助手复核并采用三条“未出现”负例结论，原件金额行、候选及算式已绑定[记录](../evaluation/p5/development-expansion-v3/reviews/assisted/round-001/README.md)。I 批完成时为 59 项有复核记录（56 独立/3 助手），133 项尚无任何复核；本轮累计值见下方 J 批。实际复核者为助手，不冒记用户亲自独立核对；独立 gold 仍为 52 条。这两份来源的运行期间政策未准入；最后先冻结阈值及候选，再揭示新未见材料。

[J 批 R07/R08 周转核对](../evaluation/p5/development-expansion-v3/batches/r07-r08-turnover-v1/README.md)检查 36 个原案例，补六份历史年报的期初余额，完成八项助手核对：应收天数三项增加、一项下降，存货四项均下降；五条助手负例单列，三项增加不直接定为重大异常。J 批完成时累计 67 项有核对记录（56 独立/11 助手），125 项尚无任何核对；后续累计值见下方 K 批，独立 gold 仍为 52 条。新源格仅用于标注材料，旧运行事实、报告及期间/业务阈值不变。剩余 28 项保留缺失期初余额、53/52 周或口径缺口，Amazon 混合“应收及其他”未当纯应收使用。新消费清单通过 DatasetManifest 契约，14 项定向测试、禁止 TCP 的原件重算及 Ruff 通过，未跑全量；既有 Starlette/httpx 弃用提示保留。

[K 批历史补证](../evaluation/p5/development-expansion-v3/batches/r07-r08-history-v1/README.md)再补九份较早年报，完成十一项原案例核对（九项天数未增加/两项增加但风险标签暂缓）。J/K 合计十九项完整算式；剩余十七项中五项为 53/52 周差异、三项为混合应收、九项缺合格余额指标，已不是单纯历史期初余额缺失。当前共 78 项有核对记录（56 独立/22 助手），114 项尚无任何核对；独立 gold 仍为 52 条。三项既有应收增幅的指定披露检查未建立重大性结论，非负阈值诊断未选择运行阈值或报告质量指标。16 项真实数据/拒绝路径用例及随后一项诊断边界用例通过，离线原件重算及 Ruff 通过；旧 J 批结果复用，未跑全量。新原件仅供开发标注，没有修改源库、旧报告、业务政策或正式同业准入。

随后自动进入真实问题来源筛查，形成 [L1：Target FY2022 库存处置业务候选](../evaluation/p5/development-expansion-v3/batches/r08-inventory-incident-v1/README.md)。新增两份原件，核对当期清仓、移除过剩库存、取消采购订单及减值影响披露，周转天数 59.6162→60.6475，增加约 1.03 天。仅记录助手提出的业务正例候选，规则重大性标签和独立 gold 未闭合；不将其混入原 192 项。三项新增定向测试、原件回读及 Ruff 通过，K/J 仍有效结果复用。L 批本地清单 27 文件/26 家族保留历史快照，Target 其他年度/季度检索摘要及网页曝光另列，未来未见验收按主体依赖排除。

[M 批零售库存事件](../evaluation/p5/development-expansion-v3/batches/r08-retailer-incidents-v1/README.md)新增六份年报、三个当期库存业务候选。Kohl’s FY2022 周转天数增加 9.3583 天；Nordstrom FY2022、Dollar General FY2024 分别下降 4.0316、5.5804 天，不能因披露库存问题就强行标成 R08 正例。两期均为连续 364 天；显式核实 Nordstrom 成本括号显示和正 inline 原值，Dollar General 千美元按 scale=3 转美元。各公司成本口径有差异，未合并拟合阈值或作为合格同业。12 项新增定向测试及禁止 TCP 的原件重算通过，Ruff 通过，J/K/L 未受改动结果复用。最新本地清单 **33 文件/32 家族**，搜索摘要与申报元数据另列 34 条曝光记录、21 个主体依赖（受保护主体重合 0），不增加本地完整年报数。L/M 合计四个补充业务候选（两项周转增加/两项未增加），均不增加独立 gold 或改变原池 78/114 分母。下一项优先处理已复核 R12 的运行输入准入缺口。

## 供应商与预算

[邮件核查](../review/2026-10-18-p5-development-expansion/supplier-check.json)对应原询证线程，搜索及回读均未发现正式答复，没有发送新邮件。
本次复核的[rerank 文档](https://docs.siliconflow.cn/docs/api/rerank-post)仍只为列出的其他型号声明 max_chunks_per_doc；其 usage 示例和 trace 字段不能替代当前 Qwen3-Reranker-8B 的全部计费硬界。
[embedding 文档](https://docs.siliconflow.cn/docs/api/embeddings-post)亦未使本次工作获得所需的完整计费保证。这里是核查范围内的结论，不主张供应商绝对不提供该能力。

[预算草案](../evaluation/p5/development-expansion-v3/online-budget.draft.json)限定三份报告、每份初次取证加最多两次补证（共三个层）、每层两个检索请求、无客户端重试；按一次 embedding/一次 rerank/每报告一次归因的情景，客户端模型发送上限为 39。
这只是有限请求情景，不是已冻结运行清单，更不是总 token 或金额上界。归因型号、单价版本和具体请求仍待明确；全部计费上界及金额字段为 null，当前允许模型发送数为 0。
只有正式能力、来源资格、经核定的具体预算及相应授权齐备后，才开始三份真实在线开发报告；当前不生成可执行 runtime profile。

## 本轮验证与复用范围

本轮只扩展数据准备工具，没有修改业务运行核心。新增的 Train/Dev opt-in、未见/留出拒绝及来源范围守卫，15 项定向测试通过；四个变更代码文件的 Ruff/格式检查通过。
后续新增的准备脚本和只读核验脚本另行通过 Ruff/格式检查；离线核验实际检查四份原件摘要、十份开发文件的切分、两段完整原文及九组现金算式，9/9 数学平衡。
新增复核记录另行验证原始答复、独立责任及来源身份：56 项已复核、52 条可用规则 gold（14 正/38 负）、四项标签暂缓、136 项尚未独立复核；复用原数据/报告检查，不重跑全量测试。
本次现金输入定向测试 14/14 通过，三份后继报告已实际离线重算并回读；G 批六项准备及重现检查通过，模型发送为 0。
后续期间政策及 G 批投射另有 14 项定向测试通过，三份新后继报告原有结果保持一致；H 批十项金额/比例的离线准备和重现检查通过。零阈值仅为离线诊断，未宣称业务校准通过。
H1/H2 的来源/累计标签核验通过；新增部分复核范围守卫四项定向测试通过，包括不得扩大到 H3 或全部十项。只新增标签，不重算未受影响的报告，不重跑全量测试。
H3/H4 后续记录及累计来源核验通过，八项新增及受影响的定向测试通过；包括四条实际复核、不得跨问答借用批准范围、不得扩展至未复核项，以及累计阈值约束包含前轮两条正例。旧记录摘要保持一致，其他业务测试结果继续复用。
H5/H6 后续记录及累计核验通过；本轮只补测新增两条真实记录、H7 不能借用 H5/H6 问答，以及累计约束包含六条正例，四项定向用例通过。未受影响的旧用例及报告结果继续复用，没有重跑全量测试。
H7/H8 后续记录及累计核验通过；本轮只补测新增两条真实记录、H9 不能借用 H7/H8 问答，以及累计约束包含八条正例，四项定向用例通过。旧用例与报告结果复用，没有重跑全量测试。
H9/H10 的四项新增/受影响用例通过，H 批全部归档；I 批三项现已由助手完成原件核对和重算，用户授权采用结论，记录与独立 gold 分开。新增两项责任归属/方向篡改拒绝测试通过，记录重算核验、原独立 gold 核验及 Ruff 通过。旧报告和无关用例结果复用，未跑全量测试，模型发送仍为 0。定向复跑入口见[I 批助手复核记录](../evaluation/p5/development-expansion-v3/reviews/assisted/round-001/README.md)。
初始六个来源包的离线重算结果继续复用；新增五份 R11 后继报告实际完成离线重算及回读，新增日期资格定向测试 9/9 通过，没有重跑全库单测或历史 PostgreSQL/崩溃矩阵。
旧 P5 342 项定向/100 项 PG 结果仍是原候选的历史证据，不冒充本轮全量重测。

复现命令（仓库根，UTF-8 环境）：

```powershell
backend/.venv/Scripts/python.exe docs/review/2026-10-18-p5-development-expansion/verify_preparation.py
backend/.venv/Scripts/python.exe docs/review/2026-10-18-p5-development-expansion/verify_followup.py
backend/.venv/Scripts/python.exe docs/evaluation/p5/development-expansion-v3/reviews/verify.py
backend/.venv/Scripts/python.exe scripts/p5_admit_reviewed_audits.py --verify-only
backend/.venv/Scripts/python.exe scripts/p5_admit_reviewed_cash.py --verify-only
backend/.venv/Scripts/python.exe docs/evaluation/p5/development-expansion-v3/batches/r06-growth-v1/build.py
backend/.venv/Scripts/python.exe scripts/p5_apply_period_policy.py
backend/.venv/Scripts/python.exe docs/evaluation/p5/development-expansion-v3/batches/r09-goodwill-v1/build.py
backend/.venv/Scripts/python.exe scripts/p5_record_goodwill_review.py --round round-012
backend/.venv/Scripts/python.exe docs/evaluation/p5/development-expansion-v3/batches/r06-direction-v1/build.py
```

新包准备命令见 `scripts/p5_development_data.py --help`；gold 候选由 `scripts/p5_build_review_packet.py` 生成。
证据目录和预算草案保留了各类未完成项，没有把离线回放改名为在线报告、把已消费年报改名为未见集，或用候选建议替代 gold。
