# 上传事实指标层级与流动性边界审查

日期：2026-10-27。结论：**本轮边界审查尚未关闭**。旧F-01～F-08仍通过；确认F-09费用组成项与合计代码边界不一致，F-10递延收入流动性契约未明确，另复现F-11组成项候选／来源权威度风险。本轮只读审查，未修改产品、事实或旧验收记录。

对象为实现18eac04及复验c444166的同一app摘要`1f9a88bbf1dd70e06a4923234a682dc52436bd8f14dbc3bd21efac28fd22fc64`、隔离库`fintrace_upload_facts_243f06af56f5`。当前200条源格回查与冻结回执完全一致，八项既有金融检查重新执行并与冻结结果一致。当前产品代码、配置和依赖未变，复用368定向／14真库和完整实现门禁，不重复全量单元或新建测试schema。

| 本轮检查 | 有效结果及边界 |
| --- | --- |
| 当前事实回查 | Chevron 124、Rubrik 76，共200；F-09涉及其中11条费用事实，F-10涉及2条流动递延收入，通用计算输入门均未拒绝，不据此推算整体准确率 |
| Chevron主表分项勾稽 | 2025／2024／2023三年8项成本费用之和分别等于169288／175286／171365百万USD；仅用于证明原表层级，不是建议替换的营业费用合计 |
| Rubrik合计正向对照 | 三年研发＋销售及营销＋管理费用分别等于1399730／1754828／789436千USD，与原表Total operating expenses一致 |
| 递延收入分层 | 两期现有事实仅等于流动部分；非流动部分另列且非0，数字本身未证错；通用代码没有机器可过滤的流动性层级 |
| 组成项候选 | 原表183／186／159仍生成16个口径字段齐全的子集候选，其中Rubrik股份支付附注6个被判statement；本批从这些表落下的活跃事实为0 |
| 已有派生指标用途 | 当前字典内置公式没有使用total_operating_expenses或deferred_revenue；未复现这两个代码造成既有派生计算错值 |

## F-09 · P1：经营费用组成项与“营业费用合计”共用代码

