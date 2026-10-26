# 上传财务口径修复与复验：两项缺陷已关闭

日期：2026-10-27。依据验收F-01／F-02及用户“修复”实施，代码提交见[汇总](summary.json)。完整app SHA与[工程阶段源码清单](implementation-summary.json)一致。旧失败验收及旧库不改写。

| 发现 | 最终修正 | 新隔离实例的同源业务复验 |
| --- | --- | --- |
| F-01：排除子公司的担保组合继承集团合并scope | 明确排除声明否决集团回退，连续表／页码／组合说明保持边界；新的正式主表标题或新话题可恢复；普通担保提及不触发。不将combined误标单一母公司，Committer策略不变 | 同一Chevron HTML的合并净利润12,485百万USD，源表152；担保组合114／115写入事实0条；40,967不再挡住主表值 |
| F-02：英文季度多层表头丢失起点 | 有效DEI财年末＋完整年度context证明公历年度，再按每列唯一年份／季度保留起止。缺日历、非公历、年份冲突或伪命名空间时进入缺口，不降级成年份 | 同一原表142的八季度收入与起止8/8一致；2025Q4为46,873百万USD，2025-10-01至2025-12-31；全年189,031保持为全年 |

本候选51项定向单元（含本次13项新增回归）、10项新隔离库检查全部通过，失败／错误／跳过各0。两组pytest各一条既有Starlette/httpx弃用告警。相同最终原件夹具在固定旧实现0e09701的三个模块上进程内重放，两个目标测试2/2失败，作为预期基线保留；不将它们算作当前候选失败。Ruff、格式、4个受影响模块mypy及代码提交完整门禁通过。完整单元门禁不另编造测试总数。

真实应用create_app生命周期与ASGI HTTP上传重放HTML／PDF共2份，主体自动识别2/2；Chevron写入131、Rubrik39，合计170，独立SELECT-only角色回查170/170源格金额一致。Rubrik既有三指标金额／期间／倍率／币种3/3一致。该同源回查不是独立官方第二来源，两个作业仍为no_data。

两项定向修复复验通过不等于全量财务准确性通过。作业仍保留15项提交缺口、40项冲突拒绝，抽取层另有940条缺口（462+478），不同层计数不可相加当成准确率分母；其他指标及维度尚未逐项金融复核。本批事实不合入Gold、画像或生产。新下载／模型调用／Gold增量各0，累计Gold仍74（36正／38负）。

新资源为fintrace_upload_facts_4c3782d79a51，业务writer/reader和app SHA见[应用汇总](application-summary.json)。处理摘要变更后使用新实例重放，没有将新代码塞入旧待恢复作业或静默修库；旧实例默认关闭。当前Windows/Python开发环境，不沿用旧工程账户身份声明。socket拦截只覆盖Python socket.connect，计数0不代表无数据库连接，libpq使用原生连接；不把此计数当作所有原生联网行为的证明。

[最终汇总](summary.json)、[两项财务只读检查](financial-checks.json)、[应用回执](application-results.json)、[完整源格回查](reader-results.json)、[51项单元JUnit](unit-tests.xml)、[10项真库JUnit](integration-tests.xml)、[旧候选两失败](baseline-tests.xml)、[基线复现入口](reproduce_baseline.py)、[新实例重放入口](run.py)。结果文件SHA清单见evidence-manifest.json。

工程测试使用仓库backend/.venv，定向文件为test_upload_facts_financial_regression.py、test_upload_issuer.py、test_fact_production_contracts.py、test_facts_source_snapshot.py；数据库检查为test_upload_facts_integration.py，须显式设置FINTRACE_UPLOAD_FACTS_RESOURCES指向本批私有resources.json。新实例重放从同一私有文件取连接，验证原件／名录摘要并沿用断点；结果冻结后拒绝覆盖不同回执。需要独立重做时创建新资源，不清空旧验收库。真实原件切片来自既有曝光开发来源，SHA记录于夹具，未新增金融Gold或正式未见样本。
