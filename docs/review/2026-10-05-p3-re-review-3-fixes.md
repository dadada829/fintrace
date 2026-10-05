# P3 第三轮复审六项修复

日期：2026-10-05。对应 [第三轮复审](2026-10-05-p3-re-review-3.md) 的 RRR-01～RRR-06。

结论：**六项已修复，P3 检查通过。** 本轮 12 个缺陷样例均不再复现，4 个对照通过；此前 15/14/16 个探针也均无回退。全量测试仍存在一个既有 P2 哈希绑定失败，项目全量验收尚未通过。

修改基于 HEAD `651b7ce93ce29bca1fd6505da476052fa5f992fe` 及已有未提交修复。本轮修改四个生产文件、三个测试文件，新增修复验收探针、本记录和证据，更新审查索引；未提交或推送。

## 逐项结果

| 编号 | 结论 / 关键改动 | 回归测试 |
|---|---|---|
| RRR-01 | 已修复。只有显式起点时，将它与规则解析的期末合并，再从最终窗口推导比较基期。无法确定期末时澄清、不查询事实。期末由年份补全时保留 `year` 精度。 | `test_rrr01_explicit_start_merges_rule_end_before_comparison`、`test_rrr01_start_without_resolvable_end_requires_clarification`、`test_rrr01_rrr03_loading_preserves_period` |
| RRR-02 | 已修复。明确日期区间读取两个端点；严格校验日历日期，非法日号不再钳制。逆序自然语言区间及无法确定关系的多个日期进入澄清；非法日期不会查询被改写后的事实。 | `test_rrr02_full_range_preserves_both_dates`、`test_rrr02_invalid_dates_are_ambiguous`、`test_rrr02_invalid_query_never_loads_clamped_date`、装载回归 |
| RRR-03 | 已修复。问句与表头共享月份窗识别，区分累计季度与独立季度，支持 H1/H2。多种互斥子年度身份不猜测，也不退化成年份匹配。 | `test_rrr03_cumulative_and_half_year_windows`、`test_rrr03_rrr04_wrong_windows_cannot_take_annual_slot`、`test_rrr03_supported_cumulative_headers_keep_correct_window`、装载回归 |
| RRR-04 | 已修复。年份列头只接受同年 1 月 1 日至 12 月 31 日的完整窗口。`PeriodWindow` 拒绝逆序起止，API 解析转换为受控参数错误。真实 `['2025']` 源格已拒绝两年窗口。 | `test_rrr04_api_rejects_reversed_explicit_window`、表头窗口回归、真实源格修复探针 |
| RRR-05 | 已修复。完整日期区间证明实际窗口，FY 季号不能按公历季度覆盖它；公历标签与日期互斥时拒绝数值资格。重复日期去重，完整日期识别排除“1-3月”这种月份范围，保留原有支持。 | `test_rrr05_exact_fiscal_range_wins_over_quarter_inference`、`test_rrr05_calendar_labels_must_agree_with_exact_dates`、`test_rrr05_month_range_is_not_a_full_date` |
| RRR-06 | 已修复。诊断路径同时下推 `period_end`、`period_start`、`period_type`，只装载请求窗口和类型的辅助事实。 | `test_rrr06_diagnostic_only_loads_requested_window_and_type` |

测试位置：[期间解析](../../backend/tests/test_rag_query_analysis.py)、[结构化装载](../../backend/tests/test_rag_structured.py)、[表格证据判断](../../backend/tests/test_rag_evaluation.py)。本轮净增 28 个收集用例，覆盖六项失败样例以及正确窗口、精度、查询过滤和月份区间对照。

修复后的装载探针中，显式起点、日期区间、累计前三季度和 H1 均取得正确窗口事实值 180；非法日期返回 `ambiguous_identity` 且不查询事实。诊断样例只保留下半年值 50，不再带入全年值 120。表格错误窗口均无答案槽，明确的实际财年区间对照仍可匹配。

## 最终验证

