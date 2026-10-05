# P3 代码审查

审查日期：2026-10-05（Asia/Shanghai）。基线提交：`66537ededf29a355149aebde4814a1cb914b8389`，审查对象为该提交上的 **P3 未提交工作区**。

**结论：暂不通过。确认 12 项缺陷，其中 9 项 P1、3 项 P2；16 个定向探针全部复现。** 优先处理事实回查缺表（F-01）和重排降级后证据丢失（F-02）。当前实现不能据此宣布 P3 工程线完成，业务验收也尚未关闭。

本轮仅审查，未修复生产代码、未修改既有测试、未提交或推送。新增内容为报告、复现探针、证据与索引；原根目录报告按字节保存在 [2026-09-29 历史快照](docs/reviews/2026-09-29-full-review-root-snapshot.md)。问题优先级 P1/P2 与项目 Phase 1/Phase 2 是不同概念。

## 范围与实测结果

覆盖 `backend/app/rag/` 全部模块、`/retrieve` 请求与响应及应用接线、相关摄取/向量存储改动、两份 P3 迁移、FTS 构建定义及 P3 测试。以已采纳的 [ADR-0029](docs/adr/0029-p3-evidence-bundle-contract.md)、[ADR-0030](docs/adr/0030-p3-fts-environment-and-persistence.md) 和 [P3 实施方案](docs/implementation/2026-10-04-p3-retrieval-plan.md) 为契约依据。

结果来自 [summary.json](docs/reviews/2026-10-05-p3-code-review-evidence/summary.json)，[源文件指纹](docs/reviews/2026-10-05-p3-code-review-evidence/source-fingerprint.json)覆盖 46 个文件，审查前后无内容漂移。

| 检查 | 本轮精确结果 | 结论/证据 |
|---|---|---|
| P3 专项单元测试 | 230 passed、0 failed、0 skipped；8 个集成测试被筛除 | [通过，退出 0](docs/reviews/2026-10-05-p3-code-review-evidence/p3-unit-tests.txt) |
| P3 真库集成测试 | 7 passed、1 failed、0 skipped；230 个单测被筛除 | [失败，退出 1](docs/reviews/2026-10-05-p3-code-review-evidence/p3-integration-tests.txt)；F-11 |
| 全量单元测试 | 1854 passed、1 failed、0 skipped；103 个集成测试被筛除 | [失败，退出 1](docs/reviews/2026-10-05-p3-code-review-evidence/unit-tests.txt)；P2 旧快照输入绑定 |
| 定向缺陷探针 | 16/16 完成、16/16 复现、0 未完成 | [原始结果](docs/reviews/2026-10-05-p3-code-review-evidence/probes.json)；退出 0 仅表示探针完成 |
| Ruff lint | 全范围通过，含新增探针 | [输出](docs/reviews/2026-10-05-p3-code-review-evidence/ruff-check.txt) |
| Ruff format | 315 个文件格式通过，含新增探针 | [输出](docs/reviews/2026-10-05-p3-code-review-evidence/ruff-format.txt) |
| mypy | 218 个源码文件无类型错误 | [输出](docs/reviews/2026-10-05-p3-code-review-evidence/mypy.txt)；既有未标注函数体检查提示仍存在 |

三次 pytest 均有 1 条既有 Starlette/httpx 弃用告警。未测合并覆盖率，不沿用历史数字。

真库集成使用现有隔离 schema/事务回滚机制；审查探针明确使用只读事务。共享库仍为 `20260930_1600_p1_ingest_events`，有 6 份文档、11,586 个 chunk、0 条 facts，尚无 `content_tsv`/`source_anchor` 列，见 [环境记录](docs/reviews/2026-10-05-p3-code-review-evidence/environment.json)。F-01 使用真实已落库源格和匹配的构造事实视图；其余多数边界使用既有单测夹具和故障注入。**这些复现不是完整 `/retrieve` 真库业务验收，也不是 gold 召回率成绩。** 未迁移共享库，未外调付费模型，未消费保留集，未重建镜像。

