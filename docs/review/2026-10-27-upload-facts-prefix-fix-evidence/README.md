# F-03小节前缀指标串类修复与复验：三项已知缺陷闭环

日期：2026-10-27。用户授权修复F-03；实现提交及最终app SHA见[汇总](summary.json)，与[工程阶段源码清单](implementation-summary.json)逐文件一致。旧F-01／F-02／F-03的失败证据及旧库保留，本次不修写冻结事实。

| 验收项 | 最终结果 |
| --- | --- |
| F-03八季度other_income的金额、源行、期间、币种和倍率 | 8/8一致，均为原表142第6行Other income (loss)；2025Q4为423百万USD，2025Q2负值-89保持 |
| 旧F-01 | 合并净利润12485百万USD正确来自主表152；排除子公司的担保组合114／115写入0条事实 |
| 旧F-02 | 八季度收入与完整起止日期8/8保持一致；2025Q4收入46873为2025-10-01至2025-12-31 |
| 真实HTML／PDF上传及回查 | 自动主体识别2/2，Chevron写入131、Rubrik39，合计170；SELECT-only角色源格回查170/170一致，Rubrik既有三指标3/3一致 |
| 定向工程检查 | 149通过，失败／错误／跳过各0；其中新增10项，旧两项13回归仍通过。7个整份真实报表用例未纳入该定向命令，由完整提交门禁覆盖 |
| 真库及质量门 | 10项新隔离库检查通过，失败／错误／跳过各0；Ruff、格式、受影响mypy和完整实现提交门禁通过 |

修正只收紧小节补全：裸标签及原格XBRL优先级保持，规范化后的完整补全标签必须与已登记别名精确一致，不能借小节中的other_income子串把销售或权益法收益变成其他收益。合法Current assets＋Total（含脚注）、中文流动资产＋合计、跨行归母科目保持。Committer裁决及身份、币种、单位、期间和版本策略不变，无法确认的行进gaps。

原件八季度修复前均可复现串类；before-tests.xml含8项季度失败和新增中文合计对照的既有失败（总9失败／1通过），不将全部9项归为F-03。首次完整门禁还发现一个旧合计优先测试要求先生成分部候选后淘汰；该测试的正确合计金额断言完整保留，缺口断言改为在匹配阶段逐行拒绝Products／Services。它更明确地验证早拒绝行为，未修改产品实现迎合旧诊断路径。首次失败与原74项检查证据保存在任务私有attempt001文件；最终有效数字以149项及10项为准，不拼接不同源码候选的成绩。

本次关闭已报告F-01/F-02/F-03，未证明170条事实的全部财务语义或生产资格。仍有13项提交缺口、24项冲突拒绝，抽取层另有942条缺口（464+478）；不同层计数不可相加当作准确率分母。第二来源仍no_data；170条回查是同源可追溯，不是独立官方第二来源。缺口增加是原先未经确认的销售／权益法收益不再生成错误候选，不靠增加写入量验收。

资源为新独立库fintrace_upload_facts_98a061cd53e3，writer／reader见应用摘要，凭据仅在私有resources.json。旧实例默认关闭，旧失败库不改写，金融Gold累计仍74（36正／38负），没有新下载、模型调用或Gold增量，没有同业画像或生产批准。Python socket连接拦截仅覆盖Python层，计数0不代表没有libpq原生数据库连接，不当作全部原生联网行为的证明。

[最终汇总](summary.json)、[三项缺陷财务回查](financial-checks.json)、[应用回执](application-results.json)、[170条源格](reader-results.json)、[149项单元JUnit](unit-tests.xml)、[10项真库JUnit](integration-tests.xml)、[修复前失败](before-tests.xml)、[原件重放入口](run.py)、[原始应用层摘要](application-summary.json)。文件SHA见evidence-manifest.json；应用层摘要沿用旧两项复验入口的状态名，F-03及整体本轮状态以最终汇总和财务回查为准。

定向命令：backend/.venv/Scripts/python.exe -B -m pytest backend/tests/test_upload_facts_financial_regression.py backend/tests/test_facts_extractor.py backend/tests/test_facts_sse_xbrl.py backend/tests/test_upload_issuer.py backend/tests/test_fact_production_contracts.py backend/tests/test_facts_source_snapshot.py -k 'not TestRealFilingInvariants' -q -o addopts=。真库设置FINTRACE_UPLOAD_FACTS_RESOURCES指向本批resources.json再运行test_upload_facts_integration.py。两个pytest各有一条现有Starlette/httpx弃用告警。

原件重放须从仓库根执行run.py，沿用已登记断点并校验原件／名录摘要；冻结结果不允许被不同回执覆盖。独立重做应另建资源，不清空旧验收库。上述证据只用于该开发候选，不计入冻结P2/P5成绩或正式未见资格。
