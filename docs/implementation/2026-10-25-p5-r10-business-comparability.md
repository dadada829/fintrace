# P5 R10：四案业务／成本映射与来源后继

- 日期：2026-10-25（Asia/Shanghai）。承接[交接 A](2026-10-25-p2-p5-handoff.md)及[固定候选研究](2026-10-24-p5-r10-peer-admission-research.md)。
- 产品代码基线：`6197615`；接续 Git 基线：`fde38f3`。本轮只新增来源证据、完整原件诊断及待拍板政策，不修改产品源码、数据库、旧快照或 P3 冻结语料。
- 状态：CrowdStrike 完整原件、Okta／CrowdStrike 准确期间来源及四案业务／成本映射已交付；原生事实输入、业务画像签收、规模政策和 R10 总任务仍开放。

## 精确结果

以下取自本轮实际生成及离线重放的 [summary.json](../review/2026-10-25-p5-r10-comparability-evidence/summary.json)，验证结果见 [validation.json](../review/2026-10-25-p5-r10-comparability-evidence/validation.json)。

| 范围 | 最终有效结果 |
| --- | --- |
| 完整来源 | 复核固定四案的 4 份 PDF；新增 CrowdStrike 1 份完整年报，136 页、698,480 字节，SHA-256 `277cc25bddb88726a26ffc6672f8b7209ab996d502b40c4685d1627863edef8b` |
| 结构化后继 | 新取得 2 份 SEC companyfacts 快照及 2 份 submissions 元数据；Okta／CrowdStrike 共 2 个准确年度及 6 个主表金额匹配 |
| 期间与可得性 | 两案均为 2025-02-01～2026-01-31，365 天；10-K 均于 2026-03-05 申报；本批 CrowdStrike PDF 另绑定 2026-05-05 的 ARS，均早于固定截止 2026-10-18 |
| 来源映射 | 14 项助手来源判断、25 个相关原文页；4 案当前年度主表 12 个源格、三年度共 12 条收入减成本等于毛利算式通过 |
| 三案完整原流程 | SentinelOne 215 表、Okta 245 表、CrowdStrike 153 表，共 613 表；解析告警 0，目标三指标准确年度候选 0、完整主表候选 0 |
| 验证 | 16 项通过，失败／错误／跳过均 0；当前 3 份活动 Python 文件 Ruff 及格式检查通过 |
| 曝光后继 | 有原件摘要 59 文件／48 家族；仅网页曝光家族 0，合计仍为 48 家族。API 为多期间快照，只使用固定申报；主体级曝光依赖保留 |
| 业务与执行边界 | 新事实 0、同业准入 0、新增 Gold 0、累计开发 Gold 69；数据库写入 0、模型发送 0、保护主体重叠 0；未改金融政策、未启用生产 |

开发曝光中新增的 3 个文件是 CrowdStrike 年报及两份 companyfacts；两份 submissions 和 Okta 目录属于入口／申报元数据，不虚增年报正文文件数。CrowdStrike 从已有网页曝光转为有完整原件，新增来源家族为 0。没有读取未见年报正文。

## 新来源与来源资格边界