## 发现总览

| ID | 优先级 | 缺陷 |
|---|---|---|
| F-01 | P1 | 事实/计算回查不装载源格所属表，合法事实被误剔除 |
| F-02 | P1 | RRF 降级链的最终候选未进入回查，已有证据全部丢失 |
| F-03 | P1 | 结构化查询丢失完整期间约束，公式可使用另一年度 |
| F-04 | P1 | 跨期计算取首条候选，绕过歧义、冲突与输入有效性检查 |
| F-05 | P1 | 环比基期平移到上一年，实际查询同比期间 |
| F-06 | P1 | 增长额请求返回比率；金额分支另有 scale 重复应用 |
| F-07 | P1 | 重排子 deadline 只在调用前检查，无法中止进行中的外调 |
| F-08 | P1 | embedding 完成前不启动词法召回，模型卡住会耗尽请求 |
| F-09 | P2 | 向量缺额计数混入其他空间/模型，诊断又在 fan-out 丢失 |
| F-10 | P1 | 表格答案仅按年份匹配，校准后可用全年值回答季度题 |
| F-11 | P2 | 锚点迁移测试引用已改名文件，专项真库质量门失败 |
| F-12 | P2 | 原始通道异常未经安全处理进入 HTTP 200 响应 |

F-01 目前会阻断事实/计算答案槽，暂时掩盖 F-03/F-04/F-06 的错误数值交付；这些问题已在结构化执行层独立复现，修复 F-01 后仍须分别处理。F-10 在注入适用评分校准时复现；默认空校准表会返回 `insufficient`，不能把尚无校准视为口径校验已实现。

## 逐项证据与建议

下列 `case` 均可用文末统一探针命令复跑；真实输出摘自 [probes.json](docs/reviews/2026-10-05-p3-code-review-evidence/probes.json)，完整数据不在正文重复粘贴。

### F-01 [P1] 事实回查漏装载源表

- **位置**：`backend/app/rag/hydration.py:1023`；调用方 `backend/app/api/routers/retrieve.py:339`。
- **根因/触发**：事实/计算路径调用 `load_hydration_snapshot(chunk_ids=(), fact_cell_ids=...)`，但 `table_ids` 仅从 chunk 推导；装载源格后没有补查所属表。`hydrate_fact()` 查不到表，将存在的来源误判为 `source_deleted`。
- **复现/输出**：`fact_only_snapshot_on_real_source_cell`，真实源格 `203505b7-8567-42a9-a916-c4bdb04ae806`：`source_table_exists=true, loaded_cells=1, loaded_tables=0, hydrated=0, drop_reason=source_deleted`。
- **影响**：直接事实和计算全部输入回查均受影响，正常答案变成降级、证据不足。既有回查集成同时传入 table chunk，恰好装载了表，未覆盖 API 的事实专用参数。
- **建议**：将 `fact_cell_ids → TableCell.table_id` 加入表与文档装载依赖；回归单事实、跨文档计算及确实已删源表。

### F-02 [P1] 重排降级后回查集合为空

- **位置**：`backend/app/rag/rerank_stage.py:171`、`backend/app/rag/hydration.py:902`；API 装载 `backend/app/api/routers/retrieve.py:294`。
- **根因/触发**：未配置重排、重排失败、缺条或预算不足时，链保留 RRF 候选及 `delivered_ids`，但 `reranked_ids` 为空；API 与 hydration 都只遍历 `chain.reranked`。
- **复现/输出**：`rrf_fallback_loses_hydration_candidates`：`rrf_candidates=1, fallback_delivered_ids=1, reranked_candidates=0, hydration_requested=0, hydrated=0`。
- **影响**：所有重排降级路径丢弃已有证据，破坏“失败回退原 RRF”的承诺；未配置可选重排也无法交付检索证据。
- **建议**：统一提供实际最终 Top-10，正常时用同次重排，降级时用原 RRF 前十；装载、回查、补足 Top-8 和排名记录消费同一集合。用真实降级链串真实 hydration 回归。

