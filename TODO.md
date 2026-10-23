# FinTrace —— TODO

更新日期：2026-10-23（Asia/Shanghai）。本文件维护当前可执行任务；阶段目标和门槛见 [ROADMAP](ROADMAP.md)，历史过程见[实现索引](docs/implementation/README.md)。P5 主体代码已交付，P6 WP01～WP05 代码与定向回归已交付；当前状态按代码及实际验证更新，此前文档同步的原稿与逐项迁移记录见[同步记录](docs/implementation/2026-10-17-progress-docs-sync.md)。

## 当前状态与推进顺序

| 阶段 | 当前状态 | 当前剩余边界 |
|---|---|---|
| P0 / P1 | 正式验收关闭 | 维护基线；旧数据重建另列维护任务 |
| P2 | SEC/A 股年度主表核心正式关闭 | 季度、港股、附注及更广官方来源覆盖独立验收 |
| P3 | 基础 RAG 已交付；严格验收开放 | 校准/支持资格、最终候选性能与兼容、私有绑定/封存及一次消费 |
| P4 | A 已合入；OQ9/B 代码与零模型工程验收完成 | 真实供应商计量、实际向量/重排全链及整体退出；生产默认关闭 |
| P5 | 十二规则、持久八 State、受控在线出口和验收工具已实现 | [代码交付](docs/implementation/2026-10-18-p5-business-delivery.md)；真实 gold、在线三份开发报告和未见集/M5 仍开放 |
| P6 | 本地报告导出新候选工程 passed；WP06 开放 | [新候选资格](docs/implementation/2026-10-23-p6-report-qualification.md)；11 组 755/755、实际导出 ACL/恢复及独立延迟已验，Amazon 本版内容已签核；L2 业务动作与生产生命周期仍开放 |
| P7 / P8 | 未实施阶段级交付 | 复用已有执行/事件/评测原语，分别完成前端/回放及统一评测 |

当前优先按用户 2026-10-20 的要求推进 P6；[ADR-0061 新候选资格](docs/implementation/2026-10-23-p6-report-qualification.md)已完成，新候选 1004 项冻结、11 组 755/755、Windows 实际导出/WAL ACL、原生备份恢复及独立延迟通过；4990 钩子单元，统一工程入口 passed。[真实财务审阅入口](docs/implementation/2026-10-23-p6-human-report-review.md)已准备，本人已页面 approve（版本 1），[同版真实本机导出已完成](docs/implementation/2026-10-23-p6-real-report-export-closeout.md)（独立动作批准、104,835 字节、26 事件 complete），当前链路阶段收口，转回 P5 数据与 P3 离线质量；其余真实 L2/L3 接入及生产生命周期仍开放；WP06 不因工程通过关闭。旧候选与失败快照保留，不拼接成绩。P5 数据工作继续按此前指定顺序：补开发数据 → 真实 gold/阈值 → 在线条件 → 正式验收。已补 MSFT/AMZN 并核验三份目标的实际离线覆盖；192 条候选已独立复核 14 条正例（R12/R06 各两条、R09 十条）、38 条 R01～R05/R11 负例，136 条尚未独立复核，同业准入及具体金额预算未闭合。2026-10-18 已回读询证线程，仍无供应商正式答复。见[当前准备记录](docs/implementation/2026-10-18-p5-development-and-gold-preparation.md)。

## P4：工程已验，真实接入待闭合

依据：[最新工程交付](docs/implementation/2026-10-17-p4-cancel-and-live-sse.md)、[ADR-0053](docs/adr/0053-p4b-workflow-engine-choice.md)、[ADR-0054](docs/adr/0054-p4a-metered-retrieval.md)。

- [x] P4-A 持久内核已合入 main（merge `704cec7`）；PG 状态/事件、lease/fencing、稳定动作、预算与 unknown 对账已实现。
- [x] OQ9 逐次发送计量、只读边界、API/独立 worker 及 P4-B 原生双层流程已实现，并随 `b033dd5` 提交推送；本轮数据准备的后续改动另计。
- [x] 公开 Train 独立只读副本、真实 facts 路径及源绑定核验已交付；副本有意保留，保护源不作写目标。
- [x] 最新同运行候选的工程回归、四窗口/计量变体、OQ9 本地 HTTP 和 B 假业务进程恢复、活动 SSE、取消及 API 重启已验。精确结果与各自作用域见交付记录；不当作真实供应商或财务业务通过。
- [x] 挂起流程取消已修复；未知费用仍保留预留和 running/unknown，不新发业务，不强行终态化。
- [x] 供应商询证已通过 Gmail 发送且回读确认；连接问题是历史状态，见[发送记录](docs/implementation/2026-10-17-p4-supplier-inquiry-draft.md)。
- [ ] P4-01：归档并评估正式供应商说明，补齐总计费用量硬上界、失败计费、请求身份/用量及可对账能力。当前仓库未归档正式答复，不把公开价格当证明。
- [ ] P4-02：能力证明与具体额度就绪后，冻结有上界的真实 embedding/rerank 试跑方案；当前完整检索草案不可执行，发送授权不包含付费模型调用。
- [ ] P4-03：在既有只读副本完成真实向量/重排全链及逐笔用量、费用、来源资格和保护核验；已有 facts 零模型结果不替代该项。
- [ ] P4-04：以最终候选完成适用真实接入和 A/B 整体退出；仅因新改动扩大必要回归，已通过的同候选工程矩阵不无故重复。生产启用另行登记。