| 检查 | 最终有效结果 | 证据 |
|---|---|---|
| 六项聚焦回归（含对照） | 28 passed、172 deselected | [日志](2026-10-05-p3-re-review-3-fixes-evidence/regression-final.log) |
| 第三轮修复探针 | 12/12 完成、0 复现；4/4 对照通过 | [JSON](2026-10-05-p3-re-review-3-fixes-evidence/probe-12-final.json) |
| 第二轮旧探针 | 15/15 完成、0 复现；3/3 对照通过 | [JSON](2026-10-05-p3-re-review-3-fixes-evidence/probe-15-final.json) |
| 第一轮复审探针 | 14/14 完成、0 复现；2/2 对照通过 | [JSON](2026-10-05-p3-re-review-3-fixes-evidence/probe-14-final.json) |
| 原审查探针 | 16/16 完成、0 复现 | [JSON](2026-10-05-p3-re-review-3-fixes-evidence/probe-16-final.json) |
| P3 非集成测试（同前轮范围） | 339 passed、10 deselected（前轮 311，净增 28） | [日志](2026-10-05-p3-re-review-3-fixes-evidence/p3-unit-final.log) |
| P3 数据库集成 | 10 passed | [日志](2026-10-05-p3-re-review-3-fixes-evidence/p3-integration-final.log) |
| secrets 单测（单独统计） | 14 passed | [日志](2026-10-05-p3-re-review-3-fixes-evidence/secrets.log) |
| 全量非集成测试 | 1963 passed、1 failed、105 deselected | [日志](2026-10-05-p3-re-review-3-fixes-evidence/full-unit-final.log) |
| Ruff lint / format | 全范围通过；319 files already formatted | [lint](2026-10-05-p3-re-review-3-fixes-evidence/ruff-final.log)、[format](2026-10-05-p3-re-review-3-fixes-evidence/ruff-format-final.log) |
| mypy | 218 source files，无错误 | [日志](2026-10-05-p3-re-review-3-fixes-evidence/mypy-final.log) |
| 文件保护 | 校验 833 个既有文件，仅预期七个代码/测试文件及审查索引改变；历史记录与探针保持原样 | [校验](2026-10-05-p3-re-review-3-fixes-evidence/integrity.json) |

全量唯一失败仍为 `tests/test_p2_core_gold_v5.py:100::test_v5_snapshot_hashes_and_input_byte_bindings_are_complete`，对应 `docs/evaluation/p2-consumption-v1.json` 的既有输入字节哈希绑定。本轮未修改该 P2 产物或审计记录。各 pytest 命令有一条既有 Starlette/httpx 弃用告警，mypy 有既有未注解函数提示。

## 探针入口与验证边界

历史第三轮探针保持原样。它的逆序窗样例原本继续进入选格；修复后该输入会在期间构造阶段被拒绝。因此新增 [修复验收入口](../../scripts/p3_re_review_3_fix_probe.py)，复用原问句、事实夹具、真实源格读取及表格样例，并单独核对逆序请求的实际 API 受控拒绝。其余缺陷判定条件保持相同，没有将拒绝伪装成合法期间。

项目根目录复跑：

```powershell
backend/.venv/Scripts/python.exe scripts/p3_re_review_3_fix_probe.py
backend/.venv/Scripts/python.exe scripts/p3_re_review_2_probe.py
backend/.venv/Scripts/python.exe scripts/p3_re_review_probe.py
backend/.venv/Scripts/python.exe scripts/p3_code_review_probe.py
```

`backend/` 下复跑：

```powershell
$p3Files = @(rg --files tests -g 'test_rag*.py' -g 'test_p3*.py')
& .venv/Scripts/python.exe -m pytest @p3Files -o addopts='' -q -m 'not integration'
& .venv/Scripts/python.exe -m pytest tests/test_rag_vector_integration.py tests/test_p3_step5_integration.py tests/test_p3_hydration_integration.py tests/test_p3_chunk_fts_migration_integration.py tests/test_p3_blocks_anchor_migration_integration.py -o addopts='' -q -m integration
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m 'not integration'
& .venv/Scripts/python.exe -m ruff check app tests migrations ../scripts
& .venv/Scripts/python.exe -m ruff format --check app tests migrations ../scripts
& .venv/Scripts/python.exe -m mypy app tests
```

真实源格读取采用只读事务，集成测试使用隔离测试结构；共享开发库没有迁移。表格充分性探针使用固定测试校准，事实夹具按文档、主体、指标、期间、口径和币种逐维过滤。本轮没有执行付费模型调用、gold/holdout、Recall/MRR 或业务评分校准，不将这些代码检查计作业务验收。