### F-03 [P1] 完整期间约束未传入结构化装载

- **位置**：`backend/app/rag/structured.py:482`、`:508`、`:537`。
- **根因/触发**：直接事实/比较查询只传 `period_end`，遗漏 `period_start`/`period_type`；公式题连 `period_end` 也不传，由 P2 计算器选择最大期末。公式预检又使用全部期间的 `direct`，多年份时还可能错误拒绝合法计算。
- **复现/输出**：`direct_fact_drops_explicit_period_start` 请求 `2024-07-01`，事实起点却为 `2024-01-01`，仍为 `route=facts`；`formula_uses_other_year` 请求 `2023-12-31`，实际输入均为 `2024-12-31`，产出 `value=0.4`。
- **影响**：半年/季度/全年发生额可混用，旧年度请求可使用新年度公式输入。响应记载请求窗口不能证明它参与了 SQL 或身份复核。
- **建议**：直查与比较下推完整窗口；公式先绑定目标期间，再按角色装载发生额及期初/期末余额，预检使用实际选中的输入。

### F-04 [P1] 跨期计算绕过输入唯一性及有效性

- **位置**：`backend/app/rag/structured.py:531`、`:348`、`:61`；后续权威复核 `backend/app/rag/evaluation.py:1161`。
- **根因/触发**：多条本期/基期候选直接选 `[0]`，结果只保留两条，其他候选无法进入冲突复核。`_comparable()` 不验证精确期间、来源和 `xbrl_agreement=mismatch` 等 P2 硬约束；evaluation 权威不符检查只适用于直接事实答案。
- **复现/输出**：`growth_discards_conflicting_input` 本期有 `100/200`，只保留 `100/80`，返回 `calculated, value=0.25`；`growth_accepts_imprecise_authority_mismatch` 输入同时为 `period_precision=year, xbrl_agreement=mismatch`，仍返回 `rate=0.25, rejection_reason=null`。
- **影响**：把排序误当成唯一事实裁决，可用存在冲突、歧义或权威不符的输入形成确定性计算。
- **建议**：分别判定两期身份和唯一值，复用 P2 有效输入规则；保留歧义/冲突候选，计算依赖的权威不符也进入拒绝或冲突判定。

### F-05 [P1] 环比使用上一年同期间

- **位置**：`backend/app/rag/query_analysis.py:205`；可比性 `backend/app/rag/structured.py:61`。
- **根因/触发**：`YOY` 与 `SEQUENTIAL` 共用 `_shift_year()`，完整二季度窗口被平移到上一年二季度。
- **复现/输出**：`qoq_uses_previous_year`：本期 `[2024-04-01, 2024-06-30]`；实际基期 `[2023-04-01, 2023-06-30]`，应为 `[2024-01-01, 2024-03-31]`。
- **影响**：环比静默变同比。仅修日期不够：现有可比性检查要求两期月日相同，会拒绝正确的相邻季度。
- **建议**：分别实现同比/环比窗口、顺序和长度规则；信息不足时澄清，回归跨年季度及闰年边界。

### F-06 [P1] 增长额与增长率输出错误

- **位置**：`backend/app/rag/structured.py:532`、`:172`；语义承载 `backend/app/rag/models.py:107`。
- **根因/触发**：问句“同比增长额”仅记录同比算子，没有金额/比率目标；执行层始终使用默认 `comparison_output=rate`。金额分支的 `growth.delta` 已乘 scale，却再次携带原 scale。
- **复现/输出**：`growth_amount_returns_ratio` 输入 `100/80 元`，应答 `20 元`，实际 `0.25 ratio`；`amount_slot_applies_scale_twice` 的正确绝对差额 `20000000`，槽为 `value=20000000, scale=1000000`，还原成 `20000000000000`。
- **影响**：金额题答成百分比；启用已有 delta 分支后，百万元口径再次放大一百万倍。
- **建议**：解析并传递明确输出目标；差额保持原单位下的数值，或使用绝对值与 scale=1。分别回归金额、比率及非 1 scale。