当前实现采用 PostgreSQL + asyncio/TaskGroup，未接入 LangGraph/Saver，也未建设通用 worker pool。持久事件经 PG 轮询重放；Redis 唤醒按 ADR-0053 暂缓，不是已交付功能。`workflow_enabled=false`、检索 manifest 未激活，实际配置以仓库配置及冻结候选为准。

## P5：主体代码已交付，真实数据与整体验收开放

[总体实施方案](docs/implementation/2026-10-17-p5-overall-implementation-plan.md)、[ADR-0055](docs/adr/0055-p5-deterministic-diligence-foundation.md)及[自审八项修订](docs/review/2026-10-17-p5-plan-review.md)是设计入口。用户已明确授权连续完成 P5 代码；交付见[基础](docs/implementation/2026-10-18-p5-foundation.md)和[首链](docs/implementation/2026-10-18-p5-first-chain.md)。

- [x] 完成完整 P5 方案与自审：六阶段、十二工作包、五里程碑；早期接线/标签可行性、不可变补证输入、原子发布、创建去重及完整统计分母已写入方案。
- [x] P5.1 / WP01～02：十二规则输入/标签可行性、文档依赖切分、冻结快照及领域/接线/资源契约；真实 88 条输入离线重放，标签缺口明确登记。
- [x] P5.2 / WP03：R01～R03、数字锚定、真实 JSON/Markdown 和最小隔离原子提交/进程恢复（M1）；仅候选产物，不等于完整八 State 或最终发布 API。
- [x] 开发目标扩展：AAPL、MSFT FY2025、AMZN FY2025 当前共 290 条表格事实、另 4 条段落金额；R12 后继三份目标 96 次评估为 26 clear/1 triggered/69 unassessed；未绑定数字为 0，不解释为业务质量通过。
- [x] 初始复核材料：[当前 v3 入口](docs/evaluation/p5/development-expansion-v3/REVIEW.md)含 192 条开发候选、原文定位、CSV 和盲审文件；用户已承担独立复核。
- [x] 保存首批独立复核：AMZN FY2025、ORCL FY2023 的 R12 共 2 条开发正例，原始答复和来源摘要已绑定，补充理由未提供，不代写；[累计进度](docs/evaluation/p5/development-expansion-v3/reviews/README.md)。
- [x] [批次 C](docs/evaluation/p5/development-expansion-v3/batches/r01-equation-v1/README.md)列出 AAPL/MSFT/ADBE 的六项 R01 原始日期、数值和来源，6/6 算式平衡；用户明确整体复核，已保存六条开发负例，不改写冻结展示材料。
- [x] 复核批次 D：五份原件的 18 项 R02/R03/R04 已获用户明确整体复核，十八条开发负例已保存，见[结果记录](docs/evaluation/p5/development-expansion-v3/reviews/round-004/README.md)。
- [x] 批次 E 已获用户“复核通过”，五条 R11 开发负例已保存；见[结果记录](docs/evaluation/p5/development-expansion-v3/reviews/round-005/README.md)，无需重复复核。
- [x] 五条已复核 R11 披露完成独立离线输入准入，26 个数值均为已核验日历日期；五份后继报告回读通过，未绑定数字 0；新增 9 项定向测试通过，见[准入证据](docs/review/2026-10-18-p5-development-expansion/r11-admission-v1/README.md)。
- [x] [复核批次 F](docs/evaluation/p5/development-expansion-v3/batches/r05-cash-v1/STATUS.md)九项已获用户明确确认原文/现金范围一致、组成项完整且未发现不平衡；九条开发负例已保存，无需重复复核。
- [x] [R05 离线准入](docs/review/2026-10-18-p5-development-expansion/r05-admission-v1/README.md)：51 个源格绑定真实行片，新增 24 条现金事实及 9 条完整性回执，9/9 从未评估转为 clear，新增 14 项定向测试通过；原报告保留。
- [x] 新增[批次 G](docs/evaluation/p5/development-expansion-v3/batches/r06-growth-v1/README.md)：六个既有 R06 案例的原始金额、增速、期间天数及逐项判断材料已备好，未预填标签或阈值。
- [x] G1～G6 已全部获用户确认原文一致、值得提醒；六项原始意见保存，G2/G4 形成 R06 正例，另四项因期间或规则方向限制保留意见、暂不投射标签，见[结果记录](docs/evaluation/p5/development-expansion-v3/reviews/round-007/README.md)。累计独立复核 56 项、可用规则 gold 52 条、四项标签暂缓、136 项尚未独立复核。
- [x] 用户采纳的完整年度一天容差已写入 [ADR-0056](docs/adr/0056-p5-annual-period-comparability.md) 并落实离线后继输入；五组接受、G1 排除直接比较，新增 14 项定向测试通过；所有业务阈值仍未配置。
- [x] [批次 H](docs/evaluation/p5/development-expansion-v3/batches/r09-goodwill-v1/STATUS.md)十项已全部保存为 R09 开发正例；H9/H10 的四项定向补测通过，旧结果复用。独立复核完成，不代表阈值已校准，负例仍为 0/5。
- [x] [批次 I](docs/evaluation/p5/development-expansion-v3/batches/r06-direction-v1/STATUS.md)：用户授权助手复核并采用三条“未出现”负例结论；已绑定原年报金额行、候选和算式。实际核对者为助手，独立 gold 不增加，不改这两份来源的运行期间政策。
- [x] [J 批 R07/R08](docs/evaluation/p5/development-expansion-v3/batches/r07-r08-turnover-v1/README.md)：补六份历史年报并核对重叠余额，检查 36 个原案例，八项助手核对完成（五项未增加/三项增加但风险标签暂缓），28 项保留缺口；14 项定向测试、离线原件重算和 Ruff 通过，未跑全量。J 批完成时共 67 项有核对记录（56 独立/11 助手），125 项尚无任何核对；当轮消费清单为 16 文件/15 家族，另列 Sonos 已浏览家族。
- [x] [K 批历史补证](docs/evaluation/p5/development-expansion-v3/batches/r07-r08-history-v1/README.md)：新增九份历史年报、十一项核对（九项未增加/两项增加但风险标签暂缓）；J/K 共十九项完整算式。三项既有应收增幅的相关披露未建立重大性结论，试验阈值未写运行配置。16 项数据/拒绝路径用例及随后一项诊断边界用例通过，旧 J 结果复用。K 批完成时原池累计 78 项有核对记录（56 独立/22 助手）、114 项尚无任何核对；当轮消费清单 25 文件/24 家族，另列 Sonos。
- [ ] R07/R08 后续：补有明确收款恶化/积压依据的真实开发正例及独立复核资格；处理剩余五项 53/52 周、三项混合应收及九项缺合格余额指标。现有材料的可比历史余额已补到十九项完整算式，不继续把普通负例堆积当阈值校准；新余额仍未准入运行快照。
- [x] 继续筛查实际库存事件：[L1：Target FY2022](docs/evaluation/p5/development-expansion-v3/batches/r08-inventory-incident-v1/README.md)明确披露库存处置/减值影响，周转天数增加约 1.03 天；仅记为助手提出的业务正例候选，R08 规则 gold 标签为空。新增两份原件及三项定向测试、离线回读通过。L 批的 27 文件/26 家族是历史快照，最新清单见下一项。
- [x] [M 批零售库存事件](docs/evaluation/p5/development-expansion-v3/batches/r08-retailer-incidents-v1/README.md)：新增六份年报、Nordstrom/Kohl’s/Dollar General 三个业务候选；仅 Kohl’s 周转天数增加约 9.36 天，其余下降约 4.03/5.58 天。12 项新增定向测试、离线原件重算通过。L/M 合计四个补充候选单列，原 192 项仍为 78 已核对/114 未核对；最新本地消费清单 33 文件/32 家族，网页曝光单列并排除未见资格。未新增独立 gold 或选择运行阈值。
- [x] 后续复核材料：补四份公开原件（三个家族）、两段完整 R12 披露和九组现金算式；[白话复核卡](docs/evaluation/p5/development-expansion-v3/REVIEW-CARDS.md)分开解释实际变更与影响判断。九组现金已完成独立复核及离线准入；新增同业来源仍未正式准入。
- [ ] 补齐可正式准入的 peers：原 ADBE/ORCL/WMT 财年不匹配；新增 Atlassian/OpenText/Wayfair 仅期末日期匹配且收入规模相差约 54～58 倍，完整期间/画像/政策未批准；AAPL 仅有未获原件的 Sonos 已浏览线索。
- [x] 将本批九组现金源格补充准入离线运行快照：用户已确认完整现金定义及组成项，期初/期末和实际单列汇率源格完成映射及独立回执；未写源库，不代表 R05 全部质量门通过。
- [ ] 完成开发 gold 实质复核并校准阈值：当前独立规则 gold 14 正/38 负；四项 G 批提醒意见暂不投射规则标签，136 项尚未独立复核，待取得独立规则标签共 140 项。R06 两正/零负、R09 十正/零负，均不足以校准；I 批三条助手负例已获用户授权采用，独立 gold 资格未闭合，不再要求用户重复核算。
- [x] [R12 逐数字准入准备](docs/review/2026-10-18-p5-development-expansion/r12-number-readiness-v1/README.md)：两条已复核完整披露逐字回读，18 处数字（13 日期/5 财务）完成候选分类，量级、每股口径和期间分别保存；13 项新增定向测试通过。当时的零准入结果保留历史快照，后继见下一项。
- [x] [两条 R12 离线准入](docs/review/2026-10-18-p5-development-expansion/r12-admission-v1/README.md)：新增冻结段落金额账册及引用/报告出口校验，五个金额、十八处数字及原用户判断完成绑定，R12 两项从未评估转为触发，其余规则不变；25 项新增单元检查、39 项受影响回归和一项真实 PG 八阶段发布通过。六份当前报告为 38 clear/2 triggered/152 unassessed，575 条表格事实另加 5 条段落金额。独立 gold 和原池分母不增加，业务阈值未校准。
- [x] [N 批真实估计变更](docs/evaluation/p5/development-expansion-v3/batches/r12-policy-events-v1/README.md)：复用五份原件，整理 Microsoft FY2023、Amazon FY2022/FY2024 三个实际变更业务候选及十一处实际影响；另列六个未来生效范围对照，未冒充整年报负例。22 项新增定向检查通过，未跑全量。补充来源候选累计七个，两个与原池同一事件的依赖已关联、不得重复计独立标签；原池仍为 78/114，独立 gold 仍为 52 条。
- [x] [O 批范围及 R12 未来变更政策](docs/review/2026-10-18-p5-development-expansion/r12-timing-policy-v1/README.md)：用户已采纳 ADR-0058，时点/预测金额及报告出口契约已实现，80 项增量检查通过（含一项真实 PG 八阶段发布），未跑全量。O1/O2 为负例草案，Adobe 两项继续暂缓，Oracle 负例被实际变更否决；O5 改为未来正例候选，与 N1 同事件，不重复计独立标签。补充事件/期间候选累计九个，现行六份报告、独立 gold 和阈值状态不变。
- [ ] 补齐独立标签的规则配额：[当前真实标签重算](docs/review/2026-10-18-p5-development-expansion/r12-timing-policy-v1/threshold-readiness.json)为 0/12 规则达到五正五负最低计数，各规则配额合计缺 51 正/34 负；R12 缺 3 正/5 负。继续逐规则补证和独立复核；R12 同时覆盖当期及已宣布未来重大变更，区分生效期间、预测/已实现及事件依赖，不用影响未知或范围有限的片段凑负例或提前选阈值。
- [ ] P5 数据总验收前置：补齐各规则独立复核的真实五正五负、至少十份未见完整年报及合格同业/文本来源；当前开发标签 14 正/38 负、未见年报 0/10，最终评测 gold 未冻结，不用人工改值变体凑财务异常。
- [x] P5.3 / WP04～07 业务代码：R04～R12、同业/文本资格、假设/反证、分级及完整报告；真实逐规则 gold 仍待验。
- [x] P5.4 / WP08～10 工程代码：十一表迁移、持久八 State/API、不可变补证、原子发布、进程恢复及取消/去重；见本轮验证清单。
- [x] P5.5 出口代码：冻结检索请求复用 P3/P4；受控归因走逐次计量、候选/资格分离、unknown 不盲发。
- [ ] P5.5 / WP11 正式验收：供应商硬界/计价、P3 资格及具体费用清单齐备后，三份公开开发年报真实在线联调（M4）。
- [x] P5.6 工具：候选冻结、泄漏检查、全分母质量评测、未运行/受阻分列。
- [ ] P5.6 / WP12 正式验收：真实规则 gold、十份未见年报、独立引用/假设核验及同候选完整验收（M5）；当前 blocked。

