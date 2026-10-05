# P3 代码审查 12 项缺陷修复记录

修复日期：2026-10-05（Asia/Shanghai）。审查基线：[2026-10-05 P3 代码审查](../../review.md)
（9 项 P1、3 项 P2，16/16 定向探针复现，"暂不通过"）。本记录为该审查的修复交付：
生产代码已按逐项建议修复，每个发现都有"失败样例直接变来的"回归测试。

## 最终验证结果（修复后复跑）

| 检查 | 结果 | 与审查基线对比 |
|---|---|---|
| 定向缺陷探针 | **16/16 完成、0 复现**（`scripts/p3_code_review_probe.py`，未传 --output，不覆盖审查历史 JSON） | 16/16 复现 → 0 |
| P3 专项单元测试 | **267 passed、0 failed、0 skipped**（105 个集成被筛除） | 230 → 267（新增 37 条回归） |
| P3 真库集成测试 | **10 passed、0 failed**（隔离 schema/事务回滚，不动共享库） | 7 过 1 败 → 10 过（F-11 修复 + 新增 2 条） |
| 全量单元测试 | **1891 passed、1 failed**（105 个集成被筛除） | 1854 过 1 败 → 1891 过；唯一失败仍是审查已记录的既有 P2 失败（见下） |
| Ruff lint / format | 全范围通过（315 个文件） | 通过 |
| mypy | 218 个源码文件无类型错误 | 通过 |

复跑入口（仓库根）：`& backend/.venv/Scripts/python.exe scripts/p3_code_review_probe.py`。

**未关闭项（照实说明，不用通过项掩盖）**：

1. 全量单测唯一失败 `tests/test_p2_core_gold_v5.py::test_v5_snapshot_hashes_and_input_byte_bindings_are_complete`
   是审查报告写就前已存在的 P2 旧快照输入绑定失败（`docs/evaluation/p2-consumption-v1.json`
   字节哈希与 v5 审计记录不符），不归入 P3，本轮未改 P2 产物、未宣称绕过。
2. 200 条 P3 gold、按文档划分的 holdout、评分校准与 Recall/MRR 等**业务验收未执行**，
   不能从单测/探针推断业务阈值达标；默认空校准表返回 `score_uncalibrated` 的契约不变。
3. 共享开发库仍未应用 P3 迁移（无 `content_tsv`/`source_anchor` 列，与审查时同一状态）：
   未迁移共享库。F-01 的真实源格复现因此依赖"纯事实路径不读 blocks 表"的收窄
   （见该项说明），row/intro 片路径在未迁移库上仍会显式失败——这是既定的环境前置，
   不是代码缺陷。
4. fact vs table cell 的**同身份多行冲突分组**仍未实现（entity/scope 无法从表格行
   确定性导出，NOTES 既定边界）；F-10 只落地可确定性验证的身份子集。

## 逐项修复明细