位置：[指标定义及别名](../../../backend/app/facts/metric_dict.py#L407)、[标签匹配](../../../backend/app/facts/metric_dict.py#L985)、[抽取裁决](../../../backend/app/facts/extractor.py#L632)。运行run.py后运行analyze.py，真实输出`active_expense_component_as_total_code: 11`。

Chevron主表152第11行及季度表142第10行均为Operating expenses。三年金额分别为28005／27464／24887百万USD，八季度为7389、7534、6674、6408及7622、6695、6614、6533百万USD；当前全部使用`total_operating_expenses`，字典名称为营业费用合计／Total operating expenses。

原表将Operating expenses与Purchased crude oil and products、Selling, general and administrative expenses、Exploration expenses、Depreciation, depletion and amortization等并列。它是费用组成项，不包含旁边的SG&A。年度原格概念OperatingCostsAndExpenses并没有为其证明“全部营业费用合计”。作为对照，Rubrik84页同一代码对应明确Total operating expenses，金额包括独立研发、销售及营销、管理三项。[Chevron原HTML主表文字](cvx-original-cost-statement.txt)及[source-contexts.json](source-contexts.json)保留证据。

这里确认的是统一代码的聚合边界不一致，不声称28005这个原文金额抄错。Chevron的169288为Total Costs and Other Deductions，包含采购成本、利息等，**不能直接拿它替换为total_operating_expenses，也不能自行删选若干项凑出所谓正确总额**。

建议：由原表行层级证明合计资格，明确并列组成项不能进入合计代码；不支持独立组成项代码时进缺口。不能只看是否含Total单词，也不能按公司名特判。保留Rubrik三年明确合计正向对照，并用原件季度和年度组成项作负向回归。实际下游风险是通用代码查询／后续同业用途被赋予不一致含义；本轮没有声称已算错现有内置比率。

## F-10 · P2：递延收入通用代码没有表达流动性分层

位置：[通用deferred_revenue定义](../../../backend/app/facts/metric_dict.py#L200)、[FactView字段](../../../backend/app/facts/query.py#L62)、[PDF完整标签门](../../../backend/app/facts/pdf_guard.py#L134)。复现输出`current_only_deferred_values: 2`。

| Rubrik期末 | 当前事实＝Current liabilities部分 | 原表另列Deferred revenue, noncurrent | 仅用于诊断的两部分之和（千USD） |
| --- | --- | --- | --- |
| 2026-01-31 | 1068754 | 776547 | 1845301 |
| 2025-01-31 | 777135 | 642370 | 1419505 |

原表103第17行位于Current liabilities小节，第19行另列非流动递延收入，[原页83](../2026-10-27-upload-facts-third-acceptance-evidence/rbrk-page83.png)已核对。前者裸标签为Deferred revenue而被接受，后者因noncurrent限定被PDF标签门拒绝。当前字段可见主体范围、期间、币种和源格，但没有流动性层级；唯一事实身份也没有该维度。

**当前两条数字确实等于流动部分，本轮不把它们报告成数值错误；字典也未明确声明该通用代码必须代表总额。** 已确认的契约缺口是：机器调用不能仅凭代码判断它代表总额还是流动分项，不得将它默认解释为全部合同负债并与其他公司比较。两部分之和只是审查勾稽，不是新事实、不是独立第二来源、也没有批准合计推导。

建议的保守方向：先明确通用代码的覆盖范围；总额、流动、非流动使用可独立查询且不撞身份的明确口径。不支持已知分项时先记录缺口，不能把noncurrent直接加入同一代码别名，不能让先到者代表全部。若后续需要合计派生，必须保留各输入事实及覆盖完整性证明。本轮未替业务决定是否新增分项代码／总额推导。

## F-11 · P2：组成项仍能生成完整候选，且股份支付附注被判主表

位置：[PDF标题截取](../../../backend/app/ingest/pdf_context.py#L189)、[表权威度](../../../backend/app/facts/authority.py#L29)、[候选排序](../../../backend/app/facts/authority.py#L119)、[Committer已有事实冲突分支](../../../backend/app/facts/committer.py#L418)。复现输出`subset_candidates_still_emitted: 16`，逐项来源、金额、期间及rank见boundary-findings.json的F11。

Chevron公允价值层次／金融工具附注表183／186生成10个资产、负债和商品合约应付子集候选，权威度unknown。Rubrik表159生成3个研发及3个管理费用候选，原页110明确为Stock-Based Compensation Expense，金额是已计入主表费用中的股份支付组成部分，[原页110](../2026-10-27-upload-facts-fourth-acceptance-evidence/rbrk-page110.png)。这6个候选却被判为statement，rank为(3,1,2)，与PDF主表同层；原表标题被截为consolidated statements of operations，丢失了附近正文的“included in”及股份支付限定。

当前从这三张表落下的活跃事实为0，16次冲突拒收正确。此处**没有复现或声称本轮又写入16条错误事实**。纯函数重放证明它们仍是口径字段齐全的候选；代码只在已有同身份事实或同批先到事实存在时进行冲突裁决，来源权威度也不等于费用／资产覆盖完整性。主表缺失时的实际写入行为仍需在授权修复后用新库负向测试确认，不能用本批冲突拒绝成绩替代该测试。

建议：正文中的报表名不能自动当独立主表标题；股份支付／公允价值／商品合约等已证实的组成项限定应进入源指标语义门，并保留到唯一写入口复查。仅降权不能证明无主表时安全；也不能整体拒绝所有附注，因为部分附注提供合法完整事实。修复应包含无主表场景及真实主表正向对照。

## 本轮边界及复跑

本轮重新回查932条缺口记录（922抽取层＋10提交层），并保持八项既有检查一致；未把全部未匹配标签认定为正确拒收。未修改产品代码、事实或缺口数据，新上传／新下载／模型调用／Gold增量均0。第二来源仍no_data，Gold仍74（36正／38负），生产关闭。此审查完成了剩余两项口径定位及相关组成项反例，尚未实施修复或推进第二来源／生产验收。

仓库根执行：`backend/.venv/Scripts/python.exe -B docs/review/2026-10-27-upload-facts-boundary-review-evidence/run.py`，再执行同目录analyze.py。读者角色为已登记SELECT-only账户，显式只读事务；原件开发曝光、SHA、app摘要、冻结200条回查及八项旧检查逐项校验，冻结输出不同即拒绝覆盖。探针Ruff按证据脚本规则通过（仅允许动态导入、断言及结果打印），格式通过。

[边界分析](boundary-findings.json)、[逐事实／原始缺口](source-audit.json)、[原表上下文](source-contexts.json)、[Chevron原HTML摘录](cvx-original-cost-statement.txt)、[只读入口](run.py)、[分析入口](analyze.py)。文件SHA及外部原页SHA见evidence-manifest.json，凭据仅在私有resources.json。