P5 后续离线/隔离工作可在供应商等待期间推进。已授权的 P5 代码工作没有扩大为付费、外发或生产启用授权；真实正负例、同业来源和自动文本支撑资格没有因首链通过而解决。

## P3：基础已交付，严格资格与补测分开跟踪

当前执行政策为 [ADR-0052](docs/adr/0052-p3-basic-rag-delivery-scope.md)的基础优先交付；性能政策为已采纳的 [ADR-0047](docs/adr/0047-p3-accuracy-first-protocol.md)及[协议 v2](docs/evaluation/p3/protocol-adopted-v2/protocol.md)。全链 13 秒是必须报告的目标，仍须注明未达标；词法 50ms、准确性/校准、可靠性、相对性能和正式资格门不变。

### 已完成的工程与公开准备

- [x] 单跳结构化优先、词法/向量/RRF/重排、原文回查、EvidenceBundle 和 `POST /api/v1/retrieve` 已交付；FTS 迁移、统一 pg_jieba 镜像、gold/evidence-match/quote-normalization、manifest/guard/ceiling 工具均已有实现。
- [x] 公开正例标注、运行绑定及来源交付已补齐，负例原始前提及后续语义/增补批准分别封存；公开评测和模型试验已实际执行，不再写“业务验收未开始”。
- [x] custom→generic 计划退化及候选过滤已处理，Narrative 范围物化、Table 等价过滤和评分压缩已有对照证据；旧慢查询不再列为待实现修复。最终候选的完整性能资格仍单列。
- [x] ts_rank/BM25 公开对照已完成，BM25 未满足晋级门，默认保持 ts_rank；不继续将首次 A/B 当作下一步。
- [x] 四路校准完整测量已封存但未通过；后续支撑模型/输入契约试验与来源选择修复保留，未把错误支持或人工修正计作模型通过。
- [x] [基础 RAG 冻结与完整离线交付](docs/implementation/2026-10-16-p3-basic-rag-delivery.md)完成；未校准文本/表格回落仍保守 insufficient，pro 不是每次检索的必经步骤。
- [x] 严格 P3 私有标注/内容复核及公开部署工具已交付；据负责人 2026-10-16 实库核对，私有摄入/向量化及负例前提已完成。该状态不等于最终生产绑定和封存已齐。
- [x] [Windows 宿主工程身份隔离](docs/review/2026-10-12-host-isolation.md)已有实测证据；不能沿用此前“宿主共用且未隔离”的状态。CentOS 最终三方 UID Boundary 仍随正式封存登记。

