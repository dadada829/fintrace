# FinTrace —— TODO

> 2026-10-16 基础 RAG 已按修订交付：[交付说明与复现入口](docs/implementation/2026-10-16-p3-basic-rag-delivery.md)。候选冻结、880历史交付及24原件离线核验完成，双Python各252回归、3,952单元通过；新增付费调用0。pro接线单独封存，文本未校准仍保守拒答；7道期间变化和最多8请求未定价补测草案已列出，尚未执行。原严格P3校准、性能、正式绑定与一次消费资格继续单独登记。

> 2026-10-16 原生来源选择修复：[本轮结果与完整证据](docs/implementation/2026-10-16-p3-native-support-contract-repair.md)。累计32次HTTP，不重测已调用窗；30个新生成经无损解码均有效，9修复窗5支持/4未知，其余21对照符合冻结参考。4个原模型错误支持由程序资格拦截，不能称模型语义通过。双环境各386回归、3,939单元，生产flash未切换。下一步冻结单一候选，验证完整Train、冻结Dev及同版全链；正式P3仍开放。

> 2026-10-16 pro有界实测：[原45窗口结果及零调用排版恢复](docs/implementation/2026-10-16-p3-support-model-pro.md)。负责人已允许deepseek-v4-pro，撤销此前暂缓；45HTTP/45次200，35有效/10失败，Intel复合题仍误放行，拒绝推广。离线仅恢复2个正常窗口，仍8失败，正常控制7/8有效；双环境各286回归、250文件同源，原结果及全部证据封存。下一步修输入/输出契约，生产flash与正式P3开放状态保持，不追加本轮调用或扩跑Train。

> 2026-10-15 文字任务隔离：[45窗口实测及全部证据](docs/implementation/2026-10-15-p3-support-task-view.md)，42有效、3证书失败；修复组19TP/4FN/1FP/2TN及3失败，同审核版参考5改善/5退化/16不变/3失败，正常控制6/8、独立负例8/8，拒绝推广。四项原误拒和Intel复合题恢复，但另一Intel题方向仍误判，平安银行证书失败未验证资格检查。双环境各231回归、249文件同源；57HTTP完整保留。下一步处理证据组契约和来源上下文，生产及正式P3开放，另型号暂缓。

> 2026-10-15 已批准来源增补：[独立叠加版本与8窗口回放](docs/implementation/2026-10-15-p3-approved-source-overlay.md)，负责人两题来源增补通过，保留126并增加191及来源单元；6个审核版标签0→1、另2个保持1，旧文件/分值/成绩保持。双环境各177回归、3,699单元与所有叠加文件逐字一致，新模型/数据库0/0。原29新输入组按新参考仍21TP/4FN/2FP/2TN；Intel方向、平安银行归属及4误拒仍开放，未切生产或正式协议，另型号继续暂缓。

> 2026-10-15 来源争议复核：[Apple两题原文替代来源未登记](docs/implementation/2026-10-15-p3-apple-license-source-dispute.md)，全部8个Train窗口均有精确191段原文，当前2正/6负冻结标签保持；两题等价来源增补待负责人独立复核。双Python逻辑文件与原件摘要一致，新模型/数据库调用0/0、未改Gold/标签/生产；另型号试验已暂缓，P3仍开放。

> 2026-10-15 追加证书核验：[33 次补测也未通过](docs/implementation/2026-10-15-p3-support-certificate-challenge.md)，原29项7TP/11FN/2FP/4TN及5失败，正常控制从8/8降至6/8，拒绝推广。原前两阶段重跑0，245文件同源，双环境各159回归、3,681单元，完整证据封存。两方案均未接入生产，错误放行/退化仍开放；[另型号45窗口有界试验](docs/adr/0051-p3-support-model-capability-trial.md)已由负责人暂缓，先复核来源争议，未新增调用。

> 2026-10-15 固定条件修复：[45 窗口实测未通过](docs/implementation/2026-10-15-p3-support-fixed-conditions.md)，43 有效、2 条件提取失败；原 29 项 TP17/FN1/FP8/TN1，比历史新组 3 改善/3 退化/21 不变/2 不可比，拒绝推广。固定控制 8 正/8 负均正确；双环境各 143 回归、3,665 单元，243 文件同源及前后守卫通过，完整证据封存，生产与正式 P3 开放。

> 2026-10-15 定位输入实测完成：[29 对/58 次同端点对照与完整证据](docs/implementation/2026-10-15-p3-support-position-pairs.md)，旧组 27/29 有效、新组 29/29；27 可比对中 8 改善、5 退化、14 不变，2 对旧组失败保留。新组来源不足误放行仍 6 项，不作为达标方案推广。前后守卫及 241 文件同源通过；双环境各 82 回归、3,604 单元，不拟合阈值，生产及正式 P3 开放。

> 2026-10-15 支撑语义审计：[29 项冻结标签分歧与定位输入补全](docs/implementation/2026-10-15-p3-support-semantic-audit.md)。分端点离线报告，不拟合阈值；80 负例窗口误放行 0，但 9 项正问题来源不完整仍为 FP，不能算校准通过。19 项原批次 FN 中 12 项为定位问题，补已有坐标/表格类型及任务范围；372 窗口、59,724 引文和 84,521 定位点保持，双环境各 78 回归、3,600 单元通过；240 文件与 4bde952 同源且完整证据封存。新模型/数据库调用 0，新输入效果未测，生产与正式 P3 仍开放。

> 2026-10-15 剩余响应恢复：[三项冻结原件恢复 3/3](docs/implementation/2026-10-15-p3-support-frozen-recovery.md)，仅取回 4 个原文排版片段并补 1 项 EOF 容器闭合，原严格校验保持。新增模型/数据库调用 0、原有效窗口重测 0；双环境各 65 回归、3,587 单元通过，239 文件与 a3f727d 同源且完整证据已封存。旧 37/3 测量和全部原件未改写，未把恢复计作语义准确性或跨端点校准，正式 P3 仍开放。

> 2026-10-15 原文支撑缺口补测完成：[TokenFlux 仅补原 40 个失败窗口](docs/implementation/2026-10-15-p3-support-tokenflux-incremental.md)，37 有效、3 仍失败；原 320 个有效文本（含 4 unknown）及 12 数值旁路新调用 0。237 文件与 e437f02 一致，语料/原件前后守卫通过；双环境各 46 回归、3,568 单元通过。两批完整证据均已封存，不跨端点拟合阈值；剩余引文/JSON 缺口与语义支撑、四路校准及正式 P3 仍开放。

> 2026-10-15 支撑试验边界修复：[早期两次尝试及全部未执行行已封存](docs/implementation/2026-10-15-p3-support-readiness-fix.md)。第一次配置缺口 0 调用；第二次 3 调用后因复合问题输入缺少确定性上下文及不合规局部证书停止，不能作为准确性结果。新增真实回归，双环境各 604 通过；已修复输入边界、提前依赖检查并启动 v3 全部 360 文本窗口。结果未完成，生产/协议 v2/阈值保持，P3 开放。

> 2026-10-15 支撑核验已采纳：[ADR-0049 已绑定负责人确认](docs/evaluation/p3/support-verification-adopted-v1/adoption.json)，[Train 隔离试验](docs/implementation/2026-10-15-p3-support-verification-train.md)已实现并启动，双环境各 600 回归通过。固定 360 文本判定及 12 数值旁路，模型输入无标签/评分，完整引文与同组原生阈值校验；真实结果未完成，未改生产或协议 v2，不登记阈值、不读 Dev 标签或 Holdout，P3 验收开放。

> 2026-10-15 支撑核验提案：[全部 Train 输入统计完成](docs/implementation/2026-10-15-p3-support-verification-proposal.md)，540 条输出中有 372 个概率窗口，360 个文本支撑窗口、12 个数值旁路；最大完整引文 61,481 字符。新增模型调用 0，未读 Dev 标签或 Holdout。[ADR-0049](docs/adr/0049-p3-quoted-support-verification.md) 提议保留原生分值并增加带原文依据的支撑条件，待负责人采纳；未改生产或已采纳协议，四路校准和 P3 验收保持开放。

