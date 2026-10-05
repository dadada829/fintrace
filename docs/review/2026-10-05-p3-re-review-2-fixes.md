# P3 第二轮复审五项问题修复

日期：2026-10-05。对应 [第二轮复审](2026-10-05-p3-re-review-2.md) 的 RR-01～RR-05。

结论：**五项均已修复，缺陷探针全部不再复现，P3 范围检查通过。** 全量单测仍有一个既有 P2 哈希绑定失败，不能据此宣布项目全量验收通过。

修改基于 HEAD `651b7ce93ce29bca1fd6505da476052fa5f992fe` 及用户已有的 R-01～R-07 工作树修改。本轮只修改三个生产文件和三个测试文件，另新增本记录、证据并更新索引；没有提交或推送。

## 逐项修复

| 编号 | 结论与关键改动 | 回归测试 |
|---|---|---|
| RR-01 / P1 | 问句、表头共享季度识别，支持 `2024年Q2`、`2024Q2`；`FY2024 Q2` 优先识别季度，避免全年默认吞掉子年度。缺季度序号或半年方向时标记期间歧义，结构化入口先澄清、不查事实；表格答案格也拒绝模糊期间。 | `test_rr01_adjacent_quarter_notation`、`test_rr01_quarter_loader_returns_quarter_rate` 验证三种写法及正确环比 `0.5`；`test_bare_quarter_word_requires_clarification`、`test_rr01_ambiguous_period_never_queries_facts` 验证澄清；`test_rr01_rr03_invalid_annual_identity` 拦截 `2024Q1` 回答全年。 |
| RR-02 / P1 | 单个 `Year Ended` 日期只证明期末，保留未知起点，不再按周年猜 52/53 周财年。完整起止请求因起点无法确认而拒绝；仅约束期末仍能匹配。明确公历年末年度列保留 1 月 1 日起点。 | `test_rr02_week_based_fiscal_start_is_unknown`；真实库探针复核 `Year Ended / Jan 25, 2026`，错误起点不被接受，期末对照通过。 |
| RR-03 / P1 | 日期解析保留非法日期状态。非法年在先日期与英文日期均不能跳过后再按年份授予数值资格，即使同一列头还含有效日期或季度也拒绝。 | `test_rr01_rr03_invalid_annual_identity` 覆盖 `2024年2月30日`、`2024-13-31` 及混合列头。 |
| RR-04 / P2 | 空字符串、空白单位均视为缺失。非正倍率拒绝数值资格，保留明确缺口和引文；上下文证据清除非法倍率，避免 `EvidenceItem` 构造异常。 | `test_rr04_invalid_caliber_retains_citation` 覆盖两个空单位及 `0/-1` 倍率；`test_rr04_invalid_scale_with_identity_gap_does_not_crash` 验证已有身份缺口时仍安全保留上下文。 |
| RR-05 / P2 | 完整自然月发生额的同比基期按上一年同月月末对齐，2025 年完整二月对应 2024 年 2 月 29 日。装载与可比性判断共享规则；时点、非完整月份仍按周年日期。 | `test_rr05_inverse_leap_month_loading` 验证实际筛选、计算得到 `0.25`；`test_rr05_anniversary_semantics_preserved` 验证时点和部分月份对照。 |

测试位置：[期间解析](../../backend/tests/test_rag_query_analysis.py)、[表格证据评价](../../backend/tests/test_rag_evaluation.py)、[结构化装载与计算](../../backend/tests/test_rag_structured.py)。本轮新增 22 个收集用例，并将此前“裸季度按全年”的错误预期替换为澄清回归。

财年起点采用保守处理：本轮没有从上下文推导实际 52/53 周起点，也没有宣称完整财年窗口已可作答。缺少起点证据时返回缺口是预期行为。

## 最终验证结果

| 范围 | 最终结果 | 证据 |
|---|---|---|
| 本轮聚焦回归（含对照） | 23 passed、149 deselected | [日志](2026-10-05-p3-re-review-2-fixes-evidence/regression-after.log) |
| 本轮缺陷探针 | 15/15 完成、0 复现；3/3 对照通过 | [JSON](2026-10-05-p3-re-review-2-fixes-evidence/probe-15.json) |
| 前轮复审探针 | 14/14 完成、0 复现；2/2 对照通过 | [JSON](2026-10-05-p3-re-review-2-fixes-evidence/probe-14.json) |
| 原审查探针 | 16/16 完成、0 复现 | [JSON](2026-10-05-p3-re-review-2-fixes-evidence/probe-16.json) |
| P3 单测（同前轮收集范围） | 311 passed、10 deselected（前轮 289，净增 22） | [日志](2026-10-05-p3-re-review-2-fixes-evidence/p3-unit.log) |
| secrets 单测（单独统计） | 14 passed | [日志](2026-10-05-p3-re-review-2-fixes-evidence/secrets.log) |
| P3 真库集成 | 10 passed | [日志](2026-10-05-p3-re-review-2-fixes-evidence/p3-integration.log) |
| 全量非集成单测 | 1935 passed、1 failed、105 deselected | [日志](2026-10-05-p3-re-review-2-fixes-evidence/full-unit.log) |
| Ruff lint / format | 全范围通过；317 files already formatted | [lint](2026-10-05-p3-re-review-2-fixes-evidence/ruff.log)、[format](2026-10-05-p3-re-review-2-fixes-evidence/ruff-format.log) |
| mypy | 218 source files，无错误 | [日志](2026-10-05-p3-re-review-2-fixes-evidence/mypy.log) |
| 输入文件完整性 | 校验 791 个既有文件，仅预期六个代码/测试文件变化；历史报告和探针保持原样 | [校验](2026-10-05-p3-re-review-2-fixes-evidence/integrity.json) |

全量唯一失败为 `tests/test_p2_core_gold_v5.py:100::test_v5_snapshot_hashes_and_input_byte_bindings_are_complete`：`docs/evaluation/p2-consumption-v1.json` 的输入字节哈希与既有审计绑定不符，与此前复审相同。本轮未修改 P2 产物或审计记录。pytest 各命令均有一条既有 Starlette/httpx 弃用告警；mypy 仍有既有未注解函数提示。

共享开发库没有执行迁移；集成测试使用隔离测试结构。本轮没有调用付费模型，也没有执行 gold/holdout、评分校准或 Recall/MRR 业务验收。表格充分性回归使用固定测试校准，不代表真实评分校准已完成。

## 复跑入口

项目根目录：

```powershell
backend/.venv/Scripts/python.exe scripts/p3_re_review_2_probe.py
backend/.venv/Scripts/python.exe scripts/p3_re_review_probe.py
backend/.venv/Scripts/python.exe scripts/p3_code_review_probe.py
```

`backend/` 下：

```powershell
$p3Files = @(rg --files tests -g 'test_rag*.py' -g 'test_p3*.py')
& .venv/Scripts/python.exe -m pytest @p3Files -o addopts='' -q -m 'not integration'
& .venv/Scripts/python.exe -m pytest tests/test_secrets.py -o addopts='' -q
& .venv/Scripts/python.exe -m pytest tests/test_rag_vector_integration.py tests/test_p3_step5_integration.py tests/test_p3_hydration_integration.py tests/test_p3_chunk_fts_migration_integration.py tests/test_p3_blocks_anchor_migration_integration.py -o addopts='' -q -m integration
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m 'not integration'
& .venv/Scripts/python.exe -m ruff check app tests migrations ../scripts
& .venv/Scripts/python.exe -m ruff format --check app tests migrations ../scripts
& .venv/Scripts/python.exe -m mypy app tests
```
