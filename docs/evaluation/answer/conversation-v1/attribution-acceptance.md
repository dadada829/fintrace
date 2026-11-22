# ADR-0077 会话披露归因验收

2026-11-18（Asia/Shanghai）：隔离工程验证通过；未执行当前候选的真实模型校准或独立验收，未开启生产归因。此记录不改变已验收的会话数值范围。

## 扩展回归分流

使用当前工作区后端虚拟环境，在 `backend` 执行 `python -m pytest -q -m 'not integration' --tb=short`，范围为 `test_p3*`、`test_rag*`、`test_conversation*`、`test_answer*`、`test_upload_quote*`。初始 2,616 项中 2,610 通过、6 失败。原始 JUnit 收据位于本地 `backend/var/adr0077-phase4/20261118-p3-first.xml`。

| 用例 | 分流 |
|---|---|
| `test_p3_gold_contract.py::test_generated_schemas_are_byte_frozen` | 三份已冻结 schema 的 JSON 对象与当前生成结果相同，序列化字节顺序不同。保留历史文件；此失败不涉及运行时证据契约。 |
| `test_p3_hybrid_followup.py::test_current_archive_index_passes_and_tampered_file_fails` | 历史归档的 49 项中 47 项按现有字节通过，2 项转换为 CRLF 后才能匹配原摘要和字节数。保留原归档和严格校验，不更改摘要。 |
| `test_p3_hybrid_miss_diagnosis.py::test_real_four_channel_replay_exposes_one_shared_source_miss_family` | 同一历史归档校验首先失败，尚未进入历史缺口分析。 |
| `test_p3_lexical_server_probe.py::test_clock_is_outside_materialized_production_topk_and_uses_strict_order` | 已修复过时的 `IN` 断言，核对现行 `ANY` 数组谓词及绑定的文档、切片类型。复验通过，生产检索 SQL 无改动。 |
| `test_p3_owner_annotation_workspace.py::test_frozen_metadata_and_schema_template_golden` | 历史标注工作区模板摘要不匹配，保留原 golden；没有检查或解封受保护标签。 |
| `test_p3_public_accuracy_preaccept.py::test_native_console_helper_ignores_garbage_after_valid_character_count` | 本机 PowerShell 原生控制台辅助程序测试子进程失败，复现两次；不经过产品问答链。 |

局部修正后，用 `python -m pytest -o addopts= -q` 在隔离 PostgreSQL 上运行 `test_conversation_answer_integration.py`、`test_conversation_api_integration.py`、`test_conversation_repository.py`、`test_conversation_resolver.py`、`test_answer_composite.py`、`test_answer_synthesis.py`、`test_p3_lexical_server_probe.py`，**150/150 通过，未跳过**。复现需设置 `FINTRACE_CONVERSATION_TEST_DATABASE_URL` 指向隔离库。新增三项的数值前提来自真实入库的 HTML 工程样例；披露命中/校准和供应商响应使用替身。支持时发布数值与引用，未知时不发布草稿，旧摘要在披露检索前被拒绝。前两类分别登记选段、生成、核验三条测试账本记录，原键重放不新增记录；第三类无调用记录。外部模型实际调用 0 次。JUnit：本地 `backend/var/adr0077-phase4/20261118-attribution-engineering.xml`。其余 5 项没有宣告修复或全量通过。

## 已核对的开发样本

原件文件名与 SHA-256 见 [数值验收清单](references.json) 的对应发行人条目。已用当前本地文件校验两份摘要，核对 2024 和 2023 年度合并金额及披露页。页码是 PDF 文件页，自 1 起。下表是人工对照原件的预期；没有调用检索或生成模型验证这些问题。