> 2026-10-15 期间解析修复：[来源标识年度不再覆盖问题正文](docs/implementation/2026-10-15-p3-source-scope-period.md)。工程身份实库核验 135/135 Train 请求，仅 6 条负例期间从 2024 纠正为 2028；100/100 正例约束、93/93 真实重排输入保持，233 文件和前后守卫通过。双环境各 577 回归、3,522 全量单元通过，不调用模型或读取 Dev 标签；新版本准确性仍待复测，四路校准失败及正式 P3 开放状态保持。

> 2026-10-15 支撑判定研究：[Train 范围前缀对照完成](docs/implementation/2026-10-15-p3-rerank-scope-probe.md)，工程身份 93/93 对、186 调用、0 测量错误，233 文件和前后守卫通过；去前缀命中 57/70，低于保留前缀 67/70，相同误报 1/23，拒绝推广。双环境各 99 回归通过，不读取 Dev，不替代 Top100 全链或登记阈值。原四路校准失败保持。

> 2026-10-15 校准完整结果：[修复版本 880/880 完成并封存](docs/implementation/2026-10-15-p3-calibration-measurement-v2.md)，失败/评分错误 0/0，192 数值槽/128 辅助事实精确匹配，240/240 负例状态正确且无数值答案。四路有效样本均足够，但校准 0/4 通过；正常重排 Dev TPR 41/42、FPR 2/13。冻结分值穷举证明三个回落路径单阈值均达不到准确性门，转向证据支撑与评分改进，不能继续靠补样本或 Dev 调阈值关闭。3,488 单元通过，生产阈值未登记，正式 P3 开放。

> 2026-10-14 修复版本续测：[新六条负责人批准已接入，负例共 60 条](docs/implementation/2026-10-14-p3-calibration-approved-v2.md)；工程身份预检 160 正例审批、42 原负例、18 补充前提及 143 原文上下文、230 文件同源、前后守卫通过，双环境各 88 回归通过。220 输入×四路的 880 调用已自动启动，尚未判定；原 856 调用及未通过成绩保持，生产阈值未登记，正式 P3 仍开放。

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

> 2026-10-13 续做：[词法成本对照](docs/implementation/2026-10-13-p3-lexical-cost.md)有效轮 720/720、84/84 严格结果相等、25,160 候选无越界；公开挂载顺序误报修复并完整 guard 通过。绑定词项与延后正文读取均未稳定改善混合问句，不推广；继续评分内部成本优化，50 ms 和正式三轮仍开放。

> 2026-10-12 续做：[词法计划退化修复](docs/implementation/2026-10-12-p3-lexical-plan-fix.md)已通过普通工程身份实测：360/360 成功，84/84 严格结果保持，180/180 修复调用仅执行 custom。混合复用词法 p95 降至 61.432/79.981 ms，50 ms 仍未达标；下一步继续性能优化及正式三轮。以下此前摘要保留历史数字；公开排序对照已完成，默认 ts_rank。

> 更新日期：2026-10-12。P3 Task 5–7 公开工具已完成，协议已采纳，私有 61/61 内容复核及 IBM 附件资格 1/1 已登记。公开词法上限：Train Narrative 45/45、Table 25/25，Dev Narrative 27/27、Table 15/15；公开上限 112/112、全部切片达到 95%。正式候选冻结与完整排名指标仍待完成。全链工程 p95 14,064.4990 ms，超出 13 秒预算，1 次重排超时降级。私有实库 documents/chunks/facts 为 0/0/0、负例实库收据 0/21；宿主侧工程身份隔离已完成并留证（[宿主隔离记录](docs/review/2026-10-12-host-isolation.md)），CentOS 侧 Boundary 待私有封存时落盘；正式 P3 未验收。详情见[本轮记录](docs/implementation/2026-10-12-p3-candidate-union.md)。
> 当前优先：**P3 私有生产与正式封存**。Task 2/3/5/6/7 工具完成，Task 4 工具及公开验证已交付。协议策略缺项 0，正式产物绑定仍缺 8。宿主侧工程身份隔离已落地：工程身份不再持有 root 私钥、VM 文件与 Docker 能力，5 项实测核验通过并留证；私有生产绑定、负例完整语料前提、正式 split/seal、完整 Top-10 指标与校准仍开放。P0/P1/P2 历史验收保持。
> P0 工程底座已关闭：依赖锁、离线锁门、双干净 Python 3.11 完整质量门、真实迁移往返与 HTTP 启停均通过；同源候选 `66c2a08`，详见 [P0 关闭记录](docs/reviews/2026-09-30-p0-closure.md)。这是 Phase 0 的关闭，不表示历史审查中 P2/P3 的 P0 优先级业务风险已关闭。

> P1 已整体验收关闭，F-P1-01～10 已修复并有回归证据。最终 C-v6 为 896 单元、78 真库集成通过，合并分支覆盖率 91%；冻结集主表 30/30、已分类表头 88/90、C 类表头 811/820；完整 PDF 开启 OCR 后的 159,018 格、9,691 个 chunk 来源与幂等通过。固定环境三轮性能基线已完成；用户已确认 40 表标签，复验碎裂召回 20/20、健康误拒 0/20，退出 0，见 [整体关闭记录](docs/reviews/2026-09-30-p1-full-closure.md)。上一轮四项修复保留在[代码验收](docs/reviews/2026-09-30-p1-code-acceptance.md)。

## P1：整体退出标准已关闭（2026-09-30）

- [x] 冻结 `p1-core-v1`：10 份 SEC HTML、3 份 A 股完整 PDF，含来源/hash/预期表、3/13 文档 holdout 与扫描变体；同一候选通过定位与两类表头门。首次 holdout 消费单列保留。
- [x] 冻结至少 20 张健康 PDF 表和 20 张碎裂表的人工真值；用户确认记录绑定冻结候选包 hash，复验碎裂召回 20/20 =100%、健康误拒 0/20 =0%，逐表保留拒收原因。
- [x] 交付 HTTP 摄取、扫描件 OCR、任务恢复与持久 SSE：三类各 3 份真实来源输入、进程终止恢复、事件重放零丢失与断连清理通过；真实供应商 6 向量落库。OCR 目前保留文本与坐标。
- [x] 三份完整 PDF：159,018/159,018 格往返、9,691/9,691 chunk 来源可解析、重复摄取新增业务行 0；160/160 唯一金标准事实查询通过。
- [x] 固定数据、环境与硬件，连续三次记录性能和原生内存基线：16 输入 ×3 串行轮次，三轮产物计数一致；按 HTML、原生 PDF 和扫描页分列。

P1 后的维护任务（不替代上面的退出门）：

- [ ] 为受旧 rowspan/续表来源缺陷影响的历史 L1、切片与向量制定保留旧来源的重建流程；文件 hash 去重不会自动更新历史数据。本轮保留开发库既有 6 份文档，验收写入均隔离或回滚。