### 当前剩余任务

- [ ] P3-01（基础补测）：期间解析修订影响的问句和正常控制已在[未定价清单](docs/evaluation/p3/basic-rag-candidate-v1/online-gaps-unpriced.json)列出。先补实际价格、请求硬上限及整包费用并取得适用授权；当前未执行，不自动恢复旧 pro 额度。
- [ ] P3-02（严格质量）：在适用资格与明确有界方案下解决四路校准/文本支撑问题，再做必要的最终候选准确性验证；不使用 Dev 调参，不因召回完整而宣称充分性合格。
- [ ] P3-03（正式环境/私有）：补齐最终生产来源绑定、私有负例前提与 Gold 收据衔接、正式来源计划和生产计数/hash 收据；核对 CentOS runner/scorer/engineer Boundary，完成 split/seal 和正式八项绑定。
- [ ] P3-04（同候选资格）：补最终候选 P2 核心兼容、固定负载性能/费用与可靠性证据。13s 单独报告，词法 50ms 等原硬门保留；基础交付没有自动关闭严格 P3。
- [ ] P3-05（一次消费）：正式前置齐全后由合格角色运行密封 Holdout 并封存成绩；公开 Dev 已暴露，不能当未见泛化。当前基础优先安排没有授权恢复全量 pro Train/Dev 或重复三轮收费全链。
- [ ] P3-06（条件性增强）：多跳改写只在单跳错误分析与消融证明收益后做；通用编码/乱码防护仍单独评估，局部 ID 无损恢复不等于通用 unicode_guard 已实现。