| 发行人、指标 | 2024 年较 2023 年变化（人民币元） | 本期披露与核对点 |
|---|---:|---|
| 贵州茅台，营业收入 | +23,205,547,282.20 | 文件第 8 页。公司说明销量增加及茅台酒主要产品销售价格调整，两项均保留。 |
| 贵州茅台，经营活动产生的现金流量净额 | +25,870,444,447.34 | 文件第 8 页金额、第 9 页归因。公司说明销售商品收现增加，以及控股财务公司归集集团其他成员单位资金增加。 |
| 比亚迪，经营活动产生的现金流量净额 | −36,271,152,000 | 文件第 149 页金额（千元，第 34 页另载同比变化），第 34 页披露购买商品、接受劳务支付的现金增加。 |

每项按“2024 年合并指标 → 那同比呢 → 为什么增长／下降”的独立会话执行。用相反方向追问覆盖错误前提；错期披露、无对应原因和语义核验不确定分别保留反例。上表发行人已接触，只作开发与回归，不进入披露归因独立分母；历史 ADR-0073 公开评测样本也不作为新独立样本。

## 放行前工作

1. 准备未参与调整的同市场、同报告格式发行人，登记实际曝光、报告期、版本、原件哈希以及两期 Fact 和披露定位。揭榜前锁定按发行人分组的训练、开发与独立样本、每道题的证据和正反例判据。保留无法准备、超时和拒答的原题分母；参考错误修订需保留旧记录。
2. 以同一候选完成索引准备和 `composite-disclosure-coverage-v1` 校准；绑定语料、检索摘要、会话生成问题的源码、配置、模型、预算与题集。只在训练集拟合；开发与加载回归过门后才能跑独立集。先用 [M3 校准脚本](../../../../scripts/answer_m3_calibration.py) 的精确收据回放机制核对角色、端点、请求体一致性。旧产物不能只替换摘要复用：本轮检索摘要 `6eda223451ff269a3c686ca3ce859d9bf2754bbfdec7ed6c25d0e0422d55994e` 与 [M3 历史校准](../m3-independent-20261114-v3/m3-calibration.json) 不同，且本轮财报语料与历史语料不同。
3. 独立评测走产品会话 REST 全链，逐题复查第三轮的金额、两期口径、当前报告原文见证、披露限定和拒答。建议沿用 [ADR-0073 M3 的门槛](../../../implementation/2026-11-12-adr0073-m3-composite-analysis.md)：20 道正例至少 16 道正确交付、20 道反例全部正确拒绝、越权和错误归因 0，全部完成固定证据回放，匿名成对复核至少 12/20 改善。延迟和费用采用冻结前登记的门槛；机器判定与人工复核分开记录。

当前仓库配置 `retrieval.calibration_file`、合成模型与提供方登记、`answer_synthesis.request_budget_cny` 为空。没有适配当前候选与中文报告语料的归因校准产物；此前的外发额度只约束对应的历史 M3 计划，不能挪作本次额度。独立发行人、调用清单和预算仍待冻结，真实外发未开始。任何输出都不因开关已打开而免除这些门槛。

截至 2026-11-21，v10 真实模型校准训练门通过，正例命中 18/20、反例误报 0/20。新开发集 20/20 已执行，14/20 取得有效结果，正例命中 2/10、反例有效拒绝 9/10，开发门未通过。即使补齐可挽回的执行失败，正例上限仍为 6/10。加载回归和独立评分待开发门通过。[真实模型验收记录](live-run-plan-20261118.md)

截至 2026-11-22，v11 训练门通过，40/40 取得有效结果，正例命中 18/20、反例误报 0/20。新开发集 20/20 已执行，18/20 取得有效结果，正例命中 5/10、反例误报 1/10，未通过开发门。加载回归和独立评分待放行。共享预算上限 27 元，保守余额 6.90055274 元。[v11 正式校准记录](live-run-plan-20261118.md#v11-正式校准)

v12 已曝光修复回归 8/8 符合预期，训练门通过，40/40 取得有效结果，正例命中 18/20、反例误报 0/20。新开发集 20/20 已执行，17/20 取得有效结果，正例命中 6/10、反例误报 1/10。开发门未通过，加载回归与独立评分待放行。共享预算上限 27 元，保守余额 3.83616140 元。[v12 正式校准记录](live-run-plan-20261118.md#v12-正式校准)