[sources.json](../review/2026-10-25-p5-r10-comparability-evidence/sources.json)冻结完整原件；[structured-sources.json](../review/2026-10-25-p5-r10-comparability-evidence/structured-sources.json)冻结 SEC API 字节。发行人 CrowdStrike 下载仍返回 403，本批改从合法的 [SEC ARS 附件](https://www.sec.gov/Archives/edgar/data/1535527/000110465926055613/tm263825d2_ars.pdf)取得全文；完整失败记录保留在 [acquisition.json](../review/2026-10-25-p5-r10-comparability-evidence/acquisition.json)，13 次获取中成功 6、失败 7，没有替换固定名单。

SEC 官方 [API 说明](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)限定 companyfacts 为标准分类、整个申报主体的事实集合。脚本只选指定 CIK、明确 10-K 申报号、USD、准确起止及截止前申报日期，并拒绝同一概念冲突；不使用 `frame`、`fy` 或最新记录猜日期。API 是本轮下载的可变汇总快照，不能当作截止日当天的 API 字节；其其他申报和较新记录没有用于补值。

[structured-periods.json](../review/2026-10-25-p5-r10-comparability-evidence/structured-periods.json)保留全部选中事实、概念与申报号。两份 PDF 均不能冒称原始 10-K 申报字节：Okta 是发行人代理材料／年报合册；CrowdStrike 是后续 ARS，和 10-K **申报号不同**。这只是同一发行人、同一年度披露的数值确认，不是独立经济来源或独立官方交叉校验，也没有证明 PDF 与 10-K 逐字相同。

CrowdStrike API 收入标签为 `RevenueFromContractWithCustomerIncludingAssessedTax`，Okta 为 `...ExcludingAssessedTax`；两案成本均为 `CostOfGoodsAndServicesSold`。本轮保留原标签并核对原表金额，**没有**将这些概念自动归一为产品事实，也没有认定两案税项口径已可比。API 缺少原实例上下文 ID，后续运行输入仍须符合既有来源、概念及原生事实门。

## 四案业务与成本映射

完整命题、短锚点、逐页文本摘要及原件摘要见 [source-mapping.json](../review/2026-10-25-p5-r10-comparability-evidence/source-mapping.json)。以下均为助手来源核对；原文匹配和算式测试不替代业务复核。

| 候选 | 产品及收入确认 | 成本分类与影响边界 | PDF 页码／印刷页码 |
| --- | --- | --- | --- |
| Rubrik | RSC 完全托管及混合部署按期确认；混合 RSC 是云端／本地软件共同履约，不能简单当成独立许可。传统期限许可仍含提前确认收入，重大权利行使／失效也改变确认时点 | 支持、托管、内部软件／无形资产摊销、设备、运费和专业服务。订阅内部缺完整许可／SaaS／重大权利及成本拆分，暂缓共同 SaaS 画像 | 68～69、72、84、89～91，印刷页同 PDF 页 |
| SentinelOne | Singularity 安全订阅、附加模块与支持；固定对价通常按期，可变对价也含用量及开票权利安排 | 云、服务／支持人员及股份薪酬、软件／无形资产摊销、库存相关成本、设施／IT 分摊；缺当年服务与库存影响的独立量化。附注约 0.7 百万美元库存核销属于 FY2024，不能挪作 FY2026 调整 | 71～72／69～70、87／85、93～94／91～92、117／115 |
| Okta | Okta／Auth0 身份平台的服务安排，客户不能取得软件；订阅含支持并按期确认，专业服务随交付确认 | 订阅托管、产品安全及支持、技术摊销与分摊；专业服务的交付人员、外部服务和分摊。共享安全支出等按人数分摊；身份业务与其他安全平台仍待映射复核 | 135～136／48～49、153／66、158～160／71～73 |
| CrowdStrike | Falcon 覆盖端点、云、身份和数据等；客户不能取得云平台软件，订阅按期确认，事件响应／取证等专业服务独立 | 订阅含数据中心、支持／运营人员、股份薪酬、软件、设备折旧、技术摊销及分摊；专业服务含人员／咨询。研发云支出属于研发费用，不应一并搬入收入成本 | 65～66／63～64、85／83、89／87、94～95／92～93 |

四案都是合并 GAAP 并不足以证明业务可比。不同 CIK 也不能替代最终控制和经济集团复核。本轮没有生成 `ReportingProfile` 收据或白名单项。

## 组合影响诊断

下表由 [financial-source-cells.json](../review/2026-10-25-p5-r10-comparability-evidence/financial-source-cells.json)的主表金额以 Fraction 精确计算，Decimal28 重放；显示保留六位小数，不参与判断。仅解释组合差异，不作为调参目标、调整后事实或准入阈值。

| 候选 | 其他／服务收入占比 | 其他／服务成本占比 | 订阅毛利率 | 其他／服务毛利率 | 合并减订阅毛利率（百分点） |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rubrik（其他） | 3.970852% | 12.271410% | 81.823238% | 38.512169% | -1.719819 |
| Okta（专业服务及其他） | 2.192532% | 12.556732% | 79.754816% | -29.687500% | -2.399557 |
| CrowdStrike（专业服务） | 5.139687% | 16.655113% | 77.744019% | 17.915107% | -3.075019 |

SentinelOne 主表没有相同分类的收入／成本拆分，因此留缺，不默认其全部收入或成本都是纯订阅。Rubrik 第 72 页披露约 **70.2 百万美元**重大权利相关非经常性收入，约相当于其本期合并收入 **5.333572%**；该比例继承原文近似精度。缺少配套成本，未计算扣除此项后的毛利率，也不把这一金额等同于全部提前确认许可收入。

## 原生输入缺口及下一步

三份完整原件均实际经过当前 `parse_document → extract_facts`，不调用 Committer、不写事实或新快照。关键主表及新增披露已渲染核对；613 张解析表不能当成 613 张合格主表。

| 案例 | 真实原流程输出 | 后继处理范围 |
| --- | --- | --- |
| SentinelOne | 主表线框视图金额仍在，但裸 `Revenue` 标签未匹配；成本／毛利行的金额列未归属到期间。另一文字视图质量不合格 | 先保留真实原页失败用例，核对标签语义及同列几何归属；不得硬填期间或将相邻年度错配 |
| Okta | 主表文字网格存在空白行、年份及标签碎裂，触发数字密度／源词防护，目标候选 0 | 先验证原文坐标能否恢复可核验的表视图；不降低既有质量门或把低质量表当合格事实 |
| CrowdStrike | 主表也只有低质量文字视图，含标题／成本标签碎裂，目标候选 0 | 与 Okta 分别保留原页回归和拒收边界；不能只因为金额来源核对成功就人工构造运行事实 |

详细源表、源行与拒绝原因在 `native-s.json`、`native-okta.json`、`native-crwd.json`。首次探针把来源等级枚举误写为 `primary_statement`，会漏计非零主表候选；首次源码／输出在 `attempt001/` 原样保留。后继改为真实 `statement` 枚举，增加开始／结束绑定及版本记录，并对三份完整原件全部重跑，最终结果仍为 0。

业务／成本原则及三套规模备选已形成 [ADR-0063](../adr/0063-p5-r10-business-cost-and-size-policy-proposal.md)，状态**提议／待拍板**。推荐的十倍绝对收入带只是后继开发候选，未运行方案择优、未写入画像；最少 peers 和 IQR 参数保持未选。采纳后才可冻结政策并取得适用画像复核。来源及事实齐全都不自动构成同业合格。

## 验证与续做入口

```powershell
# 纯离线：重算原件/原文/金额/API/曝光后继，校验已完成原流程的来源与代码绑定
backend/.venv/Scripts/python.exe -B docs/review/2026-10-25-p5-r10-comparability-evidence/verify.py --check

# 证据防护与申报筛选的 16 项定向回归
backend/.venv/Scripts/python.exe -m pytest docs/review/2026-10-25-p5-r10-comparability-evidence/test_evidence.py -q --override-ini addopts=''
```

完整解析的显式测量入口见[证据 README](../review/2026-10-25-p5-r10-comparability-evidence/README.md)。本轮复用 Rubrik 已入库三事实／只读快照结果，没有重跑该批写入或无关全量测试；未调用工程身份启动器。未测试专用数据库当前健康状况，不以本轮离线通过代替数据库验收。

本轮未更改并行 TODO／ROADMAP，也未勾销 P2～P5 总任务。下一步承接三案局部原页抽取修复、政策采纳及独立画像／集团复核；既有 R09 反类、R07/R08、R12、P3/P4 联调与 M4/M5 仍按交接边界开放。