最终私有来源绑定和收据差异以负责人核对后的实际产物为准；不能把旧的部分绑定数字直接写成当前正式验收结果。私有标注准备、公开库存及历史测量的完整数字和原始记录留在各自交付文档，本轮未读取私有内容或重新测量。

## P2：年度核心关闭，扩展任务保留

年度主表核心以 [v5 首次正式验收](docs/reviews/2026-10-04-p2-core-v5-first-run.md)为准。PDF 结构防线、跨页/表头/单位来源、Facts Committer、口径查询、权威度版本链、来源 chunk 关联、独立校验及基础确定性计算均已实现，不能继续写作前置阻塞。

- [ ] P2-01（季度）：补同口径独立金标准、缺失参考及未披露币种；季度技术修复不等于独立业务验收，缺失币种不默认 CNY。
- [ ] P2-02（官方来源）：扩展 A 股年报的交易所/官方交叉校验，覆盖母公司、期间精度、接口缺失及深交所/巨潮来源资格；现有有限 SSE 适配器不能代表完整覆盖。
- [ ] P2-03（附注与指标）：补非核心科目/附注的独立标签、计算/勾稽广覆盖与历史 no_data 审阅，和年度核心分开计分。
- [ ] P2-04（港股）：扩大样本并验证词表、币种/量级和期间；有限 HKEX 样例不能关闭港股扩展。

