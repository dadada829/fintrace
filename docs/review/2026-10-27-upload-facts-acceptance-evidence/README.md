# 上传自动事实生产验收：财务正确性未通过

日期：2026-10-27。审查候选 `53969e9`；app SHA 与阶段 2/3 一致。本轮不修改实现，不修库、不重跑原件写入，不迁移或扫描保护库。

## 验收结论

自动作业工程检查通过，财务语义验收不通过。F-01 是阻断问题；F-02 是已定位的期间完整性缺口。不能把上一阶段 134 条写入／源格一致解释为财务准确性通过，也不因复用旧抽取器而豁免新自动路径的业务验收。

| 验收范围 | 本轮实跑／复用 | 结果 |
| --- | --- | --- |
| 主体识别、确认输入和快照定向单元 | 本轮实跑 38 项 | 38 通过，失败／错误／跳过各 0 |
| 真库上传、待确认后续跑、并行去重、回滚重试、版本漂移、币种缺口、API 事件、指定历史补产、向量失败独立性、废弃作业恢复 | 本轮新临时 schema 实跑 10 项 | 10 通过，失败／错误／跳过各 0；仅本批独立 DB，测试后清理各自临时 schema |
| 真实 HTML/PDF 上传 2/2、写入134、只读源格回查134、Rubrik旧三指标3/3 | 复用未变化候选的阶段3证据 | 仅证明接线与同源回查；不是财务准确性结果 |
| 固定 Chevron HTML 与当前库内事实的两个财务断言 | 本轮原文／SELECT-only 实查 | 0/2 通过；定向复现，不是全库抽样准确率 |

两组 pytest 各有一条现有 Starlette/httpx 弃用告警。未再次运行全量后端测试；完整提交门禁复用上一实现阶段，候选 app 摘要未变。旧实例默认关闭；没有新下载、模型调用、Gold 增量或生产启用。

## F-01 · P1：债务担保组合表冒充集团合并净利润

位置：[scope 回退](../../../backend/app/facts/extractor.py#L267)（关键回退 L315）、[同批冲突先到先得](../../../backend/app/facts/committer.py#L352)、[自动入口](../../../backend/app/facts/production.py#L481)。

可复现：仓库根目录执行 `backend/.venv/Scripts/python.exe -B docs/review/2026-10-27-upload-facts-acceptance-evidence/financial_probe.py`；连接只从任务私有 resources.json 取受限 reader，不读取默认库。真实输出：`net_income 40967 duration 2025-01-01 consolidated 114 None`。源表 ordinal114 前文明确说明 Chevron Corporation 与 CUSA 的 Obligor Group 各自排除其合并子公司，并在 combined basis 上列示。这不是发行人完整合并集团。

库内该值的结束日 2025-12-31，倍率1000000，币种USD，scope却是consolidated。原件正式 Consolidated Statement of Income 的 `us-gaap:ProfitLoss`、context `c-1`（CIK0000093410，2025-01-01至2025-12-31，无维度成员）为12,485百万美元。这个候选被当作与40,967冲突而拒绝，真实作业回执保留了拒绝记录。归母净利润12,299是另一指标，不能拿它替代净利润来比较。

影响：上传正确绑定了公司，但仍把另一个报告范围的数字变成可读取事实；溯源金额校验无法发现，先到先得进一步保留错值。建议给明确排除子公司／担保组合／非集团范围建立否决边界，无法确定范围的候选进入gaps，防止文档级合并回退穿过该边界；同批选择须尊重明确合并主表及语义口径，不能仅按出现先后定值。修复时把本原件作为回归，同时核对正常合并主表、母公司、VIE和担保组合隔离，避免把所有附注统一当母公司。

## F-02 · P2：季度数据丢失明确期间起点

位置：[期间识别](../../../backend/app/ingest/periods.py#L296)、[候选期间赋值](../../../backend/app/facts/extractor.py#L664)、[完整性判定](../../../backend/app/facts/models.py#L187)。

同一探针真实输出：`total_revenue 46873 duration None consolidated 142 None`。源文标题为 Quarterly Results Unaudited，表头为2025/2024年下的4th Q、3rd Q、2nd Q、1st Q。46,873是2025第四季度收入；库内却没有2025-10-01起点，只有2025-12-31结束日，精度为year_only，不能作为明确季度口径使用。本轮没有证据证明读侧已经把它误当全年，故不作该延伸结论。

建议识别并保留多层英文季度表头的起止日期；无法确定时记录缺口，而不是输出丢失季度身份的完整duration事实。以同一原件中的全年189,031与第四季度46,873分别验证，两者不可混用。

## 证据与复现范围

[财务只读探针](financial_probe.py)、[原文与源格](financial-probe.json)、[验收汇总](summary.json)、[38项单元JUnit](unit-tests.xml)、[10项真库JUnit](integration-tests.xml)。原件SHA、应用SHA及reader身份均在JSON；无需下载新来源。私有资源、原件及连接仍留任务目录，不入Git。探针退出0表示取证完成；业务是否合格以financial_checks及本报告判断，当前两项均false。

单元命令：`backend/.venv/Scripts/python.exe -B -m pytest backend/tests/test_upload_issuer.py backend/tests/test_fact_production_contracts.py backend/tests/test_facts_source_snapshot.py -q -o addopts=`。真库命令：显式设置 `FINTRACE_UPLOAD_FACTS_RESOURCES` 为本批私有resources.json，再运行 `backend/.venv/Scripts/python.exe -B -m pytest backend/tests/test_upload_facts_integration.py -q -m integration -o addopts=`。真库测试创建并删除自己生成的独立schema，勿将环境变量指向冻结库。

此次仅验收、归档并同步阶段状态；问题未修复，不更新金融Gold、不批准画像或生产。需要另行进入修复阶段。