| ID | 结论 | 关键改动 | 回归测试（失败样例变用例） |
|---|---|---|---|
| F-01 | 已修复 | `hydration.load_hydration_snapshot` 调整装载顺序（cells 先于 tables），`table_ids` 补入 fact 源格所属表；TABLE 块锚点查询收窄到 chunk 引用的表（锚点只被 row/intro 片消费，纯事实路径不读 blocks） | `test_p3_hydration_integration.py::test_fact_only_snapshot_loads_source_table`（真实库隔离 schema：`chunk_ids=()` 时装到所属表、水合成功、不再 `source_deleted`） |
| F-02 | 已修复 | `RankingChain` 新增 `effective_top`（rerank 同次 Top-10；降级时 = 原 RRF 前十）；`hydrate_ranking_chain` 与 API 装载 `_chunk_ids` 都消费该集合 | `test_rag_hydration.py::TestRankingChain::test_degraded_chain_hydrates_rrf_fallback`；`test_rag_rerank_stage.py::TestEffectiveTop`（2 例） |
| F-03 | 已修复 | `_run_fact`/`_run_compute` 比较题下推完整期间窗（period_end + period_start + period_type）；公式题装载后按目标期绑定（直接输入取目标期末，发生额还要求起点一致；平均余额按期初/期末两个时点取；无期间时按计算器既定规则选目标期） | `test_rag_structured.py::TestPeriodPushdown`（2 例：直查下推全窗、公式题 2023 请求不用 2024 输入产出 0.25） |
| F-04 | 已修复 | `_unique_input` 复用事实路径身份/唯一值尺子分别判定两期（歧义/冲突候选完整进 outcome，不取 `[0]`）；`_comparable` 增加 P2 有效输入硬约束（精确期间、来源格、`xbrl_agreement=mismatch` → 新 ProbeReason.AUTHORITY_MISMATCH）；evaluation 权威不符复核扩展到计算的全部输入 | `test_rag_structured.py::TestGrowthInputUniqueness`（4 例）；`test_rag_evaluation.py::TestCalcInputAuthority` |
| F-05 | 已修复 | `query_analysis` 新增 `sequential_base_dates`（时点=上季度末；期间=紧邻前一个等粒度窗口，按月数平移、月末对齐）；同比/环比基期分别推导；`_comparable` 环比改判"基期是否紧邻窗口" | `test_rag_query_analysis.py::TestSequentialBasePeriod`（5 例：Q2→Q1、跨年 Q1→上年 Q4、年度→上年、时点、同比不变）；`test_rag_structured.py::TestSequentialComparability`（2 例） |
| F-06 | 已修复 | `Comparison` 增加 `output` 语义载体（问句金额词 → delta）；执行层传递明确输出目标；`GrowthResult` 增补 `delta_in_unit`，金额槽用原单位口径 + 原 scale（不再二次应用 scale） | `test_rag_query_analysis.py::TestComparisonOutputTarget`（2 例）；`test_rag_structured.py::TestGrowthAmountOutput`（3 例，含百万元口径槽值×scale=绝对差额） |
| F-07 | 已修复 | `run_rerank_stage` 用同一单调时钟 deadline 以 `asyncio.timeout` 约束**完整**外调（含客户端内部重试/退避），到期取消并沿 RRF 降级（`rerank_timeout`） | `test_rag_rerank_stage.py::TestBudget::test_inflight_call_cancelled_at_subdeadline`（20ms 子预算取消 5s 挂起外调、协程收到取消、RRF 序交付） |
| F-08 | 已修复 | 词法两路与共享 embedding 任务**同批启动**（`_shared_embedding`，外层取消时 finally 一并取消）；API 编排层按请求剩余预算切分 embedding 子预算，超时只降级向量两路 | `test_rag_fanout.py::TestEmbeddingConcurrency`（2 例：embedding 挂起时词法已开跑；子预算到期取消且词法结果保留） |
| F-09 | 已修复 | `check_embedding_contract.in_scope_total` 改为同文档/同模型/同空间计数（与检索通道同口径，合法耗尽不再误报扫描不足）；`ChannelRun` 透传 `shortfall_reason`/`scan_config`（ann_scan_shortfall 作为 ok 通道的质量告警码）；Bundle 诊断携带缺额，扫描未探满记 degraded + `candidate_shortfall` + warning，合法耗尽健康不变 | `test_rag_fanout.py::TestVectorShortfallPropagation`（2 例）；`test_rag_evaluation.py::TestVectorShortfallDiagnostics`（2 例）；`test_rag_vector_integration.py::test_exhaustion_is_corpus_not_scan_shortfall` + narrative 契约断言（真实库） |
| F-10 | 已修复 | `_select_answer_cell` 改为期间身份门：列头完整日期须与请求窗一致（区间列头同时核对起止）、仅年份列头只许整年窗；新增 `_table_identity_gap`（行标签→指标、币种）；Table item 建立期间身份字段（列头原文） | `test_rag_evaluation.py::TestTableIdentityGate`（6 例：全年列答季度题被拒、年份列答半年题被拒、整年匹配通过、区间列匹配通过、币种不符被拒、行标签指标不符被拒） |
| F-11 | 已修复 | 测试改引当前迁移 `20261005_1200_p3_blocks_anchor.py`；隔离 schema 补 P1 基线索引，实际复跑 upgrade/downgrade 往返（列 + 索引收敛 + 存量行） | `test_p3_blocks_anchor_migration_integration.py`（本轮真库集成 10 过之一） |
| F-12 | 已修复 | `_safe_error`：对外只给稳定摘要（异常类型 + 原因码指引），原始异常经 `redact_text` 进受控内部日志；词法/向量/embedding/未预期异常的通道错误统一走该出口 | `test_rag_fanout.py::TestSafeChannelError`（2 例：词法与 embedding 异常的秘密标记不进对外 error） |

## 其他说明

- 共享库状态、探针入口与审查证据目录均未改动；`review.md` 与
  [审查证据目录](./2026-10-05-p3-code-review-evidence/)保持原样（历史快照不改写）。
- 结构性优先级顺序未变：F-01 修复后，事实/计算答案槽不再被"缺表"掩盖，F-03/F-04/F-06
  的数值正确性问题已在本轮分别修复并通过各自回归。
- 业务验收（gold/holdout/校准/Recall/MRR）与 P3 工程线关闭判定仍待后续专门执行。