历史范围和缺口见 [P2 总体验收及后续记录](docs/reviews/2026-09-29-p2-total-acceptance.md)、[季度与官方来源复核](docs/reviews/2026-09-29-p2-continuation-code-review.md)。不把旧辅助来源 match/mismatch/no_data 快照当作本轮实测。

## P6 / P7 / P8：后续阶段

- [x] P6 代码：MCP stdio/受控假服务、L0～L3 风险政策、真实令牌身份、审批/许可/拒绝约束、unknown 对账、资源 pin、append-only hash-chain、Ed25519 独立锚点、最小审批页及治理迁移已落地。见[交付记录](docs/implementation/2026-10-19-p6-governance-delivery.md)。
- [ ] P6 总验收：同一冻结候选完成 `p6-gateway-v1` 全部硬门；40 个矩阵单元、三窗口各十次终止、100 组嵌套凭据/大结果和四工具无回执恢复均有专项，另有存活旧 owner 迟发专项，数据库分权与 Windows 双身份隔离另有专项，新候选十组 602/602、正式独立延迟及 Windows 已通过，工程入口 passed；真实业务、内容签核和生产生命周期资格仍未闭合，不能据此关闭 P6。
- [x] P6 流程内审批：受信任服务入口冻结工具意图，同一 P5 run/step 持久挂起，批准后续跑；取消/拒绝/过期/撤权收敛，回执查询独立计量及有界恢复。见[实现与验证](docs/implementation/2026-10-20-p6-workflow-approval.md)；运行时/worker 重建不充作 30 次真实进程终止。
- [x] P6 矩阵/进程专项：[40 格与 30 次真实终止](docs/implementation/2026-10-20-p6-matrix-crash.md)、六项探针边界全部通过，仓库单元 4,626 项通过；十个外调前场景预期保持 unknown，二十个成功，盲重发为零。探针先核验自有 schema/表/审计函数；不冒充实际权限隔离或完整同候选总验收。
- [x] P6 结果记录专项：[100 组夹具与无回执恢复](docs/implementation/2026-10-20-p6-result-records.md)通过，应用记录明文秘密 0；8 KiB 内联/512 KiB 受管产物、回执最小化及合法小数响应已修，123 项新增单元、48 项去重集成和 4,749 项钩子单元通过；四工具真实终止后各三次恢复保持 unknown，原动作与查询的未知预算不释放。
- [x] P6 存活旧 owner 专项：[14 项集成与 21 项新增单元](docs/implementation/2026-10-20-p6-late-owner.md)通过，假供应商幂等关闭；新 owner 原动作发送 0、旧方本地写入 0，8 案成功/6 案预期 unknown，13 表快照一致；当前工作区钩子单元 4,770 项通过。
- [x] P6 审计数据库角色分权：[31 项集成、11 项新增单元与 2 项原流程回归](docs/implementation/2026-10-21-p6-audit-permissions.md)通过；三种真实登录验证边界，四工具受限登录工作流成功；当前工作区钩子单元 4,781 项通过。该轮仅验证数据库角色，Windows 隔离见下一项。
- [x] P6 Windows 双身份/密钥隔离：[实际双账户与 20 项拒绝](docs/implementation/2026-10-21-p6-windows-isolation.md)通过，首签/更新签名和应用两次验签完整；8 项新增单元、24 项本轮单元、1 项旧配置集成、1 正向/4 拒绝准备检查通过，当前工作区钩子 4,789 项通过；生产未启用。
- [x] P6 决策竞态/首版基线：[50 轮混合决策与取消边界](docs/implementation/2026-10-21-p6-decision-races.md)通过；20 项新增集成、9 项既有回归、7 项新增单元及 4,796 项钩子单元通过。修复重复决策、变更绑定重放和独立调用取消；创建/批准/读取各 50 个独立延迟样本。续批等剩余竞态和同候选统一验收继续开放。
- [x] P6 续批竞争与来源恢复：[续批/领取/发送竞争专项](docs/implementation/2026-10-21-p6-renewal-races.md)通过；16 项新增集成、60 项既有回归、4,796 项钩子单元通过。修复续批去重、旧 prepare 关闭新待批调用、停止任务续批和来源恢复阶段丢失；生命周期矩阵同候选统一验收继续开放。
- [ ] P6 真实业务接入：真实 L2/L3 适配器、已发布报告的内容签核、供应商幂等/对账能力仍需逐工具接入验收；本次接线仅使用受控业务输入和独立假 MCP。
- [x] P6 统一预验收入口与首轮修复：[九组冻结与真实千条审计](docs/implementation/2026-10-21-p6-unified-preflight.md)落地；首轮 512/514，两个失败保留，修后另有 46 集成/37 定向单元及 4,814 钩子单元通过，不代表统一候选通过。
- [x] P6 创建/自动过期专项：[7 新增集成、62 既有集成及 4,814 钩子单元](docs/implementation/2026-10-21-p6-creation-expiry.md)通过；修复中途 flush 并发创建冲突、验证丢响应三次重试和跨主体 404，三种自然到期经真实应用进程终止/重启后自动收尾，未调用到期 API 或修改 SQL 期限。
- [x] P6 真实浏览器及外部证据接入代码：[浏览器/候选证据专项](docs/implementation/2026-10-21-p6-browser-and-external-evidence.md)同候选 302 项 P6 分组和 3 项 Chrome 通过、4,833 钩子单元通过；修复列表/SSE 乱序重复卡片，新增 17 证据契约/2 页面单元，Windows nonce/签名/源码绑定及白名单登记已实现。
- [x] P6 上一候选 Windows 实测：[双 SID 与候选绑定验收](docs/implementation/2026-10-21-p6-windows-candidate.md)通过，20/20 权限拒绝、两次 complete、206 部署源码一致、应用退出 0；检查的 2 个 schema/6 个角色残留均为 0。源码未变；后续八组与独立延迟进度见下一项。
- [x] P6 上一候选其余分组与独立延迟：[八组 244/244、十组总计 549/549](docs/implementation/2026-10-22-p6-unified-groups.md)通过；独立创建/批准/读取各 50 样本已封存，未修改冻结源码。
- [x] P6 正式延迟门与新候选工程验收：[正式门及新冻结候选](docs/implementation/2026-10-22-p6-formal-latency.md)完成候选/原始证据绑定、独立重算和拒绝负例；新候选十组 602/602、独立延迟及 Windows 通过，status passed，4886 项钩子单元通过。真实业务/生产生命周期及 WP06 仍开放。
- [x] P6 首个真实本地 JSON 适配器及报告授权/签核接线：[实施记录](docs/implementation/2026-10-22-p6-report-export.md)；50 执行端、26 授权/导出集成、1 Chrome、74 受影响集成与 4957 强制单元通过，默认生产关闭。
- [x] ADR-0061 本地报告导出新候选工程资格：[实施与证据](docs/implementation/2026-10-23-p6-report-qualification.md)；新候选 1004 项冻结、11 组 755/755、Windows 实际导出/WAL ACL、原生备份恢复及独立延迟通过；4990 钩子单元，status passed，生产关闭。
- [x] [真实财务报告审阅准备](docs/implementation/2026-10-23-p6-human-report-review.md)：Amazon FY2025 真实八阶段发布、104,835 字节完整载入，11 项实际 HTTP 及 2 项数据库权限检查及可见 Chrome 通过；本人页面 approve、版本 1，摘要/审计只读回收通过（internal_only）；L2 目标草案未提交，生产关闭。
- [x] [本版真实本机导出及 T0 阶段收口](docs/implementation/2026-10-23-p6-real-report-export-closeout.md)：独立动作批准、实际账户发送 1 次、字节/回执/预算/26 事件锚定一致；发送方停止且历史保留。
- [ ] ADR-0061 剩余业务/生产资格：其他真实资源、生产身份与授权、部署/备份运行约束及生产生命周期；其余真实 L2/L3 资源单独接入，不把工程通过当成 P6/WP06 关闭。
- [ ] P7：Trace 回放读模型、上下文治理、任务/报告/审批/回放 UI、引用导航及成本面板。run SSE、步骤时间/尝试、预算账本和 prompt 注册已在 P4，先盘点并复用，不重复建表。
- [ ] P8：统一 eval 入口、跨阶段同候选复现、消融及可对外使用的成绩；阶段评测原语已有，不代表统一 P8 已完成。