### F-07 [P1] 重排子预算无法中止外调

- **位置**：`backend/app/rag/rerank_stage.py:252`、`:271`；预算分配 `backend/app/api/routers/retrieve.py:286`。
- **根因/触发**：deadline 仅在调用前判断，未以超时上下文约束 `await client.rerank(...)`，也未向客户端传入剩余预算，重试与退避可继续超过子预算。
- **复现/输出**：`rerank_ignores_inflight_subdeadline`，预算 `10ms`、注入外调延迟 `100ms`：`returned_after_deadline=true, degraded=false, reason=null`。
- **影响**：给回查/序列化预留的时间失效；总超时中间件仍能返回 504，但可选重排会耗掉已有证据交付窗口。
- **建议**：用同一单调时钟 deadline 限制完整调用/重试/退避，到期取消并沿原 RRF 降级，验证资源释放及回查剩余预算。

### F-08 [P1] embedding 阻塞词法替代路

- **位置**：`backend/app/rag/fanout.py:204`、`:227`；API `backend/app/api/routers/retrieve.py:211`。
- **根因/触发**：先完整 `await embed(query)`，之后才创建词法协程；词法、向量两组也先后等待。embedding 未受请求剩余预算约束。
- **复现/输出**：`embedding_stall_prevents_lexical_start` 注入持续等待的 embedding，`50ms` 后取消：`events=[embedding_started], lexical_started=false`。
- **影响**：模型卡住时健康的词法路从未运行，整条请求可能只得到 504，无法兑现独立通道故障隔离。
- **建议**：立即并发词法两路与一次共享 embedding；给 embedding 设置受总 deadline 约束的子预算，到期只降级向量两路，保留词法结果。

### F-09 [P2] 向量缺额分类和诊断透传错误

- **位置**：`backend/app/rag/vector.py:217`、`:276`；`backend/app/rag/fanout.py:177`。
- **根因/触发**：`in_scope_total` 使用全部模型/空间的向量数，判断本通道是否耗尽；fan-out 转 `ChannelRun` 时丢弃 `shortfall_reason`、扫描配置和覆盖信息。
- **复现/输出**：`vector_space_corpus_count_on_real_db` 的真实 Narrative 目标模型有 `419` 条，总量却报 `950`；全部 `419` 条已返回的边界仍报 `ann_scan_shortfall`。`fanout_drops_vector_shortfall_diagnostics` 输入带该原因，输出 `channel_status=ok, channel_reason_code=null`。
- **影响**：合法耗尽误报扫描不足，真实缺额又可能在 Bundle 中没有原因或健康降级，干扰故障判定与召回评测。
- **建议**：按同文档、同模型、同空间计数；区分耗尽/覆盖/扫描不足，透传诊断及相应健康状态。

### F-10 [P1] 表格答案缺完整财务身份复核

- **位置**：`backend/app/rag/evaluation.py:823`、`:847`、`:1301`。
- **根因/触发**：只按列头包含年份选择答案格，不校验完整日期/期间类型及主体、口径、币种；Table item 未建立这些身份字段，相关性评分达标后即选排名最高行作答案。
- **复现/输出**：`table_annual_cell_answers_quarter_after_calibration` 请求 `2024-03-31`，列头为“截至2024年12月31日止年度”；注入适用校准后返回 `sufficiency=sufficient, answer_slots=1, returned_period_end=null`。
- **影响**：全年数可回答季度题。评分校准不能证明财务身份正确；默认未校准暂时挡住输出，不会补齐身份契约。
- **建议**：确定性验证行标签、期间列头、完整身份及 unit/scale/currency，满足后才授予 `table_cell` 数值资格；无法确定时保留引文并返回歧义/不足。

### F-11 [P2] 迁移测试引用旧文件名

