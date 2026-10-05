# P3 第四轮四项修复

日期：2026-10-05。对应 [第四轮复审](2026-10-05-p3-re-review-4.md) 的 R4-01～R4-04。

结论：**四项已修复，P3 检查通过。** 原 12 个缺陷样例均不再复现，8 个正常对照通过；此前四组 12/15/14/16 个探针也均无回退。P3 单测 373 项、数据库集成 10 项通过。全量测试仍有一项既有 P2 审计输入哈希失败，不能称项目全量验收通过。

修改基于 HEAD `651b7ce93ce29bca1fd6505da476052fa5f992fe` 和当前未提交修复。[本轮输入基线](2026-10-05-p3-re-review-4-fixes-evidence/baseline.json) 保存开始时的工作树状态和文件哈希。本轮修改两个生产文件、三个测试文件，新增本记录及证据并更新索引；没有提交或推送。历史报告与探针判定条件保持原样。

## 逐项结果

| 编号 | 结论 / 关键改动 | 回归用例 |
|---|---|---|
| R4-01 | 已修复。先解析规则窗口，再按字段合并显式期末；期末一致时保留问句起点，并用合并结果推导比较基期。明确期间与部分显式期末互斥时澄清。保持时点指标的显式端点优先，也不从粗略 FY 年份补猜非公历财年起点。 | `test_r401_explicit_end_preserves_rule_start_and_comparison`、`test_r401_conflicting_partial_end_requires_clarification`、`test_r401_fiscal_end_does_not_guess_year_start`、时点覆盖对照及季度缺席装载用例 |
| R4-02 | 已修复。问句与表头共享月份范围识别和校验，支持 `1-3月`、`1至3月`、`1月至3月`。非法月份、多范围或季度身份互斥时澄清。完整日期不消费月份范围或过长日号的前缀，不能随后降级成全年。 | `test_r402_month_range_preserves_whole_window`、`test_r402_invalid_or_conflicting_month_ranges_are_ambiguous`、`test_r402_date_token_cannot_be_partially_consumed`、月份装载用例 |
| R4-03 | 已修复。保留列头日期的文字位置和顺序，只有明确区间连接或开始/结束标记才证明两端关系；逆序、独立日期、多候选不授予数值资格。正常中英文区间、重复期末及实际财年区间仍能匹配。 | `test_r403_unproven_date_relationship_has_no_answer_slot`、`test_r403_proven_header_range_retains_answer_slot`，并保留上一轮财年区间对照 |
| R4-04 | 已修复。已声明的期间类型优先于“截至”等截止措辞；收入保持发生额窗，资产保持时点。明确年度、半年和月份范围保留应有起点；显式时点类型在解析阶段生效，不残留发生额起点。 | `test_r404_until_does_not_change_duration_metric`、`test_r404_explicit_point_type_keeps_only_endpoint`、正确收入装载及错误季度表格拒绝用例 |

代码位置：[query_analysis.py](../../backend/app/rag/query_analysis.py)、[evaluation.py](../../backend/app/rag/evaluation.py)。回归位置：[期间解析](../../backend/tests/test_rag_query_analysis.py)、[结构化装载](../../backend/tests/test_rag_structured.py)、[表格充分性](../../backend/tests/test_rag_evaluation.py)。本轮净增 34 个收集用例，覆盖原失败样例、正常输入和相关显式约束边界。

修复后，Q4 加显式期末保留 10 月 1 日起点，只有全年事实时返回缺席，全年表格也不能获得季度答案槽。真实 `['2025']` 收入源格的期间门为 `selected=false`。`1-3月` 与 `1至3月` 读取正确一季度夹具值 40；`4-6月` 不再读 4 月 6 日，目标季度缺席时不赋值。“截至上半年收入”读取半年值 180。逆序、互斥及三个独立日期表头，以及年度/半年题的错误季度表头，均为 `insufficient / 0 slots`。

## 最终验证

