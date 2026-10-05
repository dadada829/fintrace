# P3 修复复审 7 项问题修复记录（R-01~R-07）

修复日期：2026-10-05（Asia/Shanghai）。复审输入：[2026-10-05 P3 修复复审](2026-10-05-p3-re-review.md)
（基线提交 `651b7ce`，确认 7 项问题：5 P1 + 2 P2，补充探针 14/14 复现、"暂不通过"）。
本记录为该复审的修复交付：每项都有"失败样例直接变来的"回归测试。

## 最终验证结果（修复后复跑）

| 检查 | 结果 | 与复审基线对比 |
|---|---|---|
| 复审补充探针（`scripts/p3_re_review_probe.py`） | **14/14 完成、0 复现**；正常对照 **2/2 通过** | 14/14 复现 → 0 |
| 原审查 16 项探针（`scripts/p3_code_review_probe.py`） | **16/16 完成、0 复现**（无回退） | 持平 |
| P3 单元测试 | **303 passed、0 failed**（含 secrets 门；复审基线 267） | +36 条新回归 |
| P3 真库集成测试 | **10 passed、0 failed**（隔离 schema/事务回滚，不动共享库） | 持平 |
| 全量单元测试 | **1913 passed、1 failed**（复审基线 1891 过 1 败） | 唯一失败仍是既有 P2 v5 金标准字节绑定，不归 P3 |
| Ruff lint / format | 全范围通过（316 个文件） | 通过 |
| mypy | 218 个源码文件无类型错误 | 通过 |

**未关闭项（照实说明）**：共享开发库仍未应用 P3 迁移（与复审时同状态，未迁共享库）；
200 条 gold/holdout/评分校准/Recall-MRR 业务验收未执行；entity/scope 表格行身份映射与
fact/table 同身份冲突分组按既定 NOTES 边界仍未实现；全量唯一失败为 P2 v5 金标准
`docs/evaluation/p2-consumption-v1.json` 字节绑定（审查与复审两次记录在案，未代修）。

## 逐项修复明细

| ID | 结论 | 关键改动 | 回归测试（失败样例变用例） |
|---|---|---|---|
| R-01 | 已修复 | `_cell_matches_requested_period` 改为核对**完整期间身份**：列头可解析出起止时起点也必须与请求一致（年度列头起期 1-1 被 Q4/H2 的 10-1/7-1 拦下）；新增 `_header_period`：年月范围（"1-3月"）、季度词、半年词、完整日期区间、单日期+年度语义（起期按财年前一日推定，与 `query_analysis.shift_year` 同一把尺子） | `test_rag_evaluation.py::TestTableIdentityGate::test_annual_header_rejects_q4_request` / `test_annual_header_rejects_h2_request` / `test_single_date_header_cannot_confirm_start` |
| R-02 | 已修复 | 列头日期解析覆盖英文月份名（"Jan 25, 2026" / "September 30, 2025"）；新增"形似日期却解析不出"检测（日在前数字日期、有月份名却解析失败）→ **显式缺口，不按年份降级匹配** | `test_english_fiscal_date_not_downgraded_to_year`；`test_unparsed_date_text_gives_gap_not_year_match` |
| R-03 | 已修复 | `_table_identity_gap` 对已约束维度区分三态（匹配/不符/无法确认）：请求指标已知而行标签解析不出 → 无法确认；请求钉了币种而表级 currency 缺失 → 无法确认。两者都不授予数值资格（保留引文 + 缺口 + insufficient） | `test_unresolved_label_cannot_answer_known_metric`；`test_missing_table_currency_cannot_answer_cny_request` |
| R-04 | 已修复 | `query_analysis` 新增季度/半年文字解析（"二季度/第一季度/Q2/上半年/下半年"，序号缺失不猜；精度 EXACT）；问句到事实筛选、计算的完整入口不再被全年默认吞掉 | `test_rag_query_analysis.py::TestSubAnnualPeriodParsing`（5 例）；`test_rag_structured.py::TestSubAnnualNaturalLanguage`（2 例，逐维过滤替身验证 Q2 环比 0.5、H1 同比 0.25） |
| R-07 | 已修复 | `_table_item` 在授予 TABLE_CELL 前先过 `_numeric_caliber_gap`：缺 scale/非法 scale/缺 unit → 显式缺口 + 保留引文 + insufficient，不再让 `_slot_of` 抛内部构造错误、不再交付空单位 | `test_rag_evaluation.py::TestNumericCaliberGate`（2 例） |
| R-05 | 已修复 | `run_four_channels` 重构：四路协程在**同一个** `asyncio.gather` 汇合点创建与收集；向量两路经 `_run_vector_gated` 只依赖共享 embedding，不等词法；model 缺失时不再发起无谓嵌入；`finally` 统一回收嵌入任务 | `test_rag_fanout.py::TestFourWayConcurrency`（事件屏障：词法挂起时向量两路已启动，覆盖 embed/预嵌入两个依赖方向；嵌入完成即两路齐发） |
| R-06 | 已修复 | 新增 `query_analysis.yoy_base_dates`（同比基期同一把尺子）：`_base_period` 装载推导与 `structured._comparable` 可比性核对共用它，闰日 2024-02-29→2023-02-28 的合法基期不再被"完整日期相差 366 天"误拒 | `test_rag_structured.py::TestLeapYearYoyComparability`（2 例：二月发生额窗 + 闰日时点；另 1 例非对齐基期仍拒绝） |

## 复审核对结论的后续状态

复审对原 12 项修复的核对：9 项成立不变；**F-05、F-08、F-10 三项的入口缺口由本批
R-04、R-05、R-01~R-03+R-07 分别补齐**——三项原缺陷（环比变同比、embedding 阻塞词法、
全年值答季度题）的修复在本轮核对范围内均成立，且不再留有"显式日期窗/注入校准后才
表现正确"的入口缺口。能否关闭仍以业务验收（gold/holdout/校准/Recall-MRR）为准，本轮
未执行。