- **位置**：`backend/tests/test_p3_blocks_anchor_migration_integration.py:19`。
- **根因/触发**：迁移已改为 `20261005_1200_p3_blocks_anchor.py`，测试仍加载 `20261005_1200_p3_blocks_source_anchor.py`。
- **复现命令/输出**：在 `backend/` 运行 `.venv/Scripts/python.exe -m pytest -o addopts='' -q -m integration tests/test_p3_blocks_anchor_migration_integration.py`。本轮 [专项集成失败证据](docs/reviews/2026-10-05-p3-code-review-evidence/p3-integration-tests.txt)明确为旧路径 `FileNotFoundError`。探针 `anchor_migration_test_references_deleted_filename` 确认旧路径不存在、新路径存在。
- **影响**：质量门失败在加载阶段，未执行锚点列升级/降级验证，不能因其他集成通过就宣布迁移门全绿。
- **建议**：引用当前迁移，在隔离 schema 实际复跑往返，不只测试文件存在。

### F-12 [P2] 成功响应回显原始通道异常

- **位置**：`backend/app/rag/fanout.py:137`、`:170`、`:207`；输出 `backend/app/rag/evaluation.py:1411`、`backend/app/api/schemas/retrieve.py:312`。
- **根因/触发**：`str(exc)[:200]` 原样进入 `channel_diagnostics.error`；200 成功信封不经过失败异常处理器的脱敏逻辑，截短不等于安全处理。
- **复现/输出**：`raw_exception_reaches_success_http_body` 注入含虚构密码标记的 embedding 异常，经真实 Bundle 序列化及 `/retrieve` HTTP 信封后：`http_status=200, envelope_code=OK, error_contains_synthetic_secret=true`。
- **影响**：降级成功响应可回显原始异常中的内部地址、请求参数或凭据片段。探针未使用真实秘密。
- **建议**：对外给稳定原因码、可重试性及安全摘要；原始异常仅进受控且脱敏的内部日志，分别回归降级成功与失败响应的泄露边界。

## 测试盲区与验收边界

现有 API 测试替换 `_hydrate_structured`、`_hydrate_ranking` 和重排执行，验证了信封/判定层，却未把真实装载、降级链和回查串联；回查集成又同时提供 table chunk。这解释了 **230 项专项单测通过仍未发现 F-01/F-02**。应以生产参数组合补足接缝，再分别处理计算问题。

全量单测失败为 `tests/test_p2_core_gold_v5.py:100`：`docs/evaluation/p2-consumption-v1.json` 与 v5 旧审计中的输入哈希不同。该失败在写报告前已出现，不归入 P3；不符哈希见 `environment.json`。本轮未改写历史审计，也未以忽略此项宣称全量质量门通过。

200 条 P3 gold、按文档划分的 holdout、评分校准和 Recall/MRR 等验收未由本轮执行，不能从单测/探针推断业务阈值达标。默认空校准表返回 `score_uncalibrated` 符合契约，本身不作为缺陷。已明确留待后续的 fact-vs-table 身份映射/冲突能力仍未落地，不以未实施规划替代可复现代码缺陷。

## 复跑入口

在仓库根运行探针；默认只输出，不覆盖本次历史 JSON。如需另存，用 `--output` 指定新的文件名。

```powershell
& backend/.venv/Scripts/python.exe scripts/p3_code_review_probe.py
```

在 `backend/` 运行检查：

```powershell
$p3Tests = Get-ChildItem tests/test_rag_*.py, tests/test_p3_*.py |
    Select-Object -ExpandProperty FullName
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m 'not integration' @p3Tests
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m integration @p3Tests
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m 'not integration'
& .venv/Scripts/python.exe -m ruff check app tests migrations ../scripts
& .venv/Scripts/python.exe -m ruff format --check app tests migrations ../scripts
& .venv/Scripts/python.exe -m mypy app tests
```

已有工作区改动见 [baseline-status.txt](docs/reviews/2026-10-05-p3-code-review-evidence/baseline-status.txt)。本报告与探针为审查交付，生产缺陷均保持未修复状态。