依赖与门槛见 [路线图 P6～P8](ROADMAP.md)。P6 代码通过不等于生产启用；上述真实业务、内容签核和生产生命周期当前未完成，真实审批前端已专项验证，P5 的总体方案不自动包含生产启用、外发或付费授权。

## 长尾缺口、优化与维护

以下均保留为未关闭事项；没有新证据的条目不因这次清理自动勾选。

| 编号 | 当前待办及边界 |
|---|---|
| P1-M1 | 旧 L1/切片/向量的来源保留与按需重建。P3 公开重建及向量复用流程已实际执行，但不能推定所有遗留开发库已升级；文件 hash 去重不会替代重建 |
| 5.3 | `numeric_column_counts()` 仍会把可解析的纯年份计作数值；随真实下游用例确认影响并补专门回归，不重复处理已修好的主数值列范围问题 |
| O-03 / O-04 | 单元格视图复用、按表分批落库，需用实测决定收益 |
| O-05～O-10 | 剩余重复计算，随相关模块修改核对原发现与当前实现 |
| O-12 / O-13 / O-14 | 通用重复文本向量化、批次规模及排序键优化；P3 严格资格下的公开向量复用已交付，不能将两者混为全部完成或全部未做 |
| O-21～O-24 | 磁盘检查 TTL、日志脱敏复用、SSE 背压和配置读取路径；活动 SSE 验收不等于背压优化完成 |
| O-26 / O-27 | 夹具与检查脚本剩余重复 |
| O-17 | 连接池等待超时的结构化错误/503 契约；已有 pool_timeout 配置不等于出口映射已经完成 |
| HNSW | 大批量导入及索引建立的完整成本对照，未测前不调整 |
| 类型范围 | 当前 mypy 范围是 app/tests；scripts/migrations 普遍纳入前补注解，个别工具聚焦检查不代表整个目录已纳入 |
| 测试客户端 | FastAPI/Starlette/httpx 的兼容方案与迁移验证；告警过滤不是完成迁移 |