| 检查 | 最终有效结果 | 证据 |
|---|---|---|
| 四项聚焦回归及对照 | 34 passed、200 deselected | [日志](2026-10-05-p3-re-review-4-fixes-evidence/regression-final.log) |
| 第四轮原探针 | 12/12 完成、0 复现；8/8 对照通过 | [JSON](2026-10-05-p3-re-review-4-fixes-evidence/probe-12-new-final.json) |
| 第三轮修复验收探针 | 12/12 完成、0 复现；4/4 对照通过 | [JSON](2026-10-05-p3-re-review-4-fixes-evidence/probe-12-old-final.json) |
| 第二轮旧探针 | 15/15 完成、0 复现；3/3 对照通过 | [JSON](2026-10-05-p3-re-review-4-fixes-evidence/probe-15-final.json) |
| 第一轮复审探针 | 14/14 完成、0 复现；2/2 对照通过 | [JSON](2026-10-05-p3-re-review-4-fixes-evidence/probe-14-final.json) |
| 原审查探针 | 16/16 完成、0 复现 | [JSON](2026-10-05-p3-re-review-4-fixes-evidence/probe-16-final.json) |
| P3 非集成测试 | 373 passed、10 deselected（前轮 339，净增 34） | [日志](2026-10-05-p3-re-review-4-fixes-evidence/p3-unit-final.log) |
| P3 数据库集成 | 10 passed | [日志](2026-10-05-p3-re-review-4-fixes-evidence/p3-integration-final.log) |
| 全量非集成测试 | 1997 passed、1 failed、105 deselected；132.80 秒 | [日志](2026-10-05-p3-re-review-4-fixes-evidence/full-unit-final.log) |
| Ruff lint / format | 全范围通过；320 files already formatted | [lint](2026-10-05-p3-re-review-4-fixes-evidence/ruff-final.log)、[format](2026-10-05-p3-re-review-4-fixes-evidence/ruff-format-final.log) |
| mypy | 218 source files，无错误 | [日志](2026-10-05-p3-re-review-4-fixes-evidence/mypy-final.log) |
| 文件保护 | 917 个既有文件完成哈希复核，仅预期两个生产文件、三个测试文件及审查索引改变；历史证据、P2 输入和审计文件保持原样 | [JSON](2026-10-05-p3-re-review-4-fixes-evidence/integrity.json) |

各 pytest 命令有一条既有 Starlette/httpx 弃用告警，mypy 有既有未注解函数提示。

## P2 哈希失败的含义

哈希是文件内容的指纹，哪怕只改变一个字或换行，指纹也会变化。当前失败是 [P2 v5 测试](../../backend/tests/test_p2_core_gold_v5.py#L100) 发现：评测数据使用记录 `docs/evaluation/p2-consumption-v1.json` 的当前字节内容，与 `docs/reviews/p2-core-labels-v5/audit.json` 保存的输入版本不一致。

审计记录期望 SHA-256 为 `687481ae…`，实际为 `7dbb8123…`，与前几轮失败相同。本轮文件哈希复核证明这些 P2 文件没有被修改；完整指纹见 [单独核验](2026-10-05-p3-re-review-4-fixes-evidence/p2-hash-check.json)。

这项失败说明旧评测输入的版本追溯检查未通过，不直接证明财务数值或 P3 算法错误。记录是否因合法追加登记、格式变化或绑定错误而不同，需要另行追溯；本轮没有以替换期望哈希或回滚使用记录的方式消除测试失败，也没有重建 P2 审计包。

## 复跑与验证边界

项目根目录复跑：

```powershell
backend/.venv/Scripts/python.exe scripts/p3_re_review_4_probe.py
backend/.venv/Scripts/python.exe scripts/p3_re_review_3_fix_probe.py
backend/.venv/Scripts/python.exe scripts/p3_re_review_2_probe.py
backend/.venv/Scripts/python.exe scripts/p3_re_review_probe.py
backend/.venv/Scripts/python.exe scripts/p3_code_review_probe.py
```

`backend/` 下复跑：

```powershell
& .venv/Scripts/python.exe -m pytest tests/test_rag_query_analysis.py tests/test_rag_structured.py tests/test_rag_evaluation.py -o addopts='' -q -k r40
$p3Files = @(rg --files tests -g 'test_rag*.py' -g 'test_p3*.py')
& .venv/Scripts/python.exe -m pytest @p3Files -o addopts='' -q -m 'not integration'
& .venv/Scripts/python.exe -m pytest tests/test_rag_vector_integration.py tests/test_p3_step5_integration.py tests/test_p3_hydration_integration.py tests/test_p3_chunk_fts_migration_integration.py tests/test_p3_blocks_anchor_migration_integration.py -o addopts='' -q -m integration
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m 'not integration'
& .venv/Scripts/python.exe -m ruff check app tests migrations ../scripts
& .venv/Scripts/python.exe -m ruff format --check app tests migrations ../scripts
& .venv/Scripts/python.exe -m mypy app tests
```

真实源格探针采用只读事务；集成测试使用隔离测试结构，共享开发库未迁移。表格充分性探针沿用固定测试校准，事实查询替身逐维过滤；不将夹具值当作真实业务答案。没有执行付费模型调用、gold/holdout、Recall/MRR 或生产评分校准。P3 代码回归通过不替代业务验收。
