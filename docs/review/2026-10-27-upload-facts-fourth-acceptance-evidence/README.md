# 上传事实第四轮财务语义与缺口审查

日期：2026-10-27。结论：**本轮财务语义验收未通过**。F-01～F-05仍通过，但当前候选另有F-06／F-07指标错类和F-08核心科目漏提取。本轮只读取证，不修改产品代码、事实或旧验收记录。

对象为实现120a05f、复验ca48a8a的同一app摘要`c4f8b5244373344148329cb4fa9d370902960d582319e416fae34938cb9e46e6`及隔离库`fintrace_upload_facts_f57574387910`。SELECT-only角色重新读取200条活跃事实，与上轮冻结源格回执200/200一致；旧五项财务检查重新执行并与冻结结果一致。当前代码、依赖及配置无产品改动，复用上阶段306定向、11真库及完整实现提交门禁，不重复运行全量单元测试。

| 检查 | 本轮有效结果 |
| --- | --- |
| 活跃事实源标签／科目范围扫描 | Chevron 137、Rubrik 63，共200条；确认2条资产定期存款错类、11条销售及管理合并费用错类，不据此给其余事实计算整体准确率 |
| 当前缺口记录 | Chevron 475、Rubrik 463，合计938；其中抽取层928、提交层10，分类逐条保留，记录数不等于应产事实数 |
| 提交层10条记录 | 7条异值冲突诊断、3条缺scope；7条冲突记录覆盖16次候选拒绝，不能把记录数与事件数混用 |
| 原件核对 | 同一Chevron HTML与Rubrik PDF；PDF技能只读检查物理83／84／110页，Poppler渲染84／110页，未改PDF |
| 写入／付费／保护资源 | 新上传、事实写入、新下载、模型调用、Gold增量均0；第二来源仍no_data，Gold仍74（36正／38负），生产关闭 |

## F-06 · P1：资产定期存款被归入“吸收存款”

