# 上传事实第三次验收：旧三项通过，新报告范围阻断

日期：2026-10-27。候选3eae687／实现6dcbac6，app SHA6fbdb92249c8076fc2338c281c941ec0501d1846f14a36ca4738227f5b6c965c与修复清单逐文件一致。本轮只验收，不改实现、不写数据库、不重传原件。

## 最终结论与范围

旧F-01/F-02/F-03仍通过；新增F-04（P1）阻断整体验收。F-05（P2）为日期可用性缺口，现有年份精度与计算拦截有效，不单独将其判成精确日期静默污染。

| 检查 | 有效结果 |
| --- | --- |
| 本轮旧缺陷回归 | 23/23通过，失败／错误／跳过各0，既有Starlette/httpx弃用告警1条 |
| 新库活跃事实及既有金融目标只读回查 | 源格170/170一致；合并净利润12485、担保组合0条保持；八季度收入与起止8/8、其他收益金额/源行/期间8/8保持 |
| Chevron当前131条事实的源上下文扫描 | 83条带inline context，其来源日期与事实日期0处不一致；5条明确实体子范围误标consolidated，均为exact精度且未被通用计算输入前置检查拦截 |
| Rubrik当前39条事实的原页日期核对 | 31条日期匹配，8条退化；8条均标year精度并被通用计算输入前置检查拦截 |

源码、数据和配置未变，复用上阶段149项定向检查、10项真库及完整实现提交门禁，不再次运行全量后端或创建测试schema。本轮无新上传、下载、模型调用或Gold增量；保护资源与旧快照不变，生产不启用。扫描维度和日期只是所述字段的核对，不得据此计算170条事实的全量财务准确率。

## F-04 · P1：实体子范围的XBRL上下文被丢失，仍借文档回退成为集团事实

位置：[inline上下文只提取日期](../../../backend/app/ingest/inline_xbrl.py#L113)、[表级scope回退](../../../backend/app/facts/extractor.py#L352)、[写入候选scope](../../../backend/app/facts/extractor.py#L729)。

复现命令：仓库根执行 `backend/.venv/Scripts/python.exe -B docs/review/2026-10-27-upload-facts-third-acceptance-evidence/run.py`。只使用本批SELECT-only角色，核对原件SHA及当前源码清单，读取已有作业快照与活跃事实。实际输出：`F04: 5条明确实体子范围被标consolidated，通用计算输入校验均未拦截`。退出0表示取证完成，业务结论以本报告和summary为准。

| 来源 | 被错误标成集团合并的活跃事实 | 原文／XBRL范围证据 |
| --- | --- | --- |
| Chevron表201 | income_before_tax：2025年8320、2024年13127、2023年15304，单位百万USD，均为consolidated/exact | 原文为所有权益法投资企业的100%汇总及Chevron持有份额，表头Affiliates／Chevron Share。context c-321/c-322/c-323明确包含EquityMethodInvestmentNonconsolidatedInvesteeOrGroupOfInvesteesMember和AffiliatesMember |
| Chevron表250 | 2025-07-18的long_term_debt=10.0、other_assets=2.6，单位十亿USD，均为consolidated/exact | Hess收购日资产负债公允价值分配，context c-851包含HessCorporationMember，源概念为BusinessCombinationRecognized...而非完整集团余额 |

2025年8320是权益法投资企业范围的税前利润；发行人合并利润表对应数为19743百万USD（相同原件的[主表原文](../2026-10-27-upload-facts-acceptance-evidence/financial-probe.json)）。Hess收购日的债务和其他资产也不代表Chevron整个集团在该日的余额。五条均可追到真实金额和正确日期，错误出在“这是谁、什么范围的数字”。源码目前保留context引用、日期、币种及概念，没有把明确的实体子范围维度带入scope裁决，普通标签仍可继承集团scope。

这5条的`generic_calculation_input_rejected=false`来自对当前真实FactView调用计算模块现有输入前置校验；它不等同于已经跑通所有派生指标或下游P3/P5资格。问题本身已在事实库中成立，不能因旧三项回归通过而放行。

建议把明确的实体子范围维度及业务合并资产负债语义纳入候选准入：非合并权益法投资企业、单个被收购企业及交易分配表不得借文档级scope成为集团事实；不能确定时进gaps，不改成母公司口径。不要一刀切拒绝所有维度，普通股份类别等维度可能合法；需按轴／成员／概念和报表上下文判断，保留集团主表正向对照。修复应覆盖上述三年及两条收购事实，并复验旧担保范围、季度期间及小节指标，不能仅加CIK或公司名特例。

## F-05 · P2：PDF明确月份未进入表格期间，八条退化为year精度

位置：[PDF期间标签与月份补齐](../../../backend/app/ingest/periods.py#L326)、[年份回退](../../../backend/app/ingest/periods.py#L355)、[计算精度门](../../../backend/app/facts/calculations.py#L59)。

Rubrik原件物理第83页明确为January 31, 2026／2025：[Poppler原页渲染](rbrk-page83.png)。资产总额2766536千USD等三项2026余额被存成2026-12-31；1422974千USD等三项2025余额被存成2025-12-31，合计6条。原页第87页为Year Ended January 31, 2026／2025／2024：[现金流量表原页](rbrk-page87.png)。替代抽取表112的折旧37115千USD被存成2025-01-01至2025-12-31（应2025-02-01至2026-01-31），28868千USD被存成2024-12-31且无起点（应2024-02-01至2025-01-31），另2条。

八条均为year精度，调用现有计算前置检查全部被拒绝，保护措施有效。因此本项记录为明确日期未提取导致的可用性缺口；现有“只知年份时年末占位并降精度”的契约未被伪装成exact。但原页的日期实际上完整，后续应从页级表头和几何列继承月份、对同页多抽取结果使用一致期间，再核对非公历财年的余额与全年起止，不能简单把year改成exact。

本轮通过PDF技能执行只读检查，使用系统Poppler渲染并查看83/87页；未创建或编辑PDF。原PDF与HTML摘要、逐事实字段和context XML见JSON。Rubrik39条日期的31/39只表示本次日期字段匹配比例，不是财务准确率。

## 证据

[汇总](summary.json)、[逐事实范围与日期取证](financial-probe.json)、[只读复现入口](run.py)、[23项回归JUnit](regressions.xml)。凭据仅在任务私有resources.json，脚本检查reader身份和INSERT=false。旧金融Gold仍74（36正／38负），没有批准同业画像或生产。F-04/F-05本轮未修复。