> P2 关闭依据：**P2年度主表核心已正式验收关闭**（2026-10-04）：[v5首次正式验收](./docs/reviews/2026-10-04-p2-core-v5-first-run.md)：810/810，SEC446/446、A股364/364，官方442/446；严重错误0，硬门2/2；passed/退出0。本次4/20报告首次未见，消费后不退款；整包审批和全流程同候选验收完成。季度、港股、附注扩展仍按独立任务验收。
> P0 关闭时的质量门快照（2026-09-30）：双干净环境均 862 单测、68 真库集成测试通过；合并分支覆盖率 91%；Ruff、203 文件格式检查、152 源文件 mypy、隔离 schema 迁移往返与 `alembic check` 均通过，见 [P0 关闭记录](docs/reviews/2026-09-30-p0-closure.md)。P2 广覆盖业务数据仍引用前轮原始记录；本轮只重放缓存样本的 SEC/PDF 数据库来源回归，没有重新抓取或复测 Sina、上交所、港交所外部服务：三份 A 股年报源格金标准此前为 162 match、152 no_data、0 mismatch；20 份年报 Sina 辅助比对为 495 match、13 mismatch、1,115 no_data；六份 Q1/Q3 季报为 224 match、160 no_data、0 mismatch，`no_data` 均不计通过。前轮上交所 XBRL 有限交叉核验：茅台 2024 Q1/Q3 14/14 match；5 家沪市年报 49 个候选中 32 match、17 no_data，4 份 2024 年报接口无数据。港交所样本仍为 7 match、3 no_data。业务关闭项见[最新上交所 XBRL 来源复核](docs/reviews/2026-09-29-p2-continuation-code-review.md#十上交所-xbrl-官方来源有限交叉核验2026-09-29)、[季度补修验收复核](docs/reviews/2026-09-29-p2-continuation-code-review.md#九季度主表标题与-no_data-验收契约补修2026-09-29)、[本轮 P2 代码续做记录](docs/reviews/2026-09-29-p2-code-continuation.md)、[P2 总体验收记录](docs/reviews/2026-09-29-p2-total-acceptance.md)和[A 股 PDF 数据库回读记录](docs/reviews/2026-09-29-p2-a-share-pdf-database-e2e.md)。
> 保留旧编号，方便代码注释和审查记录引用；已关闭项移到文末，不再混入待办。

## P2：年度主表核心已关闭；扩展验收与历史交付

以下带日期的实测数字属于当时的样本与验收快照；年度核心的当前关闭依据为 v5 首次正式验收。
季度、港股、附注及更广官方来源覆盖继续独立跟踪。

### 5.7 PDF 回退路径：进入事实层前增加结构校验

**状态（2026-09-28）：PDF 行结构校验和来源权威度裁决已接入；五份 SEC PDF 孪生年报的指定审计主报表页已复核。** 质量通过的 MSFT 表有 6 项和 HTML 精确期间/值匹配；BABA 另有 2 项同值但只有 YEAR 精度，均被精确期间校验判为 `NO_DATA`。本轮不是整份 PDF / 附注覆盖评测。

- [x] 对 PDF 来源验证标签完整性与标签/数值行对应关系，校验不过写入 `fact_gaps`，保留原因。
- [x] 写入和查询按来源权威度排序；结构化来源优先于 PDF。
- [x] 用五份 HTML/PDF 孪生年报的指定审计主报表页验证碎表拒收及健康表可用性；9 张表被判低质量、2 张通过，命中指标行有 23 项质量拒绝；MSFT 质量通过表的 6 项候选与 HTML 精确匹配。

为什么优先：质量闸门通过只表示满足下限，不表示表格完整；碎标签可能对应错误科目或数值。
依据：[PDF 截断决策](docs/reviews/2026-09-22-pdf-truncation-rule-decision.md)；复测工具：`scripts/p1_pdf_truncation_eval.py`。
实测范围和 BABA YEAR 精度边界见[真实孪生 PDF 闸门记录](docs/reviews/2026-09-28-p2-pdf-guard-real-twins.md)。
明确不做：不给 `is_low_quality` 添加已被否决的文本完整性阈值，不按列数判碎表，不一律拒绝 PDF 来源。

### 5.2 跨页表格合并与表头继承

**状态（2026-09-29）：续表识别、合并与 A 股 PDF 数据库回读已验证。** 三份年报走完整生产解析，共 968 张逻辑表、158,948 个格、15 张跨页表；数据库逐格回读差异为 0，`spans_pages` 与行级页码/bbox 映射全部一致。

- [x] 用真实跨页表验证续表识别条件并固定合并策略。
- [x] 合并逻辑表，继承期间列、表头、单位并保留原页/单元格映射。
- [x] 用三份真实 A 股 PDF 对合并结果做数据库落库回读及全表数值连续性验收；158,948/158,948 单元格及 162 条金标准源格回读通过，事务结束 rollback。

为什么优先：跨页表头丢失仍阻塞 A 股事实抽取。
依据：[来源页码修复](docs/reviews/2026-09-24-f03-source-page-mapping-fix.md)；代码：`backend/app/ingest/store.py`。

### 5.1 / P2-5 A 股、港股真实样本覆盖

**状态（2026-09-29）：三家公司 2023–2024 年报已走完整数据库回读；另已采集 10 家公司 20 份 CNINFO 正式年报，并试跑 Q1/Q3 与港股报告。20 份年报的新浪辅助比对为 495 match、13 mismatch、1,115 no_data；no_data 不能算通过。港交所 2024 年报的一份有限交叉核对为 7/10 match，3 条 no_data 未计通过。完整独立金标准、官方结构化来源、差异/no_data 审阅、港股与附注覆盖仍未闭环。**

- [x] 依赖 5.2 合并跨页表，传递期间列、单位和原始来源。
- [x] 以新浪真实快照覆盖 2023–2024 的 8 个季末期间；发生额按年初至今显式标记。
- [x] 为三家公司主报表可比指标建立 2023/2024 独立来源金标准（162 条，含精确源格与期间）。
- [x] 将三份年报完整 PDF 落库并回读全部表格格值/来源坐标；162 条金标准映射为 160 个唯一事实身份，查询 160/160 通过，回滚前后数据库计数一致。
- [x] 采集 10 家公司 2023/2024 年 CNINFO 正式年报 PDF（20 份，sidecar 保存 URL/SHA256），最终生产报表页探针产出 1,894 个候选及 3,865 个缺口。
- [x] 采集平安银行、贵州茅台、宁德时代 2024 Q1/Q3 正式报告（6 份）；修复中文标题选页、年初至报告期末标题分类、季度期间/续页映射、EPS 拆行及变动说明摘要表误分类。full / 标题选页探针分别产出 484/1,013 与 480/741 个候选/缺口；Sina 对照 384 个去重身份为 224 match、160 no_data、0 mismatch、0 incomplete。
- [ ] 关闭季度数据验收：160 条 no_data 中 62 条无同指标同期间新浪观察值，98 条宁德时代候选因币种未披露/未能从表格上下文确认而不可比较；已确认不默认 CNY。需要补同口径独立来源或逐条人工金标准，no_data 不计通过。
- [x] 建立并正式通过年度核心 `p2-gold-v1`：完整标签、审批与首次未见退出门均由 [v5 正式验收](docs/reviews/2026-10-04-p2-core-v5-first-run.md)关闭。旧主要科目 pilot 的未达标成绩保留在历史记录中，不能当作当前年度核心状态。
- [x] 接入上交所 XBRL 有限交叉校验适配器并复测真实数据：茅台 2024 Q1/Q3 为 14/14 match；5 家沪市目标的 2023/2024 年报候选为 32 match、17 no_data，4 份 2024 年报无接口数据。来源与限制见[上交所 XBRL 来源复核](docs/reviews/2026-09-29-p2-continuation-code-review.md#十上交所-xbrl-官方来源有限交叉核验2026-09-29)。
- [ ] 建立覆盖 20 份年报的 A 股官方/交易所结构化来源交叉校验；当前 SSE 映射只覆盖 8 个合并口径主表指标，母公司候选和 YEAR 精度继续 no_data，4 家沪市样本的 2024 年报在接口不可用；深交所同等级来源与 CNINFO 数据服务 API 覆盖仍未确认。不能以 32 条 match 关闭全体年报官方来源项。
- [ ] 扩展其余 `metric_dict` 科目与附注事实金标准；逐项审阅 20 份年报批次中的 1,115 条 `no_data` 候选，不能将 `no_data` 计作通过。
- [ ] 扩大港股样本并验证词表、币种/数量级与期间规则；当前 HKEX 2024 年报优先页探针得到 7 个事实候选和 148 个缺口，10 条选定事实与独立 HKEX 年度财务报表对照为 7 match、3 no_data；单一样本不足以关闭覆盖项。

依据：[A 股首轮复测](docs/reviews/2026-09-22-p2-5-a-share-retest.md)、[中文期间修复及限制](docs/reviews/2026-09-24-f05-chinese-period-fix.md)。
入口：`scripts/p2_priority_probe.py --full`；独立来源比对：`scripts/p2_a_share_validation_probe.py`；样本缓存：`backend/var/samples/a-share/`。

### P2-1 / P2-4 跨表权威度、剩余冲突与分部指标

**状态（2026-09-28）：现有 18 份 SEC 年报评测中，表内判据 0 失败、全流权威裁决 0 失败；数据库事务回读还发现并修复 BABA 同值候选选错来源表的问题。**

- [x] 定义审计主报表、附注明细、分部表和 MD&A 的来源权威度，并让写侧、读侧及评测共享候选排序；无标题主表按结构补认，VIE breakdown 仍归附注。
- [x] 复测 JPM 跨表撞身份案例；数据库事务回读保留 table 328 主报表候选，且不受较早出现的低权威来源抢先影响。BABA FY2025 总资产也从 VIE breakdown table 13 改由审计主表 table 25 提供。
- [x] 复核当前 JPM 表72：FY2025 的 57,048 对应 2025-12-31，58,471 对应 2024-12-31；FY2024 表79 与 FY2023 表73 的期间和值也一致。
- [x] 扩展 `scripts/p2_eval_set.py` 到 18 份年报，并加入分部 subtotal 尾部判定、小节前缀终止与输入顺序稳定性回归。

限制：旧记录引用的 JPM 表72历史原始文件不在现有样本缓存，不能逐字复现当时的映射错误；本轮确认的是现有三份年报与生产解析结果。细节见[权威度与期间复核记录](docs/reviews/2026-09-28-p2-authority-period-evaluation.md)。

依据：[A 类冲突记录](docs/reviews/2026-09-22-p2-1-a-class-conflicts.md)、[合计行优先与跨表残留](docs/reviews/2026-09-22-p2-4-total-row-priority.md)、[ADR-0021](docs/adr/0021-facts-layer-schema.md)、[数据库端到端验收](docs/reviews/2026-09-28-p2-facts-database-e2e.md)。

### P2-2 历史事实的 `source_chunk_id` 回填与生命周期验证

**状态（2026-09-28）：精确回填路径与开发库只读盘点均已验证。** 新事实关联规范 row chunk，缺失时进入 `fact_gaps`；本轮开发库中没有历史 facts，因此不需要写入回填。

- [x] 只读核实历史事实是否仍有 NULL；开发库结果为 0 facts / 0 NULL。执行 `--rollback` 探针得到 `BackfillReport(linked=0, unresolved=[])`，没有提交任何变更。
- [x] 对不可绑定的数据保留诊断记录，不猜测关联。
- [x] 集成测试验证 chunk 重建时事实来源关联不变、源格变化时拒绝重建。

依据：[事实关联 row chunk 修复](docs/reviews/2026-09-24-f04-source-chunk-link-fix.md)。当前新写入缺少 row chunk 时进入 `fact_gaps`。

### P2-V 事实版本链迁移与在线验证欠账

**状态（2026-09-28）：开发库在线升级、`alembic check`、真实迁移/版本链集成测试和 SEC 年报数据库端到端回滚验收通过。**

- [x] 确认使用预期数据库配置，执行 `alembic current`、在线 `upgrade head` 和 `alembic check`。
- [x] 跑版本链、当前事实唯一性、同事务幂等、缺口幂等及来源字段的真实集成验证。
- [x] 在事务内临时 schema 验证降级，结束 rollback；没有降级开发库。
- [x] 重跑事实落库端到端脚本：10 份年报处理、8 项精确值/期间/源格/chunk 查询通过，回滚前后数据库行数一致；结果写入[端到端验证记录](docs/reviews/2026-09-28-p2-facts-database-e2e.md)。

依据：[F-03~F-07 修复与验证限制](docs/reviews/2026-09-23-p2-f03-f07-fixes.md)、[迁移专项记录](docs/reviews/2026-09-24-f06-migration-online-verification.md)。

### P2-A 年度核心验收交付历史（v5 已关闭）

- [x] 独立冻结核心报告成员与两个市场的新保留集；原文来源、身份、字节、下载顺序与消费历史已核对，见[核心报告准备](docs/reviews/2026-10-03-p2-core-data-preparation.md)。该项关闭成员准备；后续标签与官方参考准备见下一项，人工审批和生产退出门仍开放。
- [x] 独立准备完整核心事实候审包与官方参考缓存：20 份年报、781 条唯一事实、每份至少 20 条、4 份未见报告；781 条/863 个来源原格数值回读一致，445 条 SEC 官方原始行匹配。修复真实标注失败并冻结逐字格式；见[准备记录](docs/reviews/2026-10-03-p2-core-gold-annotation.md)与[人工候审清单](docs/reviews/p2-core-labels-v1/human-review.md)。
- [x] 修订三一两条营业总收入指标身份，保留旧包与完整事实分母；用户已确认完整 `p2-gold-v1-revision-2.json`，审批绑定新摘要，见[修订与确认记录](docs/reviews/2026-10-03-p2-core-label-revision.md)。
- [x] 完成修订2首次完整核心运行并记录4报告首次消费：749 match/14 mismatch/18 no_data；严重口径错误12，官方427/445；完整原结果封存。该运行failed/退出1，P2仍开放，见[首次核心记录](docs/reviews/2026-10-03-p2-full-closure.md)。
- [x] 修复v4青岛啤酒34条缺失及PDF来源误拒：整份225页报告生产入库/查询回归34/34，全部159条返回事实来源审计错误0，两项硬门通过；见[修复结果](docs/reviews/2026-10-04-p2-v4-extraction-repair.md)。
- [x] 修复后完成同候选完整805条固定集回归：805/805，SEC449/449、A股356/356，官方445/449，严重错误及全部2172条事实来源错误0；两项硬门通过，消费防线27项回归通过，见[完整结果](docs/reviews/2026-10-04-p2-v4-full-regression.md)。本次incomplete/退出2，不能关闭P2。
- [x] 独立冻结并获批v5新保留报告：英特尔2024、Adobe2024、福耀玻璃2024、海螺水泥2024；810条整包、166条新事实，644条旧开发审批原样沿用，原格与完整工程门通过。
- [x] v5新未见报告已完成同候选首次完整正式退出门：810条固定分母、4/20首次未见，实际passed/退出0；见[最终结果](docs/reviews/2026-10-04-p2-core-v5-first-run.md)。v3/v4消费及历史首跑失败保持原样。

以下按原交付顺序保留当时的 pilot、失败和 incomplete 结论；这些旧运行不替代 v5 的正式关闭结果：

- [x] 冻结严格金标准格式、审批 hash 绑定与逐字契约；保留真实双市场 pilot，全部为已消费开发样本，未制作 P2 人工审批。
- [x] 修复真实 MSFT 冲突缺口漏计与重跑重复，并兼容历史理由；独立提交 `12c412b`，真库回归和完整质量门通过，见[本轮代码验收](docs/reviews/2026-10-02-p2-code-acceptance.md)。
- [x] 完成同次候选的[统一评测入口](docs/evaluation/p2-gold-v1.md#统一评测入口)实跑验收：双市场 pilot 76/76，来源、重放、并发与 PDF 硬门通过；状态 `incomplete`、退出 2。仅关闭工具交付，400 人工事实、未见 holdout 和 100 官方双来源仍待补齐，见[pilot 归档](docs/reviews/2026-10-02-p2-pilot-evaluation.md)。
- [x] 完成既有归档数据盘点及旧 A股标签原页核对；162 条旧标签金额/单位/期间/原格与辅助缓存一致，合并等价来源后形成 166 条扩展候审 pilot。见[数据续验](docs/reviews/2026-10-03-p2-data-label-acceptance.md)；3 个缺 URL 归档隔离，全部样本已消费，未制造事实审批或未见集。
- [x] 扩展数据同源统一入口实跑：166/166、全返回 387 个事实结构来源审计、重放、39 条真库及 PDF 硬门通过；最终 incomplete、退出 2。官方同口径仅 6/6；仍缺 400 条人工事实和未见集，见[封存运行](docs/reviews/p2-data-evaluation-v1/report.md)。

- [x] LLM 结构化补充抽取通道（通道 B）及与规则通道的候选去重/冲突处理已接入；仍需扩大真实样本验收。
- [x] SEC XBRL 适配、事实落库与差异分类已接入；新增 SSE XBRL validation-only 适配器用于有限 A 股官方交叉核验，但不提供完整年报/主体范围覆盖，也不会为 PDF 候选补币种。
- [x] 确定性勾稽关系校验与计算指标执行已实现并纳入流水线；广覆盖金标准仍待补充。
- [x] 核对字典数量门槛：`all_metrics()` 定义 83 项（ROADMAP 要求至少 80）；生产流水线会幂等播种字典。
- [x] 同一候选正式通过 `p2-gold-v1` 三指标和市场切片门（[v5 首次正式验收](docs/reviews/2026-10-04-p2-core-v5-first-run.md)，2026-10-04）：810/810，SEC 446/446、A股 364/364，官方 442/446；严重错误 0、硬门 2/2、passed/退出 0。v4 完整固定集回归 805/805、[首跑失败](docs/reviews/2026-10-04-p2-core-v4-first-run.md)、Sina辅助比对及旧关闭数字保留为历史快照。2026-10-05 修正 v5 回归的消费日志哈希绑定：正式验收合法追加第 5 个消费事件，旧测试整文件字节比较误报；回归改为冻结前缀 + 摘要链校验，两个 hash 原值与 Gold/audit/正式验收结果均未动，见[提交验证](docs/review/2026-10-05-p3-commit-validation.md)。
- [x] 平安银行 2024 Q1/Q3 样本已验证季度期间边界与 EPS 拆行标签；贵州茅台期间精度和宁德时代零候选问题已在 [季度补修复验](docs/reviews/2026-09-29-p2-continuation-code-review.md#九季度主表标题与-no_data-验收契约补修2026-09-29)关闭。[ ] 季度数据的独立金标准、缺失参考与未披露币种，以及附注表覆盖仍待验收；不能把技术修复等同于业务通过。
- [x] 复核年粒度的限制：BABA PDF 只抽到 YEAR 的两项事实被 `validate_candidate` 判为 `NO_DATA`；补出的 12-31 未当成精确财年日期。

依据：[ROADMAP P2](ROADMAP.md)、`backend/app/facts/extractor.py`、`backend/app/facts/calendar.py`。

## P3：完整混合检索

- [x] [公开工程冻结、排序比较与性能定位](docs/implementation/2026-10-12-p3-public-rank.md)：Train 固定 16/9 网格及胜出参数，Dev 单次固定配置对比，双配置来源 60/60、76/76，L1–L4 Complete 42/42；MRR@10 0.9222、Table Recall@5 1.0000，BM25 未满足净胜晋级门，默认保持 ts_rank。整链 p95 9,248.526/8,327.899 ms；仅一轮诊断，词法 50 ms 门仍未过。
- [ ] 基于实际驱动的 custom→generic 耗时跃升修复词法计划选择，并验证原候选、分值、顺序与来源保持；随后执行同一候选正式三轮性能。定位对照中 Table 从第 2～5 次中位数 55.353 ms 升至第 6～8 次 3,205.626 ms；MATERIALIZED query_once 在直接查询中更慢，不能直接按单点对照发布。

**准备进展（2026-10-12）**：协议已有真实采纳收据；公开 160 题生产绑定及 42 条负例实库前提已齐。私有 40 正例/21 负例完成标注，61/61 独立内容复核及新增 IBM 财务附件资格已登记，48/48 来源组通过。Task 5 公开清单、Task 6 实库只读共享校验与负向探针、Task 7 无排序候选测量完成；Dev Narrative 两项过滤漏失已修复，公开上限 112/112；正式冻结和排名门继续开放。私有实际库仍为空，负例实库收据 0/21；宿主侧工程进程的 root/VMX 旁路已关闭并留证（2026-10-12，见[宿主隔离记录](docs/review/2026-10-12-host-isolation.md)），holdout 库 schema 对齐后开始私有生产；正式来源计划/私有生产绑定、密封未闭合。辅助准备与复核在 CentOS 内执行，未运行正式候选或消费密封验收批次。

- [x] [Task 4 负责人运行环境部署工具](docs/implementation/2026-10-09-p3-task4-owner-runtime.md)：固定源码/锁定依赖、公开角色 pilot、工程 SSH 上传及摘要复核完成。
- [x] [Task 4 公开角色部署验收](docs/implementation/2026-10-09-p3-task4-role-pilot-acceptance.md)：真实 UID 输入隔离、公开消费账本、代码/镜像完整性核对通过；保留 root SSH，正式管理员隔离仍未成立。
- [x] [50 条指南试点工程准备](docs/implementation/2026-10-09-p3-guideline-pilot-50.md)：四份已见 Train 报告、四类真实问题、独立原文回读、65/65 来源组、逐题复核册及回归已交付。
- [x] [负责人复核及指南 v1 冻结](docs/implementation/2026-10-09-p3-guideline-freeze.md)：实际“通过”结论绑定同一 50 题包，reviewed 收据及指南摘要核验通过，原草案保留。
- [x] [六份私有源及资格元数据](docs/implementation/2026-10-09-p3-six-holdout-inventory.md)：6/6 来源摘要、18/18 普通角色拒绝、实际家族复核、六份完整声明收据；新版本保留原家族切分，不代表正式隔离。
- [x] [公开 Train/Dev 160 题工程准备](docs/implementation/2026-10-09-p3-public-train-dev.md)：100/60 固定类型配额、20 份已见消费链、203/203 来源组与 131 个财务输入核验，原 50 题保持；无私有正文读取或正式运行。
- [x] [公开题集新增标注复核与跨页补充冻结](docs/implementation/2026-10-09-p3-public-annotation-freeze.md)：实际“通过”结论绑定新增 110 题及补充条款，原 50 题审批保持；公开 160 题复核完成。
- [ ] 私有实际 corpus 生产、40 条正例 binding、21 条负例实库前提、正式来源计划与密封；公开 160 题 binding 及 42 条负例前提已完成。
- [x] [剩余负例/私有标注准备](docs/implementation/2026-10-09-p3-remaining-annotation.md)：42 个公开负例请求草案、40 正例/21 负例的负责人分配和匿名收据模板；准备不计已标注，实际 corpus 前提及私有 Gold 待完成。
- [x] [全部预登记来源摘要补齐](docs/implementation/2026-10-09-p3-public-source-completion.md)：NVIDIA 2024、Oracle 2024、工商银行 2023、隆基 2023 原件身份核验；30/30 来源摘要，新文档计划 v3 保留原 14/10/6 家族切分，原 160 题保持。
- [x] [负责人私有标注工作区](docs/implementation/2026-10-09-p3-owner-annotation-workspace.md)：VM 中 61 个空白工作项、62 个 root-owned 0600 文件；186 次普通角色读取拒绝及空白组装/重复初始化拒绝，工具包与冻结 schema 固定；记录保留初始化时状态，后续草案进展见下一项。
- [x] [VM 原件辅助标注及自动来源复核](docs/implementation/2026-10-09-p3-private-annotation-assist.md)：实际填入 23 正例/14 负例草案，保留 37 份原空白字节备份及私有复核册；321/321 原件回读、26/26 必需组、189/189 普通读取拒绝；草案不代表独立复核通过，余下 17 正例/7 负例和完整 corpus 前提开放。
- [x] [补齐剩余 24 项草案](docs/implementation/2026-10-10-p3-ibm-annotation-completion.md)：当前私有 40 正例/21 负例，正例类型 12/10/10/8；405/405 原件回读、48/48 来源组、已有 55 项原字节及原六份报告保持。
- [x] [既有协议采纳及私有复核](docs/implementation/2026-10-12-p3-policy-private-review.md)：策略缺项 0，61/61 内容复核、附件资格 1/1、来源组 48/48；历史草案与工作区保留。
- [x] [Task 5 公开 corpus 清单](docs/implementation/2026-10-12-p3-corpus-manifest.md)：24 报告、13 表、72,630 切片/向量；实际 FTS 环境及逐切片内容/来源快照。
- [x] [Task 6/7 共享校验与候选上限](docs/implementation/2026-10-12-p3-guard-ceiling.md)：实际共享只读快照及前后相等；2/2 同数量内容变动拒绝；最终上限 110/112。
- [x] [Dev 两项词法过滤漏失修复](docs/implementation/2026-10-12-p3-candidate-union.md)：v3 通用候选并集；Dev Narrative 27/27、公开上限 112/112；原问句/来源/分母与旧失败证据保留，正式 A/B 必须共同冻结新候选过滤。
- [ ] 全链性能与重排稳定性：最后完整工程轮 p95 14,064.4990 ms 高于 13,000 ms，normal 201/degraded 1；一次重排超时的来源仍完整。固定 Dev、并发 1、三轮正式性能门尚未执行，禁止用来源覆盖通过代替性能通过。
- [x] [管理员与宿主隔离安排](docs/evaluation/p3/owner-host-isolation-v1.md)：宿主侧已完成并留证（2026-10-12）：独立普通 Windows 工程身份 `fintrace-engineering`（仅 Users 组）、VM 目录 30 项与 root 私钥 Deny ACL、工程自有 SSH 密钥仅授权到 CentOS `fintrace-engineer`；5 项实测核验（root 私钥/VM 文件 ACL 拒绝、root SSH 拒、Docker 拒、工程身份 UID 1000、私有目录与 holdout 库组合拒绝、负责人 root 保留）通过，记录见[宿主隔离记录](docs/review/2026-10-12-host-isolation.md)。CentOS 侧 runner/scorer/engineer UID 分离的 Boundary 由 `p3_seal_holdout.py` 在私有封存时落盘；3 个补录项（4b 原始输出、VMware 控制台半项、公开只读正向访问）不阻塞宿主隔离结论。
- [ ] 私有负例完整 corpus 前提与生产 binding，完成正式 split/seal；正式产物八项绑定、Top-10 指标与校准继续开放。
- [x] [公开 24 份生产语料与运行核验](docs/implementation/2026-10-10-p3-public-corpus.md)：14/10 报告入库、67,842/67,842 向量；160 题核对、157 题绑定，负例前提 37/42；完整实库指纹与既有只读角色实测通过。
- [x] 公开原剩余三题生产绑定及五题语义复核已完成：当前公开 160/160 binding、42/42 实库前提；指定五题独立语义审批不代签其他 37 条负例。
- [x] [公开 160+42 工程预验收测量](docs/implementation/2026-10-10-p3-public-preaccept.md)：全部 202 请求实测、完整 corpus 指纹不变，逐请求结果与固定分母已归档；业务结论未通过。
- [x] [显式运算及未知输出单位误答修复](docs/implementation/2026-10-10-p3-numeric-request-fix.md)：202/202 真库请求，原 12 条错误金额全部消除、42/42 负例无数值；53 定向及 2,506 单元通过。运算未执行时明确拒答，P3 未关闭。
- [x] [表格、双期、组合及开放描述路由修复](docs/implementation/2026-10-10-p3-routing-fix.md)：202/202 真库请求，160/160 意图与路由；42/42 负例无数值，计算值/单位精确匹配 9/11；463 定向、2,701 单元通过，补裸 dollars 币种误答拒绝。
- [x] [真实来源上下文与部分定位适配](docs/implementation/2026-10-10-p3-source-context-fix.md)：Fact/Calc/表格行交付真实原格上下文，3 处几何重定位实库复核；202/202 同轮请求、来源组 77/203、完整来源 59/160，新增 34 条、退步 0；370 定向及 2,720 单元通过。
- [x] [Calc 版本与具名输入来源适配](docs/implementation/2026-10-11-p3-calc-adapter-fix.md)：旧真实交付独立重计分，9/9 已交付 Calc 通过资格及 Decimal 重算，计算来源组 8/22；总来源组 85/203、完整来源题 63/160，新增 4、退步 0；107 定向及 2,828 当前工作树单元通过，未重新检索或测新版延迟。
- [x] [摄入生产收据误签修复](docs/implementation/2026-10-11-p3-ingestion-provenance-fix.md)：旧报告跳过解析不再改签当前生产者；只读空业务库预检、并发去重及源码变化拒绝。真实旧库拒绝且 corpus 保持；新增 28 回归、135 定向、2,856 单元及 9 条摄入/索引实库通过，开发库原数据/结构前后保持。
- [x] [新版公开重建目标与空库验收](docs/implementation/2026-10-11-p3-public-rebuild-bootstrap.md)：CentOS 同一公开实例新建 fintrace_eval_20261011_v2、固定新 revision、独立角色；3 实际 SQL 拒绝及 2 旧账号连接限制通过；63 定向、2,866 单元通过，旧库与 13 个用户路径保持。
- [x] [新版公开报告真实重摄入](docs/implementation/2026-10-11-p3-public-reingestion.md)：24/24 新报告记录，67,842 切片、2,670 事实；原件与 L1 计数保持，Meta 缺币种 21 条拒写及 7 个去重缺口实库核验，实际生产源码冻结及收据归档。
- [x] [新版公开向量与运行绑定核对](docs/implementation/2026-10-11-p3-public-vector-binding.md)：67,842/67,842 向量，58,840 复用独立回读全通过、9,002 真实 API；157/160 绑定、37/42 负例前提，缺口及 160+42 分母保持；27 定向、2,893 单元通过，旧库与用户路径保持。
- [x] [新版首轮非空词法 score 映射修复](docs/implementation/2026-10-11-p3-lexical-score-fix.md)：202 首轮发现 3 个 AsyncSession 列映射降级，5 条真实失败回归；修复后 37 定向含 2 真库、2,896 单元通过，三分支 SQL 与 v1 规则保持。
- [x] [新版重建后完整候选 160+42 重测](docs/implementation/2026-10-11-p3-public-v2-preaccept.md)：最终 202/202、错误/降级 0、来源组 87/203、完整来源题 65/160；负例无数值 42/42、状态 36/42，计算精确 9/11；4,088 来源片段范围核验与新库全指纹前后保持。初轮及旧历史保持，生产收据不改签。
- [x] [五条公开负例语义复核](docs/implementation/2026-10-11-p3-five-negative-review.md)：36 条原文年份记录核验，负责人实际通过绑定五题；实库前提 42/42、待定 0，独立语义复核 5/42，其余 37 条未代签。
- [x] [原页正文与独立报表标题修复](docs/implementation/2026-10-11-p3-original-source-binding.md)：茅台两题实库绑定使公开绑定达 159/160；Intel 原始排版标题传给主表，12 新回归、33 定向通过。旧库 Intel 权威仍未刷新，生产收据不改签。
- [x] [PDF/HTML 原文交付与复合标签修复](docs/implementation/2026-10-11-p3-native-source-context.md)：三条绑定补齐，160/160；HTML 从核验原件回读实际格/块文本节点，复合标签按冻结关系完整拼接，43 定向与 2,964 单元通过；完整 202 实测来源 182/203、完整来源题 141/160、事实身份及数值 69/69，错误/降级 0。
- [x] [剩余 19 题引用与完整来源补齐](docs/implementation/2026-10-12-p3-complete-source-closure.md)：v4 全新生产 24/24、72,630/72,630 向量；160/160 绑定、203/203 来源组、160/160 完整正例、原缺口 19/19，69/69 事实和 11/11 计算精确；3,030 单元及 139 定向通过。Adobe 三题仅按实际独立审批更正指定叙述来源，原批准包/旧成绩保持；同来源口径检索增 18 个来源组、16 个完整题，退步 0。
- [x] [6 条不可比期间负例状态修复](docs/implementation/2026-10-12-p3-runtime-closure.md)：显式基期替代由指标期间类型与身份核验，6/6 返回 insufficient/period_incomparable 且数值 0；完整同一候选 42/42 负例预期状态匹配、无数值 42/42，旧 36/42 成绩保留。
- [x] [无原文表头概况候选修复](docs/implementation/2026-10-12-p3-runtime-closure.md)：同一文档范围按真实源格在融合前排除不可引用 intro，逐路保留诊断；原 3 题本轮全部 normal 且来源完整，整轮 202/202 执行错误 0、normal 202/degraded 0，203/203 来源组和 160/160 完整正例保持。
- [x] [原页引用上下文和第三版公开目标](docs/implementation/2026-10-11-p3-original-context.md)：摘要核对后回读真实 PDF 页和字形行，组合题检索明确披露子句；19 新回归、262 定向、14 独立向量审计及 2,940 单元通过。v3 新空库与独立角色已实测，完整重新摄入与 202 重测待执行。
- [x] [第三版公开完整生产与检索](docs/implementation/2026-10-11-p3-public-sourcefix.md)：24/24 新生产，59,205 复用向量独立审计及 8,637 真实生成，67,842/67,842 向量；剩余三题补齐，160/160 绑定，指定五题语义审批重新验证；42/42 负例前提、202/202 请求且错误/降级 0，来源 145/203、完整来源 108/160、事实身份及数值 69/69。原始结果保持；余下 HTML 原文空白及复合标签继续修复，不宣称来源全覆盖。

### P3-1 `chunk_fts` 全文索引

**状态（2026-10-05）：已完成并提交（`651b7ce`）。** ADR-0030 方案 A 落地：唯一 FTS 迁移（stored generated `tsvector` + GIN）、数字归一化函数、写入/查询路径接入。

- [x] 全文索引生成与数字 token 归一化方案：正文走 `public.jiebacfg`、数字走 `fts.ft_norm_numbers_v1`，查询侧双分支 `plainto_tsquery` AND 组合，`LEXICAL_RULE_VERSION` 钉版本（改规则 = 新版本 + golden）。
- [x] 迁移建立 `tsvector` / GIN 索引并接入写入与查询路径（`chunks.content_tsv`；`app/rag/lexical.py`）。
- [x] 验证：FTS 迁移六门全过（干净库 15/15、存量库 11,586 行真实副本 11/11、`alembic check` 零漂移、downgrade→re-upgrade、缺扩展阻断等）；中英文科目/千分位/日期分词由 golden 钉死；精确数值查询与 P2 事实层的分工由结构化探针优先路由承接。

依据：[迁移六门验证](docs/reviews/2026-10-05-p3-fts-migration-gates.md)、[ADR-0030](docs/adr/0030-p3-fts-environment-and-persistence.md)。

### 5. 本地 / CI 的中文分词环境

**已闭环（2026-10-05）**：带 `pg_jieba` 的 PG16 确定性镜像三源构建（源 commit + sha256 钉死），`fintrace/pg16-fts:20261005` 已推 ACR，compose 切 digest。依据：[镜像构建记录](docs/implementation/2026-10-05-p3-fts-image-build.md)。

### P3-2 `app/rag/` 完整管线

**状态（2026-10-05）：工程线步骤 1~8 全部交付（`651b7ce`），四轮复审 22 项缺陷修复（`8886601`）；P3 单测 373、集成 10 通过（[提交验证](docs/review/2026-10-05-p3-commit-validation.md)）。业务验收未开始。**

- [x] 全文检索通道与向量通道融合（RRF：每路 rank 保留、Top-100 first-stage、四路独立会话执行与故障隔离）。
- [x] `query_analysis` 确定性路由：结构化探针优先，能按口径查事实的请求直连 Facts/计算。
- [x] 表格行级独立检索通道、rerank 接入（同次 Top-10/Top-8 三层排名链）与 `EvidenceBundle` + `POST /retrieve`（四态充分性 × 三态健康 12 格、按实际评分路径的校准门，默认 `score_uncalibrated`）。
- [ ] 按路线图构建检索评测集并验证完整管线——**验收关键路径**。依据[词法 A/B 评测计划](docs/implementation/2026-10-05-p3-lexical-ab-plan.md)：独立评测库已有 schema 准备记录，先核验实际环境与冻结库存（按 ADR-0030 纪律禁止擅自迁移共享库）→ 完成 Phase A 契约（gold schema / evidence-match / quote-normalization / split / fingerprint guard / candidate ceiling）→ 200 条 Evidence Gold 标注 → ceiling gate → ts_rank vs BM25 配对 A/B（只换排序，分词/归一化/`@@` 过滤不变）→ 校准 → sealed holdout 一次揭榜。

依据：[ROADMAP P3](ROADMAP.md)、[P3 工作交接](docs/implementation/2026-10-05-p3-handoff.md)。

### 5.9 rerank 的生命周期与健康检查接线

- [x] `backend/app/main.py` 初始化 rerank；按 owner 关闭自己创建的客户端（2026-09-29 全量审查）。
- [x] `backend/app/health/checks.py` 增加 rerank 检查，区分配置校验与真实探活（2026-09-29 全量审查）。
- [x] 使用已有 `health.checks.rerank` 配置，补齐 README 健康表（2026-09-29 全量审查）。

过渡期真实自检入口已存在：`python scripts/dev.py rerank`。依据：[ADR-0020](docs/adr/0020-rerank-via-cloud-api.md)。

## P4 / P7：届时必须处理

### P4 尽调任务编排与恢复

文档上传、任务状态、表格查询、`/ingest-events/{job_id}` SSE 和摄取恢复已在 P1 交付。
P4 待实现的是尽调 `runs/run_steps/run_events`、单 worker lease、Plan/Cursor、预算账本与 run 恢复；
摄取任务恢复不替代尽调运行状态机，具体门见 [ROADMAP P4](ROADMAP.md#phase-4--langgraph-编排内核双层动态-dag)。

### 3. SSE / 长连接超时契约

现有摄取 SSE 已提供心跳、断连处理和事件重放；新增 P4 run SSE 时，继续配置 `http.request_timeout_skip_paths`，
验证断开、取消及普通请求超时保护。未来的 run SSE 仍需独立验收。
依据：[长连接契约记录](docs/reviews/2026-09-24-f07-long-connection-contract.md)。

### 4. 预算字段命名使用复数

P4 预算追踪使用 `prompt_tokens` / `completion_tokens` / `reasoning_tokens`；单数 `token` 会触发脱敏。此项为实现约束，不是现有代码缺陷。

### 2. 运行期动态配置热更新语义

**状态：2026-09-29 已完成。** 启动先初始化 DB、原子 refresh 后再创建依赖；运行期通过可注销
reload hook 更新日志与 LLM/embedding/rerank 客户端，访问日志与请求超时逐请求读取生效配置。

- [x] 为每个可覆盖键明确逐请求读取、reload hook 或需要重启的策略。
- [x] 接入日志与模型客户端更新，验证 app 所有的连接池在交错生命周期下仍会关闭。
- [x] 静态配置建立启动快照，运行时修改会被拒绝并提示重启；动态快照与实际行为同步。
- [x] 更新 ADR-0007：数据库覆盖读取失败保留上次有效覆盖，同时允许已验证的新文件动态值生效。

依据：[启动刷新顺序修复及限制](docs/reviews/2026-09-24-f02-config-refresh-dependency-order.md)。

## 长尾缺口、优化与维护

### 5.8 嵌套表宿主行与 rowspan 继承

**状态：2026-09-29 已修复。** 嵌套表进入时保存完整父表栈帧，退出后恢复 `_row`、rowspan
pending 状态与父表顺序；回归测试覆盖宿主行和多层嵌套。

2026-09-30 继续修复行尾及隐藏排版空列的 rowspan 继承和原文保真，见 [P1 验收](docs/reviews/2026-09-30-p1-code-acceptance.md)。

### 5.3 数值列范围的残留边界

按数值列确定 `data_col_range` 已修；纯年份表头仍会被 `numeric_column_counts()` 计为数值。随 A 股复测确认是否影响下游取列，再决定处理方式。

### O 系列优化遗留

- [ ] O-03 / O-04：单元格视图复用与按表分批落库，减少重复归一化及内存占用。
- [ ] O-05~O-10：其他重复计算，随相关模块修改时处理。
- [ ] O-12 / O-13 / O-14：重复文本向量化、批次规模与排序键；先验证供应商限制和向量一致性，并结合恢复语义决定。
- [ ] O-21~O-24：磁盘检查 TTL、日志脱敏复用、SSE 背压、配置读取路径等长尾项。
- [ ] O-26 / O-27：剩余夹具与检查脚本重复。
- [ ] O-17：连接池等待超时映射到结构化错误/503，涉及对外契约，需单独决策。
- [ ] 批量导入与 HNSW 建索引流程：先做包含建索引成本的完整对比，再决定是否优化。

历史实测与限制见：[优化修复记录 §4](docs/reviews/2026-09-21-p1-optimization-fixes.md)。这些不是当前阶段验收的替代项。

### 6. 工具链与依赖维护

- [ ] `scripts/` 与 `migrations/` 纳入 mypy 前补齐注解；当前类型检查范围仍是 `app` + `tests`。
- [ ] 明确 FastAPI / Starlette / httpx 测试客户端兼容方案，再调整依赖；告警过滤不等于完成迁移。

依据：[TestClient 依赖告警记录](docs/reviews/2026-09-24-f08-starlette-httpx-warning.md)。

### 7. 文档与代码注释同步

- [x] README “当前只完成 P0”、ROADMAP 旧进度表及代码注释已同步到实际实现。
- [x] 清理 `facts/query.py` 的“source_chunk_id 全 NULL”、`ingest/store.py` 的“blocks 未实现”以及 `chunking/__init__.py` 把 embedding 与 FTS 混写成均未实现的旧描述；FTS 仍作为 P3 独立开放项保留。
- [ ] 每次报告测试/覆盖率结果时重跑对应命令并落 Markdown 记录，不能沿用旧数字。

## 已关闭事项（保留编号与证据）

| 原编号 / 事项 | 当前结论 | 依据 |
|---|---|---|
| 1. DB 读取失败清空动态覆盖 | 已修，保留上次成功配置；正常空结果仍清空覆盖 | [F-01 修复](docs/reviews/2026-09-24-f01-dynamic-config-refresh-fix.md) |
| 2. 启动时依赖早于动态配置刷新 | 启动部分已修，运行期热更新仍见上文 | [F-02 修复](docs/reviews/2026-09-24-f02-config-refresh-dependency-order.md) |
| 5.3 数值列范围主问题 | 已按数值列取范围，裸年份边界仍保留 | `backend/app/ingest/models.py` |
| 5.4 摄取任务状态表 | 表与约束已实现，编排/SSE 不在此关闭范围内 | [ADR-0015](docs/adr/0015-ingest-job-state-table.md) |
| 5.5 other 表表头 | 已实现分层探测 | [ADR-0016](docs/adr/0016-other-table-header-path.md) |
| 5.6 单位继承 | 已实现；事实单位来源已改为显式字段 | [单位继承记录](docs/reviews/2026-09-22-unit-inherit-rule-decision.md)、[来源字段修复](docs/reviews/2026-09-23-p2-f03-f07-fixes.md) |
| P2-1 基础防线 / P2-4 表内合计行优先 | 已实现，跨表残留不在关闭范围内 | [P2-1](docs/reviews/2026-09-22-p2-1-a-class-conflicts.md)、[P2-4](docs/reviews/2026-09-22-p2-4-total-row-priority.md) |
| P2-2 事实查询 | 已实现；新事实关联 row chunk，历史回填待核实 | [查询记录](docs/reviews/2026-09-22-p2-2-query-facts.md)、[关联修复](docs/reviews/2026-09-24-f04-source-chunk-link-fix.md) |
| P2-3 同值重复分账 | 已实现 | [去重记录](docs/reviews/2026-09-22-p2-3-duplicate-accounting.md) |
| P2-5 中文日期解析 | 该子项已修，A 股完整抽取仍待验收 | [中文期间修复](docs/reviews/2026-09-24-f05-chinese-period-fix.md) |
| P3 前置分词探针 | 已完成；全文索引已于 2026-10-05 随 P3 工程线交付 | [探针记录](docs/reviews/2026-09-22-p3-jieba-probe.md) |
| 版面块落库、文本切片向量化 | 已实现，旧代码注释待同步 | `backend/app/ingest/store.py`、`backend/app/embed/store.py` |

---

## 开新任务前必读的坑（都实测踩过）

1. **质量门从 `backend/` 目录跑**；ruff 的 scripts 路径是 `../scripts`（从仓库根跑会丢
   `backend/pyproject.toml`，行宽 100→88、per-file-ignores 失配，实测 1160 误报）。
2. **新文件必须 LF**：`mixed-line-ending` 钩子拒 CRLF，写完先转行尾再 commit。
3. **这个环境里 heredoc / `python -c` 有时不执行**（无输出、断言通过的假象）——
   改文件用 Edit 工具，改完必须复核文件内容。
4. **表级 `comment=` 会造成 alembic 漂移**：既有表只有列注释。`server_default`
   也要与模型一致（模型用 Python 端 `default` 时，迁移别写 server_default）。
5. **迁移两个陷阱**：`alembic_version.version_num` 是 varchar(32)，revision id 超长
   会让整个 upgrade 事务回滚；列注释是 schema 契约，`alter_column(new_comment)`
   在仅注释变化时**不 emit 任何 SQL**，必须 `COMMENT ON COLUMN`。
6. **Facts Committer 同批次去重（已修）**：同指标同期间同口径可在候选里出现多次
   （aapl 的 `Net sales Products` 与 `Services` 都匹配 `net_sales`），
   只查库看不见还没插入的行，同一 executemany 会撞唯一索引整批回滚。
7. **月份正则必须词边界**：`Gross margin` 的 "mar" 会被判成三月（MSFT 财年 6 月底
   曾因此被填成 3 月 31）。
8. **期间列扩展到列组（已修）**：年份表头常在 `$` 列上方、数值在右边一列。
   且 VIE 明细表的模式判定必须用**扩展前**的表头列数。
9. **别名匹配要两侧词边界**：`current assets` 会在 `non-current assets` 里命中
   （AAPL 的 "Total assets" 曾因此被判成 "Total current assets"）。连字符算边界字符。
10. **TABLE block 与 table 对齐（已修）**：两者不是按数量 1:1；现在显式持久化
    `source_table_ordinal`，且文档内 ordinal 唯一。
11. **`backend/var/` 被 gitignore**：样本要 `python scripts/p1_fetch_samples.py` 先抓，
    探针输出落在那里、不入库。
12. **单元测试不碰外部服务**（`-m "not integration"`），集成测试 `-m integration`；
    库不可达时 `run_integration.py` 打印 SKIP + 原因并退出 0 —— **跳过不等于通过**。

## 明确不做（都实测否决过，别重复走）

- **不 push**（用户 2026-09-22 明确要求：可以 commit，不要 push）
- PDF lines/text 来源的行**不直接进 facts**：先过 P2 结构校验（TODO 5.7）
- 不给 `is_low_quality` 加"文本完整性"判据：健康 HTML 三大表本身就有 0.90 的
  标签独行率（jpm），阈值不存在
- 不用 `n_cols` 当判据："列数 > 15 视为切碎"是 2026-09-19 实测失败过的第一版启发式
- 不默认 `scale=1` / 不默认 `scope=consolidated` / 不默认 `currency`
- 不做"文档级默认单位"：会盖掉 256 张本有正确单位的表
- 不在没有稳态延迟数据时给 embedding 加并发：历史"734.6 s/批"本次未复现
  （实测 0.63~0.81 s/批），先测量再确权
- 不用裸词别名（`revenue` / `sales`）：BABA 的 `Revenue from third parties`
  会被误判成营业总收入。**词组而不是单词**（与 `app/ingest/quality.py` 的锚点同规则）
