# ADR-0069 B2：递延收入三口径首批

当前状态（2026-11-05）：**B2 整体验收关闭（用户确认），接续 B4**。本页及 B2.2/B2.3 保留已交付范围和真实证据；原规划中未覆盖的合同资产/负债、递延税资产/负债不补记为已实施或验证通过，后续能力扩展单列。以下为 B2.1 当时的实施快照。

状态：**B2.1 登记范围的独立泛化与写入专项通过，下一项 B2.2 短期投资/可交易证券口径分层**。见[同候选汇总](2026-10-31-other-b2-evidence/summary.json)。B1 历史结果见[完成记录](2026-10-31-other-table-b1-completion.md)。本批范围为 `deferred_revenue_total/current/noncurrent`；投资、借款、合同及递延税余额仍须逐批实现和验收，整个 B2 尚未关闭。

## 语义与实现

先冻结[范围及退出条件](2026-10-31-other-b2-evidence/scope.json)，限定 HTML/iXBRL 中集团期末的递延/未赚收入，使用六个已登记 FASB us-gaap 概念：`DeferredRevenue`、`ContractWithCustomerLiability` 两组各自的总额、Current、Noncurrent。标准概念和可见行名、直接引言、context、单位及金额共同判定，不把所有合同负债自动当递延收入，不启用历史未分层 `deferred_revenue`。分类标签参考 [FASB taxonomy implementation guide](https://xbrl.fasb.org/impdocs/Rev2_TIG/Revenue.htm)；该指南解释 taxonomy 结构，不作为独立会计审计意见。

`note_maturities.py` 处理明确总额、流动/非流动或短/长期行，以及有直接递延收入主题证明的 Total/期末余额。当前列与标准概念不得互换；剩余履约义务、产品/服务组成、并购负债、期初、本期增减、已确认收入、税项及递延佣金保持拒绝，维度不因包含 Total 而放行。

附注期末行省略流动分类时，须由同原件集团主表的原始分类、同期间/币种/完整金额及标准绑定佐证。主表与无形资产原总额证明共用 `primary_balance_proven`；持久回查从原网格、绑定和 context 重建，不依赖 cell_concepts 缓存。Committer 先完整复查附注原格，再将实际证明的口径交给共享语义门；候选改名不能获得口径资格。来源权威仍为 `rule/html_table/note`，不提升为官方 XBRL。

## 样本和当前实测

开发原件为 MSFT、Cisco、Adobe。初始 13 个应恢复格全部被旧 B1 候选拒绝；新准入恢复后，Salesforce 独立检查为 0/2，原失败保持为正例并在补主表分类证明前转开发。NetApp 独立检查随后为 0/6，直接引言句式修复前再次转开发。见[第一次角色转换](2026-10-31-other-b2-evidence/role-transition.json)、[第二次角色转换](2026-10-31-other-b2-evidence/second-role-transition.json)；修复后两家公司不再计入独立分母。开发回归合计 21/21 正例、41/41 反例。

| 独立指标 | 正例正确 | 独立发行主体 |
| --- | ---: | --- |
| 递延收入合计 | 9/9 | Dell、Juniper、F5 |
| 流动递延收入 | 4/4 | Dell、Juniper |
| 非流动递延收入 | 4/4 | Dell、Juniper |
| 合计 | 17/17 | 各指标均覆盖至少 2 家 |

独立反例 39/39 拒绝。Autodesk、Intuit、PureStorage 没有本批合格集团正例，其原件和适用反例保留，不能充作正例覆盖。NetApp 第二个 Total 带 ReportedMember，仍按冻结维度边界拒绝。所有独立来源在阅标/测量前登记，新增原件来自完整原生公开申报档案，保存下载摘要；未取得官方 SHA，不宣称官方密码学身份比对。搜索发现阶段的曝光也已登记；均为本批调参之外的公开研究来源，**不是正式未见集**，正式留出集未使用。

## 工程验收与复现

最终候选 `1ff5ec43900eab467237d6e0eeaf6ab4ddd5a5f3ffa82a6e5269723c492f59ba`：**2807/2807 非集成测试、3/3 集成测试通过，失败 0、错误 0、跳过 0**；Ruff/格式检查 6 文件、mypy 4 产品模块通过。非集成由 2561 项附注/快照/消费回归（含新增 84 项三口径回归）与 246 项共享事实路径组成；原 FastAPI/httpx 弃用警告保留。见[冻结记录](2026-10-31-other-b2-evidence/freeze.json)与[原始源码冻结收据](2026-10-31-other-b2-evidence/source-freeze.json)，251 个 Python 源文件在忽略的 private 目录保留，摘要与实际运行一致。

独立空库 `fintrace_pdf_8d60cae48022`：**11/11 完整原件真实 HTTP 摄取、48/48 持久正例、135/135 反例通过**，源格、资格与最终活跃值一致。原件包含全部 B2 参考格及 MSFT A/B1 原持久对照，重复上传不改变业务数据，受限只读身份核实通过。共 1276 表、277598 格、1233 条事实记录，其中 1233 条活跃；模型调用、向量写入均为 0。格数、唯一事实数与修复净增分别统计。见[持久逐格结果](2026-10-31-other-b2-evidence/database/reference-cells.json)及[完整摄取与重放](2026-10-31-other-b2-evidence/database/result.json)。

C4 本候选 3 项集成测试覆盖原 A17 的 13 个共享写入、冲突与恢复场景；另有[4 个三口径源格伪造场景](2026-10-31-other-b2-evidence/source-guards.json)，流动改总额、非流动改流动、总额改非流动和流动改旧字段均在去重/冲突前进入来源缺口，写入/替换/重复/冲突均为 0。逐例事务回滚，前后事实及缺口计数一致。

同一 MSFT 开发原件的旧新库只读对照：原 92 条活跃事实的身份、值、权威和源格完整保留，新库为 94 条，新增 FY2024/FY2025 两个递延收入合计身份，未删除主表或人工制造缺口。这是开发原件的真实补缺佐证，**不满足独立新样本的 WF-2 收益资格**；该项仍开放。见[原件补缺对照](2026-10-31-other-b2-evidence/development-gain.json)及[只读复现入口](2026-10-31-other-b2-evidence/development_gain_probe.py)。

资格复跑：`scripts/other_table_registered_probe.py`，按本证据目录六个角色批次的 `final-result.json` 核对；[完整抽取与权威排序预检](2026-10-31-other-b2-evidence/preflight.py)不能代替真库。持久验证沿用 `scripts/other_table_generalization_database.py`，C4 使用显式登记数据库的随机 schema，输入仍为原 A17 共享事务对照；本批另用[三口径写入防线探针](2026-10-31-other-b2-evidence/source_guard_probe.py)验证跨口径伪造和旧字段拒绝。所有输出保留版本，新重放不得覆盖旧结果。

快照仍为 facts-source-v3 / inline-source-v3，生产器为 upload-facts-v2 加应用摘要。模型/向量关闭。自然补缺价值、C5 真实消费、WR/F-03、生产启用及整个 B2/B/C 的退出均单独记录；未 commit/push。