依据：[优化原始发现与修复边界](docs/reviews/2026-09-21-p1-optimization-fixes.md)、[TestClient 记录](docs/reviews/2026-09-24-f08-starlette-httpx-warning.md)。

<a id="p1整体退出标准尚未关闭"></a>

## 已关闭事项与历史入口

| 原编号/事项 | 当前结论与证据 |
|---|---|
| P0 | 工程底座正式关闭，见[关闭记录](docs/reviews/2026-09-30-p0-closure.md)；历史质量门数字不是当前工作树全量成绩 |
| P1 | 摄取/OCR/HTTP/持久 SSE/恢复及完整质量门正式关闭，见[整体关闭记录](docs/reviews/2026-09-30-p1-full-closure.md)；扫描页当前保留文本与坐标 |
| P2 年度核心 | [v5 正式关闭](docs/reviews/2026-10-04-p2-core-v5-first-run.md)，此前各版失败、incomplete 及审批记录保留 |
| 1 / 2 动态配置 | 读取失败保留上次有效覆盖、启动刷新顺序及运行期 reload hook 均已修复，见[F-01](docs/reviews/2026-09-24-f01-dynamic-config-refresh-fix.md)、[F-02](docs/reviews/2026-09-24-f02-config-refresh-dependency-order.md)；不再写运行期热更新未完成 |
| 5.4 / 5.5 / 5.6 / 5.8 | 摄取状态表、other 表表头、显式单位来源、嵌套表/rowspan 继承均已交付；旧修复证据不改签 |
| 5.2 / 5.7 | 跨页来源/表头继承和 PDF 入事实结构闸门已实现，广覆盖扩展不在此关闭范围 |
| P2-1～P2-5 / P2-V | 基础冲突裁决、同值分账、主表权威度、来源 chunk 查询/生命周期、中文期间及版本链迁移已交付；不再将历史空库盘点当当前库事实 |
| P3-1 / 5.9 | FTS generated column/GIN、统一镜像和 rerank 生命周期/健康检查已交付；无独立 chunk_fts 表 |
| 文档/注释同步 | 本轮已同步当前入口；旧阶段全过程与原编号详见[修订前快照](docs/implementation/2026-10-17-progress-docs-sync/before/TODO.md)，各交付文档保留原始成绩 |

## 执行约定与已踩过的坑

1. 测试/覆盖率的新结论必须由实际命令产生并落盘；引用旧成绩要标明日期、候选和范围。本次文档同步不产生新的业务通过结论。
2. 质量门从 backend 工作目录使用项目配置；Ruff 的根目录默认配置会与 per-file-ignores 不匹配。纯文档变更只做相称检查。
3. 新文件用 LF；命令完成核对退出码和真实输出，不能将无输出、SKIP 或进程启动当通过。
4. 迁移列注释、默认值和 revision 长度是契约；共享/保护源禁止擅自 upgrade head。业务探针只写登记的隔离资源。
5. 稳定动作身份不含 attempt/展示序号；财务值用 Decimal，缺值/币种/scope/scale 不猜测默认。
6. 新摄取或源格变化应走合法生产/版本流程；历史文件去重不自动升级解析数据。受保护 P3 原库、既有公开副本和私有验收边界分别登记。
7. P4 预算维度是 tokens/tool_calls/replans；prompt_tokens/completion_tokens/reasoning_tokens 是适用时的用量细分，缺失不默认为 0，也不伪造供应商回执。
8. 单元测试不碰外部服务；集成必须明确结果和跳过原因。模型/付费、提交、推送与外发按适用授权执行，本轮均未新增。

## 明确不做

- 默认不 push；不将文档更新作为生产启用、付费或外发授权。
- PDF lines/text 来源不绕过结构和来源校验直接进入 facts。
- 不重新采用已否决的文本完整性/列数碎表阈值、文档级单位默认或裸词科目别名。
- 不在无同源性能和费用证据时提高模型并发、替换候选或扩大收费批次。
- 不用旧测试数字、假供应商、局部通过或人工修正覆盖真实整体门；不删除历史失败或重新标记已见数据为未见。