位置：[指标字典deposits](../../../backend/app/facts/metric_dict.py#L211)、[包含匹配](../../../backend/app/facts/metric_dict.py#L975)、[原格概念映射回退](../../../backend/app/facts/extractor.py#L522)。复现入口为run.py后执行analyze.py，真实输出`F06_misclassified: 2`；逐格证据见financial-findings.json的F06。

Chevron表156第6行位于Assets下，原文为Time deposits；概念为TimeDepositsAtCarryingValue。2025及2024年末各4百万USD，当前两条活跃事实却使用`deposits`，字典中文名为“吸收存款”。它表示公司持有的资产，不是公司吸收客户存款形成的负债；金额、主体及日期均正确不能补救指标方向错误。

包含匹配命中短别名deposits，而原格概念未提供对应的资产指标来纠正该匹配；同为资产负债表，所以报表类型门也不拒绝。两条均为exact，现有通用计算输入门不拒绝。建议保守拒收资产定期存款到负债存款指标的映射；若扩充资产指标须明确独立代码及概念，不混用，也不能仅凭公司非银行身份作特例。回归应保留真实资产行以及合法负债存款对照。

## F-07 · P1：销售及管理合并费用被标成单独管理费用

位置：[G&A指标定义](../../../backend/app/facts/metric_dict.py#L389)、[标签包含匹配](../../../backend/app/facts/metric_dict.py#L975)、[抽取标签与概念裁决](../../../backend/app/facts/extractor.py#L632)。相同复现入口输出`F07_misclassified: 11`。

Chevron主表152第12行三年及季度表142第11行八季度原文均为Selling, general and administrative expenses；三年合计分别为2025年5126、2024年4834、2023年4141百万USD，当前全部写成`general_and_administrative`（管理费用／General and administrative）。这是销售、一般及管理的合并科目，原文没有给出可拆出的纯管理费用。年度原格概念SellingGeneralAndAdministrativeExpense亦保留了销售限定。

作为对照，Rubrik主表84页将Sales and marketing与General and administrative分别列示；其2026年257029千USD是独立G&A。两种业务边界被同一代码掩盖，不能用源格值一致来认可。11条均为exact，通用输入门不拒绝。建议独立表达SG&A合并指标，或在未支持时进缺口；裸G&A、销售费用和SG&A不得依靠子串互相归类。不要从合并行猜拆分数。

## F-08 · P2：亏损／负权益标签和完整减值说明导致核心科目漏提取

位置：[净利润别名](../../../backend/app/facts/metric_dict.py#L501)、[营业利润别名](../../../backend/app/facts/metric_dict.py#L413)、[权益合计别名](../../../backend/app/facts/metric_dict.py#L244)、[PDF完整标签门](../../../backend/app/facts/pdf_guard.py#L122)。源行清单和实际缺口原因见financial-findings.json的F08。

| Rubrik原页／源行 | 完整原文与期间值（千USD） | 当前结果 |
| --- | --- | --- |
| 84页／105行24 | Net loss：FY2026 -348828、FY2025 -1154820、FY2024 -354158 | 不匹配net_income，三年缺失 |
| 84页／105行17 | Loss from operations：-345416、-1134032、-306506 | 不匹配operating_income，三年缺失 |
| 84页／105行22 | Loss before income taxes：-326473、-1148452、-327469 | 不匹配income_before_tax，三年缺失 |
| 83页／103行32 | Total stockholders' deficit：2026年末-519562、2025年末-553734 | 不匹配total_equity，两期缺失 |
| 83页／103行4 | Accounts receivable, net of allowances of $299 and $499：256773、177627 | 标签匹配到应收净额，但PDF完整标签门拒绝；两期缺失 |

本项选定5个真实源行、13个期间值，不表示全部漏提取清单。前四行是亏损／负权益的正常财务表述，负号应按原格保留；应收行明确为扣除准备后的净额，299／499属于标签中的准备说明，不能作为应收金额，也不能为了放行而删除任意限定词。[原页84](rbrk-page84.png)和[原页83](../2026-10-27-upload-facts-third-acceptance-evidence/rbrk-page83.png)已经核对。

用当前真实FactView执行计算，净利率返回“输入net_income缺失或存在歧义”，资产负债勾稽返回no_data，未产生错误派生数。这是可用性缺口；建议补齐有真实原件支持的亏损／负权益别名，并对完整净额标签作受限、可验证的准备说明处理，保留净亏损每股、准备金额、持续经营子项和不完整碎片的负向对照。

## 缺口及冲突分类

| 记录类别 | 条数 | 判断边界 |
| --- | --- | --- |
| 结构、期间或质量拒收 | 589 | 按已有原因分类，含other表、不完整期间和无金额行；不认定全部为正确拒收或应恢复 |
| 未匹配标签 | 277 | 包括表头及当前未支持科目，也包含F-08，待逐类审查 |
| PDF限定标签拒收 | 14 | 包含应收净额等可恢复项，也包含非流动子项等边界，不能整体放开 |
| 实体／交易子范围拒收 | 29 | 维持既有范围门，不能为提升写入量绕过 |
| 报表类型不符 | 18 | 含现金流变动与期末余额等区别，不能直接放开 |
| 合计优先淘汰组成行 | 1 | 保留已选择总计 |
| 提交层异值冲突记录 | 7 | 对应16次候选拒绝，当前拒绝合理，见下 |
| 提交层缺scope | 3 | 担保组合净利润1条；Rubrik附注other_current_assets及prepaid总计各1条。范围不明确时保持拒收，后者与主表值相同也不能替代范围证明 |

16次冲突：Chevron10次来自公允价值子集资产／负债（8）及商品合约应付子集（2）；Rubrik6次来自股份支付费用附注研发／管理组成项（各3年），[110页原件](rbrk-page110.png)明确标题Stock-Based Compensation Expense。当前主表先被保留，拒绝这些候选是合理的；它不证明在主表缺失时该子集候选也会被语义准入门拦截，后续应补相应负向防线，不能把冲突拒收直接当成抽取错误或放行理由。

扫描还发现需要口径限定的现有代码，例如Chevron的Operating expenses行与“total_operating_expenses”的汇总含义、Rubrik只列流动部分的deferred_revenue；本轮不擅自用其他行合计或改成新的确定值。这些属于后续指标口径审查，未认定其余187条事实全部通过财务语义验收。

## 证据与复跑

仓库根执行`backend/.venv/Scripts/python.exe -B docs/review/2026-10-27-upload-facts-fourth-acceptance-evidence/run.py`，再执行同目录analyze.py。仅使用既有受限reader，显式只读事务，核对原件开发曝光资格、SHA、app处理摘要及旧五项结果，冻结输出禁止用不同数据覆盖。

[逐事实及原始缺口](source-audit.json)、[语义发现和计算探针](financial-findings.json)、[938条分类](gap-classification.json)、[原表上下文](source-contexts.json)、[只读入口](run.py)、[分析入口](analyze.py)。源文件、证据及app摘要均见evidence-manifest.json。本轮完成扩大审查与缺口分类，F-06／F-07／F-08未修复；独立第二来源与上线端到端验收尚未推进。
