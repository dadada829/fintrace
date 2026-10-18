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

---

# P4-A 代码复审与优化（2026-10-16）

基线：`main` / `8dce8ff`。审查范围为当前 P4-A：`backend/app/runs/`、runs API/请求模型、四表模型、两份迁移、运行时接线及相关测试。依据 [ADR-0034](docs/adr/0034-p4-orchestration-kernel.md) 的 D2/D3/D4，已完成下列 **10 项优化**。上方 P3 历史报告保留原文；其“未修复”结论只描述当时的 P3 快照。

本轮包含 7 个生产代码文件的修正、新增 39 项定向回归，以及既有规模门的续租与清理修复。未修改数据库表结构、P3 检索业务或已采纳的退出门；未提交、未推送。P1/P2 在下表表示问题优先级，与项目阶段编号无关。

## 发现与修复

| ID / 优先级 | 位置 | 修复前复现与影响 | 关键改动 / 回归 |
|---|---|---|---|
| F-01 / P1 | `api/schemas/runs.py:55`；`runs/budget.py:236` | `isdigit()` 接受全角、阿拉伯数字、上标等字符；部分输入穿过校验后撞 DB CHECK，部分触发裸 Decimal 异常，合法的客户端错误变成 HTTP 500。 | 统一复用 `parse_limits`，仅接受 ASCII 非负整数，消除两套校验漂移。回归四类 Unicode 数字、HTTP 422 及拒绝后无残留。 |
| F-02 / P1 | `runs/canonical.py:45` | `Decimal.normalize()` 服从当前精度，长数值被舍入；精度为 6/28 时均可丢失有效位，影响保存参数和动作身份。 | 直接精确格式化并仅移除小数尾零；相邻高精度值保持不同 hash，往返重算一致。 |
| F-03 / P2 | `runs/canonical.py:88` | `é` 与 `e + 组合重音` 同时作为键时，NFC 后成为重复键，生成歧义规范化文本。 | 规范化前检查字符串键、规范化后检查唯一性；顶层及嵌套碰撞都显式拒绝。 |
| F-04 / P2 | 同上 | NUL 字符可通过 JSON/hash 校验，但 PostgreSQL JSONB 无法保存，创建任务会在落库阶段失败。 | 在键、值和嵌套列表中统一拒绝 NUL，转换为协议校验错误；真实 API 验证 422 和无残留。 |
| F-05 / P2 | `runs/budget.py:86`、`:130` | 多维操作只预检余额/超额；第二维小数、负数、NaN、重复操作或缺失预留会让第一维已经改变，内存预算失去原子性。 | 将单行验证与写入分开，reserve/settle/release 全维预检后再应用；余额预检不创建状态。回归失败后的整个状态与操作前完全一致。 |
| F-06 / P1 | `runs/repository.py:308`；`runs/worker.py:217` | 候选先 LIMIT 16，再排除本进程在途 run；前 16 个候选都在执行时，后续 pending 永远取不到。 | 在 SQL LIMIT 前排除 `_active`；真实数据库构造 16 个被排除候选及第 17 个待执行任务，验证扫描能领取后者。 |
| F-07 / P1 | `api/routers/runs.py:77`；`runs/worker.py:87`、`:217` | 创建时漏冻疑似失权阈值；领取使用新进程 TTL，执行才恢复旧参数，例如新 TTL=5 秒、旧心跳=20 秒会先到期。NaN/Infinity/小数冻结值还会抛异常或截断成 0。 | 补冻阈值，领取前解析冻结 TTL，拒绝非有限数及非整数；非法值告警并保留默认。数据库验证冻结 TTL=60 在进程 TTL=5 时仍领取 60 秒租约。 |
| F-08 / P1 | `runs/actions.py:51`；`runs/worker.py:608`；`runs/repository.py:753`、`:816` | 可重试但无回执时先释放预留，随后被已有 intent 校验拒绝，留下 running 且预算已退；重试耗尽时还会跳过已有回执的结算。 | 默认保留 unknown 与预留；只有可信适配器明确给出 `confirmed_not_sent` 才释放并有限重试，证明事件/释放/迁移同事务。有回执先结算，不受重试上限阻挡。覆盖无证明、确认未发送、次数耗尽、已有回执四类路径。 |
| F-09 / P1 | `runs/worker.py:380`、`:433` | 心跳达到阈值只结束续租协程；执行器没有收到信号，PG 租约尚未到期时仍可能执行下一步。 | 用 run 内事件通知执行器，循环及实际发送前都检查；故障注入验证第一步完成后第二步保持 pending，仅消费一次工具调用。 |
| F-10 / P2 | `tests/test_p4_runs_scale_gates_integration.py:42`、`:154` | 1,000 次预算操作只领取一次 120 秒租约；本轮实测到期后失败，`gather` 遗留任务仍持锁，同步 DROP SCHEMA 又阻塞其回滚，测试清理自锁。 | 独立心跳续租；TaskGroup 在失败时取消并等待同批任务；schema 清理移入线程并设置 5 秒锁超时。保持原 50 轮 / 1,000 次 / 1,000 事件与 20 断点的规模及断言。 |

F-01～F-09 的失败样例保存在 [单元回归](backend/tests/test_p4_review_20261016.py) 和 [数据库回归](backend/tests/test_p4_review_20261016_integration.py)。同一组 39 项用例在隔离的原始 `HEAD` 上为 **36 failed、3 passed**，修复后 **39 passed、0 failed**；[修复前](docs/review/2026-10-16-p4-evidence/before-final-tests.txt)、[修复后](docs/review/2026-10-16-p4-evidence/new-regressions.txt)。F-10 的首次阻塞状态独立保存在 [scale-blocked.json](docs/review/2026-10-16-p4-evidence/scale-blocked.json)，未将被中止的首跑记为通过。

规范化协议继续执行 v2 已声明的“值唯一、不得舍入”语义，修正错误实现；不重写既有参数/hash。已经被旧实现舍入并保存的值无法由本次代码恢复。未发送证明仅由动作适配器返回，不能从公开请求的 `canonical_args` 注入；OQ9 的真实供应商协议验收仍需后续完成。

## 最终验证

同一生产代码候选上，数据库测试使用 `192.168.100.128:5432/postgres` 的随机 schema，测试后清理；没有迁移共享表或调用真实付费模型。

| 检查 | 精确结果 | 证据 |
|---|---|---|
| P4 专项单测 | 113 passed、0 failed；62 个集成用例筛除 | [p4-unit.txt](docs/review/2026-10-16-p4-evidence/p4-unit.txt) |
| P4 集成（不含规模门） | 59 passed、0 failed；113 个单测筛除 | [p4-integration-final.txt](docs/review/2026-10-16-p4-evidence/p4-integration-final.txt) |
| 三道规模门 | 3 passed、0 failed；50 轮 lease 抢占、1,000 次完整预算周期、1,000 事件 20 断点 SSE 重放 | [scale-gates-final.txt](docs/review/2026-10-16-p4-evidence/scale-gates-final.txt) |
| 全量单测 | 4065 passed、0 failed；170 个集成用例筛除 | [all-unit.txt](docs/review/2026-10-16-p4-evidence/all-unit.txt) |
| 四窗口崩溃矩阵 | W1/W2/W3/W4 各 10/10；4/4 变体通过；基线 spent tokens=93、回执=3 | [独立证据报告](docs/review/2026-10-16-p4-crash-matrix/report.md) |
| Ruff lint / format | 全范围通过；555 文件格式通过 | [lint](docs/review/2026-10-16-p4-evidence/ruff-check.txt)、[format](docs/review/2026-10-16-p4-evidence/ruff-format.txt) |
| P4 范围 mypy | 17 源文件通过 | [mypy-p4.txt](docs/review/2026-10-16-p4-evidence/mypy-p4.txt) |
| 全量 mypy | 未通过：126 项既有 P3 脚本类型错误；与干净 `8dce8ff` 逐条一致，新增 0、消失 0 | [当前](docs/review/2026-10-16-p4-evidence/mypy-final.txt)、[基线](docs/review/2026-10-16-p4-evidence/mypy-baseline.txt)、[差异](docs/review/2026-10-16-p4-evidence/mypy-comparison.json) |

pytest 各入口均有 1 条既有 Starlette/httpx 弃用告警。全量类型检查不能宣称全绿；本轮未测覆盖率，也不把内核回归等同于 OQ9/P4-B 验收。

机器汇总及对应源码指纹见 [summary.json](docs/review/2026-10-16-p4-evidence/summary.json) 和 [source-fingerprint.json](docs/review/2026-10-16-p4-evidence/source-fingerprint.json)。

## 复跑入口

在 `backend/` 执行，集成测试要求当前配置的 PostgreSQL 可用：

```powershell
$p4Tests = Get-ChildItem tests/test_p4*.py | Select-Object -ExpandProperty FullName
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m 'not integration' @p4Tests
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m integration @p4Tests
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m 'not integration'
& .venv/Scripts/python.exe -m ruff check app tests migrations ../scripts
& .venv/Scripts/python.exe -m ruff format --check app tests migrations ../scripts
& .venv/Scripts/python.exe -m mypy app tests
```

在根目录重跑崩溃矩阵时使用新的证据目录，保留本轮快照：

```powershell
& backend/.venv/Scripts/python.exe scripts/p4_crash_matrix.py --repeat 10 --out docs/review/p4-crash-rerun
```

---

# P4-A 零额预留缺陷修复（2026-10-16）

承接 P4-B 选型探针确认的零额账本缺陷。本次基于上述 P4-A 复审候选继续修复，生产代码仅调整 `backend/app/runs/repository.py` 的聚合加载；新增独立回归文件。既有报告与选型证据保留原样，当前候选与 34 份源码指纹见 [候选记录](docs/review/2026-10-16-p4-zero-budget-evidence/candidate.json)、[机器汇总](docs/review/2026-10-16-p4-zero-budget-evidence/summary.json)。

| ID / 优先级 | 结论与影响 | 关键改动 | 回归测试 |
|---|---|---|---|
| F-11 / P1 | 已修复。`repository.py:1307` 原聚合仅保留 `R-S-L > 0`，把合法的零额预留当成未预留；`reserve(0)` 后跨事务 `settle(0)` 抛 `RUN_4002`，worker 与回执恢复均无法完成步骤。 | 聚合额外保留尚无结算/释放记录的预留，包括金额 0；真实零额可以结算，未预留维度、超额用量及已全额释放的记录仍会被拒绝。 | [零额账本真库回归](backend/tests/test_p4_zero_budget_integration.py)：三维零额、混合维度、全零、相同/冲突重放、缺预留、超额回滚、已释放防重开、步骤/run/事件收敛、响应丢失后的回执恢复与仅一次发送。 |

同一组新增 13 项用例，修复前 **10 failed、3 passed**，修复后 **13 passed、0 failed**；[修复前输出](docs/review/2026-10-16-p4-zero-budget-evidence/before.txt)、[修复后输出](docs/review/2026-10-16-p4-zero-budget-evidence/after.txt)。

## 最终验证

下列结果均来自本次同一源码候选；34 份指纹在验证后再次核对一致。数据库写入限定在随机 schema，测试完成后清理；真实付费模型调用为 0。

| 检查 | 精确结果 | 证据 |
|---|---|---|
| 新增真库回归 | 13 passed、0 failed；24.00 秒 | [after.txt](docs/review/2026-10-16-p4-zero-budget-evidence/after.txt) |
| P4 专项单测 | 113 passed、0 failed；75 个集成用例筛除 | [p4-unit.txt](docs/review/2026-10-16-p4-zero-budget-evidence/p4-unit.txt) |
| 完整 P4 真库集成 | 75 passed、0 failed、0 skipped；113 个单测筛除；312.66 秒；包含新增 13 项与三道规模门 | [输出](docs/review/2026-10-16-p4-zero-budget-evidence/p4-integration.txt)、[逐项结果](docs/review/2026-10-16-p4-zero-budget-evidence/p4-integration.xml) |
| 四窗口崩溃矩阵 | W1/W2/W3/W4 各 10/10，变体 4/4；基线 spent tokens=93、回执=3，恢复 digest 一致 | [本次矩阵报告](docs/review/2026-10-16-p4-zero-budget-crash-matrix/report.md) |
| 原选型探针复跑 | 三方式 × 三场景共 9/9；`zero_reserve_diagnostic.reproduced=false` | [framework-probe-after.json](docs/review/2026-10-16-p4-zero-budget-evidence/framework-probe-after.json) |
| Ruff lint / format | 全范围通过；557 文件格式通过 | [lint](docs/review/2026-10-16-p4-zero-budget-evidence/ruff-check.txt)、[format](docs/review/2026-10-16-p4-zero-budget-evidence/ruff-format.txt) |
| 聚焦 mypy | runs 内核、runs API 与新增回归，共 15 源文件通过 | [mypy-focused.txt](docs/review/2026-10-16-p4-zero-budget-evidence/mypy-focused.txt) |

测试均带 1 条既有 Starlette/httpx 弃用告警。本轮没有重跑全项目单测、全项目 mypy 或覆盖率；前一轮全量成绩保持为历史快照。

三道规模门仍覆盖 50 轮 lease 抢占、1,000 次完整预算周期，以及 1,000 事件 / 20 断点 SSE 重放。原选型探针的 9/9 仅作兼容复跑；P4-B 尚未实施。P4-A 收尾仍需完成 OQ9 的真实供应商计量与 P3 接入边界两项验收。未提交、未推送。

## 复跑入口

在 `backend/` 执行，数据库使用当前配置的 PostgreSQL：

```powershell
$env:PYTHONIOENCODING = 'utf-8'
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m integration tests/test_p4_zero_budget_integration.py
$p4Tests = Get-ChildItem tests/test_p4*.py | Select-Object -ExpandProperty FullName
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m 'not integration' @p4Tests
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m integration @p4Tests
& .venv/Scripts/python.exe -m ruff check app tests migrations ../scripts
& .venv/Scripts/python.exe -m ruff format --check app tests migrations ../scripts
& .venv/Scripts/python.exe -m mypy app/runs app/api/routers/runs.py app/api/schemas/runs.py tests/test_p4_zero_budget_integration.py
```

根目录重跑崩溃矩阵时另指定新目录，保留本次证据：

```powershell
& backend/.venv/Scripts/python.exe scripts/p4_crash_matrix.py --repeat 10 --out docs/review/p4-zero-budget-crash-rerun
```

---

# P4-A OQ9 实施收尾（2026-10-16）

用户已确认实施方案，本次完成逐次计量与检索接入代码。随后 PostgreSQL 中途离线，用户明确要求
“先写代码，测试先不用做”，因此暂停测试并保留现场。**代码已落地不代表最终验收通过，P4-A 仍不能据此收尾。**
实施细节、启用方式与复跑入口见 [OQ9 交付记录](docs/implementation/2026-10-16-p4a-oq9-delivery.md)，
最终源码和检查状态见 [候选记录](docs/review/2026-10-16-p4-oq9-evidence/summary.json)。

| 项目 | 关键实现/优化 | 回归与当前结论 |
|---|---|---|
| 实际发送计量 | embedding/rerank 可选发送入口覆盖每批与每次重试；独立上下文固定模型、端点、输入上界与 usage 协议 | 新增 usage/客户端入口用例；最终候选测试暂停 |
| 调用级原子事务 | 预留与 intent 原子提交；真实响应、settle/release、完成标记同事务；零额未决 intent 也阻止父成功 | 新增真实 PG 计量回归；最终候选测试暂停 |
| 复合检索恢复 | 已确认向量/排序响应重放；查询回执也计量且次数有界；超额/缺 usage 保留 unknown；P3 降级不能掩盖它 | 新增恢复/取消/查询用例与独立 HTTP 进程装置，矩阵未完成 |
| 恢复版本与坏回执 | 接管恢复先检查冻结注册表版本；结构损坏的查询回执保持 unknown；拒绝 NaN、NUL、孤立 surrogate 等无法存入 JSONB 的内容 | 新增用例，用户暂停后未运行 |
| P3 契约与隔离 | `p3.retrieve@1` 复用现有检索入口；冻结 scope/parser/Bundle 版本；独立只读角色核对身份、schema、全表内容和迁移指纹 | API/只读权限/漂移/真实 P3 入口用例已编写；实际 P3 保护库前后审计待配置与验收 |
| 配置与生命周期 | API/独立 worker 共用 registry 装配；运行创建冻结 manifest；客户端/池随运行时释放；默认不启用真实动作 | 新增无数据库的装配拒绝用例；未引入 LangGraph、未修改检索语义模块 |

静态检查：Ruff 通过；聚焦 mypy **24 个源文件通过**，仅有既有未使用 tests 配置提示。
证据：[Ruff](docs/review/2026-10-16-p4-oq9-evidence/ruff.txt)、
[mypy](docs/review/2026-10-16-p4-oq9-evidence/mypy.txt)。未继续运行单元、集成或崩溃测试；
开发期局部通过数不移用为最终候选成绩，历史章节成绩也不移用。

OQ9 进程矩阵预登记 24 次终止：第一轮因 Windows launcher/worker PID 差异导致探针校验失败，
已补 worker PID 握手与 Windows 子进程树清理；第二轮数据库断连后停止，均没有有效通过结论。
现场保存在 [第一轮状态](docs/review/2026-10-16-p4-oq9-crash-matrix/status.json) 与
[第二轮状态](docs/review/2026-10-16-p4-oq9-crash-matrix-v2/status.json)。
数据库中断导致第二轮随机夹具清理未确认完成，目标清单已保存，恢复时先核对处理。

真实模型付费调用 **0**。真实供应商硬上界/计量及有界付费证据、实际 P3 保护环境指纹、
最终同候选完整回归与新旧两套崩溃矩阵仍待补。ADR-0054 已记为采纳；P4-B/ADR-0053 保持原状态。
改动已同步回原工作区，未提交、未推送。


---

# P4-A/OQ9 与 P4-B 原生实现交付（2026-10-17）

承接用户“P4-A 写完后写 P4-B”的实施授权；数据库恢复后重新授权测试。
P4-A 逐次计量与 P4-B 原生双层流程代码已落地，工程回归通过。
真实供应商与实际 P3 保护环境接入门保持开放，P4-B 默认关闭；不据假业务宣称生产阶段退出。
详见 [代码交付记录](docs/implementation/2026-10-17-p4b-native-delivery.md)、
[最终机器汇总](docs/review/2026-10-16-p4ab-evidence/summary.json)。

## 实现与优化

| 部分 | 结论 / 关键改动 | 回归与证据 |
|---|---|---|
| P4-A 计量收尾 | 实际发送、真实 usage、调用级事务、费用 unknown 与有界对账；补齐恢复版本阻塞诊断 | OQ9 用量/装配/PG 回归；独立 HTTP 24 次终止 |
| P4-B 持久双层流程 | 目标只读锁、计划版本、稳定 State/组引用、事务推进、固定外层与 Executor 内层；动作结果不提前收敛尽调 run | 五条核心路径、SQL 目标/计划/模板写保护、事务回滚、fencing 拒绝 |
| 计划与预算 | 修补保留已完成前缀/在途身份，重规划最多 2 次且 replans 计量与计划同事务；预算拒绝后停止新授权并保留在途消费 | pass、repair、零额与部分预算耗尽；125 项集成包含三道原规模门 |
| 并行与恢复 | 单 owner TaskGroup 两成员，先登记精确组集合；确定性 join；取消等待收尾；unknown 阻断依赖 | 实际协程屏障证明重叠；P4-B 20 次进程终止；原四窗口仍独立通过 |
| 模板与接口 | 严格沙箱模板、版本/hash 冻结；GET 一致性快照；resume 去重及 409；等待假审批不自动领取 | 原 linear_audit 兼容、伪造审批拒绝、真实 PG 迁移往返/ORM 对照 |
| F-12：旧向量复用兼容证明 | 新增默认未注入的计量入口后，旧整树 AST 守卫拒绝复用。精确投影已登记的六处默认 None 语法，其他 AST 差异继续拒绝；没有改向量或评测门槛 | 初次全量 1 failed / 4,112 passed 保留于 unit.log；新增 6 个反例，20 项向量复用回归及最终全量通过 |

未引入 LangGraph/Saver，新增依赖仅 Jinja2。ADR-0053 已采纳并同步架构、路线图与索引。
真实财务节点归 P5，真实审批归 P6；本版假业务报告 financial_conclusion=null。
Redis 提交后唤醒暂缓，PG 轮询和持久 SSE 为首版通知路径，偏差已登记。

## 最终验证

运行源码 188 份 SHA-256 在三套矩阵及最终回归后核对无漂移；
[运行源码清单](docs/review/2026-10-16-p4ab-evidence/source-manifest.json)、
[校验源码清单](docs/review/2026-10-16-p4ab-evidence/validation-source-manifest.json)。
后续只增强迁移拒绝降级用例并单独复跑，运行源码未变，新增校验指纹另存。

| 检查 | 最终精确结果 | 证据 |
|---|---|---|
| 全项目单元测试 | 4,119 passed、0 failed、0 skipped；233 集成筛除；176.42 秒 | [日志](docs/review/2026-10-16-p4ab-evidence/unit-final.log)、[XML](docs/review/2026-10-16-p4ab-evidence/unit-final.xml) |
| 完整 P4 专项真实 PG 集成 | 125 passed、0 failed、0 skipped；161 单测筛除；498.34 秒 | [日志](docs/review/2026-10-16-p4ab-evidence/integration.log)、[XML](docs/review/2026-10-16-p4ab-evidence/integration.xml) |
| 迁移增强复核 | 1 passed、0 failed；1.43 秒；升级/降级/再升级、ORM 对照、尽调及自定义模板数据阻止降级 | [日志](docs/review/2026-10-16-p4ab-evidence/migration-final.log) |
| 原四窗口与变体 | W1/W2/W3/W4 各 10/10，四变体 4/4 | [报告](docs/review/2026-10-16-p4ab-legacy-crash/report.md) |
| OQ9 独立 HTTP 终止矩阵 | 24/24 符合预期，含 4 项应保持 unknown；只读夹具前后指纹一致；274.68 秒 | [报告](docs/review/2026-10-16-p4ab-oq9-crash/report.md) |
| P4-B 独立 worker 终止矩阵 | 20/20；账本重放、费用与发送数一致，无重复外发；237.0 秒 | [报告](docs/review/2026-10-16-p4b-native-crash/report.md) |
| Ruff / format | 全范围 lint 通过；587 文件格式通过 | [lint](docs/review/2026-10-16-p4ab-evidence/ruff-final.log)、[format](docs/review/2026-10-16-p4ab-evidence/format-final.log) |
| 聚焦 mypy | 运行模块 34 源文件通过；向量校验脚本 1 文件通过 | [运行模块](docs/review/2026-10-16-p4ab-evidence/mypy.log)、[校验脚本](docs/review/2026-10-16-p4ab-evidence/mypy-validation.log) |

集成包含 50 轮 lease 竞争、1,000 次预算周期、1,000 事件 / 20 断点 SSE，以及新增五路径和迁移回归。
三套矩阵均使用 60 秒自然 lease，不手工改到期时间。测试带既有 Starlette/httpx 弃用告警；
本次没有声称全项目 mypy 或覆盖率通过。
此前中断夹具的自有随机 schema/角色已核对并完成清理，见 [清理凭据](docs/review/2026-10-16-p4ab-evidence/prior-fixture-cleanup.json)。
所有数据库测试限于随机 schema，未向共享库应用 P4-B 迁移；真实付费调用 0。

真实供应商 token 硬上界/计量协议及有界付费试验、实际 P3 保护环境独立只读前后指纹仍待补。
当前代码可用于受控开发验收，生产开关保持关闭。未提交、未推送。

## 复跑入口

在 backend 目录执行，输出使用新目录/文件以保留证据：

```powershell
$env:PYTHONPATH = (Resolve-Path ..).Path
$env:PYTHONIOENCODING = 'utf-8'
& .venv/Scripts/python.exe -m pytest -o addopts='' -q -m 'not integration'
$p4Tests = Get-ChildItem tests/test_p4*.py | Select-Object -ExpandProperty FullName
& .venv/Scripts/python.exe -m pytest @p4Tests -o addopts='' -q -m integration
& .venv/Scripts/python.exe ../scripts/p4_crash_matrix.py --repeat 10 --out ../docs/review/p4ab-legacy-rerun
& .venv/Scripts/python.exe ../scripts/p4_oq9_acceptance.py --out ../docs/review/p4ab-oq9-rerun
& .venv/Scripts/python.exe ../scripts/p4b_crash_matrix.py --out ../docs/review/p4b-native-rerun
```

# P4 下一步：供应商能力与实际 P3 只读入口（2026-10-17）

承接用户“继续下一步”及“你查一下”：完成零模型调用的接入准备，
详细结果与复跑命令见 [准备记录](docs/implementation/2026-10-17-p4-supplier-and-p3-readiness.md)，
精确结果见 [机器汇总](docs/implementation/2026-10-17-p4-supplier-audit-evidence-v2/summary.json)。

| 交付/检查 | 最终结果 |
|---|---|
| 官方资料与价格 | 四份公开页面原字节与摘要保存；BGE-M3 免费、Qwen3-Reranker-8B 输入 ¥0.28/百万 token，输出 ¥0；来源为官网公开价格数据 |
| P3 配置发现 | 四套 `backend/var/p3-eval*/runtime.env` 已有登记只读凭据；不输出凭据、不使用写账号 |
| 真实身份/权限探测 | 4/4 通过；各 public 17 张表可读、无写权限/RLS，角色无管理/CREATE 权限，实际身份及迁移匹配 |
| 新增工具 | 供应商工具只 GET 固定公开页面；P3 探针连接前拒绝错误目标/写角色，仅查身份与权限元数据；独占输出，保留历史 |
| 试跑清单 | 4 次物理请求、零重试草案；请求原文/hash 固定。拟申请 ¥0.05，尚未申请/批准；条件演算 ¥0.02752512，已验证费用上界仍为 null，不能执行 |
| 聚焦测试 | 56 passed、0 failed、0 errors、0 skipped；其中新增工具用例 15 项；[日志](docs/implementation/2026-10-17-p4-supplier-audit-evidence-v2/tests.log)、[XML](docs/implementation/2026-10-17-p4-supplier-audit-evidence-v2/tests.xml) |
| 静态检查 | Ruff 通过、3 文件格式通过、2 工具 mypy 通过；[lint](docs/implementation/2026-10-17-p4-supplier-audit-evidence-v2/ruff.log)、[格式](docs/implementation/2026-10-17-p4-supplier-audit-evidence-v2/format.log)、[类型](docs/implementation/2026-10-17-p4-supplier-audit-evidence-v2/mypy.log) |
| 候选保持 | 上轮运行源码 188 份逐项摘要一致；本轮未重跑全项目测试或崩溃矩阵 |

官方价格依据：[硅基流动价格页](https://www.siliconflow.cn/pricing)，
完整原始资料/hash 与脱敏配置见 [audit.json](docs/implementation/2026-10-17-p4-supplier-audit-evidence-v2/audit.json)。
本轮确认已有真实只读入口，尚未验证历史全表冻结内容或 P4 执行前后内容一致，
不会把评测库作为 P4 的业务检索源。供应商的 32K 上下文尚不能直接证明总计费硬上界；
X-Trace-Id 也不证明幂等或同步回执查询，未启用项目自定义 `/receipts`。
两项正式接入门保持开放，新增模型调用 0，工作流与检索默认配置保持；未 commit、未 push。

# 最新 P3 v4 的实际保护核验（2026-10-17）

用户确认 v4 为最新数据库，本轮固定审计 `192.168.100.128:15432/fintrace_eval_20261011_v4`，
使用登记角色 `fintrace_eval_v4_readonly`。此前四库核查保留为历史入口发现记录。
本轮的 [完整说明与表行数](docs/implementation/2026-10-17-p4-p3-v4-protection.md)、
[机器汇总](docs/review/2026-10-17-p4-p3-v4-protection/summary.json)。

| 检查/优化 | 最终结果 |
|---|---|
| v4 全表内容 | 17 张表，共 1,531,974 行；OQ9 验收前后内容摘要全部一致 |
| 历史冻结对照 | 原 CorpusManifest 的 13/13 张语料表和 7/7 组环境依赖完全匹配 |
| schema 与环境 | public/fts 定义，以及服务器、扩展、FTS 函数/配置/生成列/索引和容器元数据前后一致；两份完整快照原字节相同 |
| 大表审计工具 | 新增独立只读、固定 v4 的流式审计；每表 2,000,000 行硬上限；数据库内逐行散列/C 排序，只传摘要，兼容历史 P3 与既有 P4 行摘要协议；没有改动业务运行代码 |
| 中间实际验收 | OQ9 独立 HTTP/PG 进程终止 24/24 符合预期，4 项正确保持 unknown，266.05 秒，真实模型调用 0；[矩阵报告](docs/review/2026-10-17-p4-p3-v4-protection/oq9-crash/report.md) |
| 聚焦单元 | 70 passed、0 failed/errors/skipped，含新增审计用例 14 项；[最终日志](docs/review/2026-10-17-p4-p3-v4-protection/unit-final.log) |
| 新增真实 PG 回归 | 1 passed、0 failed/errors/skipped；自有随机 schema 内验证中文/引用符、NULL、重复行及特殊浮点的原始 JSON 与新摘要一致；[日志](docs/review/2026-10-17-p4-p3-v4-protection/integration.log) |
| 静态检查 | Ruff 通过、3 文件格式通过、新工具 mypy 1 源文件通过；未声称全项目 mypy 或重新运行完整业务测试 |
| 候选与清理 | 188 份原运行源码摘要保持；OQ9 自有随机 schema/角色已核对清理，独立 worker 与 HTTP 服务无遗留 |

原始 [前快照](docs/review/2026-10-17-p4-p3-v4-protection/before/snapshot.json)、
[后快照](docs/review/2026-10-17-p4-p3-v4-protection/after/snapshot.json)和对应 manifest 保留。
原 13 表清单没有控制表及完整 schema 的历史基线，本轮对新增范围证明的是实际验收前后一致，
不回填历史通过。私有 Holdout 未访问；没有重新读取本地 PDF 或签署 P3 质量/校准通过。

当前 v4 的本次前后保护验证项已完成。P4-A 整体仍需真实供应商的总计费硬上界与真实回执，
以及独立业务检索副本的实际接线验收；检索与生产工作流默认配置保持，未 commit、未 push。

# P4 独立副本接线与官方资料复核（2026-10-17）

承接“继续下一步”，用户要求供应商公开文档由工程方自行查看。
本轮完成 [副本与接线记录](docs/implementation/2026-10-17-p4-reader-wiring-and-official-audit.md)，
最终精确结果见 [机器汇总](docs/review/2026-10-17-p4-reader-wiring/summary.json)。

| 交付/检查 | 最终结果 |
|---|---|
| 独立验收副本 | `fintrace_p4_reader_8282849ba7694a60`，专用读角色；源为最新 v4 的公开 Train Apple 2025 完整文档及关联/全局字典 |
| 内容复制 | 17 表、15,999 行逐表全行摘要匹配；693 切片/原向量、13,536 单元格、88 事实，原始文件 hash 保持；不等同于复制全部 v4 |
| 实际接线 | 共用装配器登记真实副本；P4 worker 调用真实 P3 facts 路径成功，1 证据/1 数值槽与原事实匹配；tokens/tool_calls/replans 限额及支出均 0，模型 HTTP 尝试 0 |
| 只读边界 | 副本 UPDATE 以 42501 拒绝；新角色在副本连接成功、v4 CONNECT 权限为 false、连接 v4 获明确权限拒绝；未以断网充当拒绝证明 |
| 漂移与能力守卫 | 副本接线前后指纹保持；v4 独立后审计与上轮冻结一致；未验证模型能力仍被拒绝 |
| 官方资料 | 自行检索、下载 10 份官方资料，含模型卡、API、错误码、限流、账单、Batch、公告及价格；原文/hash 完整保存，未联系供应商 |
| 单元与静态检查 | 82 passed、0 failed/errors/skipped，其中新增副本边界用例 12 项；Ruff/3 文件格式通过；新工具 2 源文件聚焦 mypy 通过，检查参数限定新模块，未声称全项目类型检查通过 |
| 运行源码与凭据 | 原 188 份运行源码摘要不变；公开交付文件真实凭据扫描未发现泄露，专用读连接仅在 Git 忽略目录保存 |

新增 [副本准备](scripts/p4_oq9_prepare_reader.py) 与 [接线预检](scripts/p4_oq9_reader_preflight.py)
工具，拒绝源/共享目标、错误主机/端口或已有副本；源只读，目标迁移/复制仅限本次新建数据库。
接线预检仅使用 loopback/test_only 测试能力，HTTP transport 拒绝发送，真实供应商没有被伪标为 verified。
正式接入草案上界未知项保留 null，独立 draft schema 不可当作运行 manifest 加载。

本轮自查依据：[官方模型卡](https://huggingface.co/Qwen/Qwen3-Reranker-8B)、
[同步 rerank API](https://docs.siliconflow.cn/docs/api/rerank-post) 等，
完整 [10 份资料清单](docs/review/2026-10-17-p4-reader-wiring/official-v2/sources.json) 及复核结论见交付记录。
模型卡的 32K 上下文与参考实现已确认；已查资料中仍未定位到该同步托管配置的完整计费硬上界和逐次收费查询协议。
没有将 Batch 结果查询、限流指标或模型示例的截断参数当成同步收费保证。

副本与零模型接线预检完成；实际收费供应商、向量/重排全链与远程部署验收仍待执行。
新副本及专用读角色保留供后续使用，默认生产/检索配置未切换；模型调用 0，未 commit、未 push。

# P4 交接与后续规划（2026-10-17）

按用户要求新增 [交接文档](docs/implementation/2026-10-17-p4-handoff.md)，并同步实现记录索引与 TODO 入口。
文档列明当前未提交工作树、最新 P3 v4 与独立副本、已有证据范围，以及供应商能力/费用方案、
真实全链、API/独立 worker 验收、A/B 同候选收尾和 P5～P7 的推进顺序与退出依据。
保留已采纳的原生工作流选型，明确假业务/假审批与真实业务/授权的边界。

本次仅编写交接文档，既有验收数字按原范围引用；没有重新运行业务测试、访问数据库、调用模型或启用生产，未 commit、未 push。

# P4 API、独立 worker 与完整检索准备（2026-10-17）

[本轮实现与最终证据](docs/implementation/2026-10-17-p4-api-worker-and-full-chain-readiness.md)。
修复独立 worker 忽略配置路径及缺失连接池释放的问题，补齐 HTTP 取消意图入口；
最终聚焦单元 58 passed、真实 PG 集成 10 passed，失败/错误/跳过均为 0。
独立进程真实 facts、1 次活动 SSE 断流续传、20/20 终态重放、取消、自然租约崩溃恢复及 API 重启通过；
临时 schema/角色/连接剩余均为 0，模型 HTTP 尝试与真实模型调用均为 0。

官方重新归档 8 页，仍未确认同步总计费上界与失败计费。新的完整检索草案覆盖最多两次物理发送、
零重试和全部副本切片摘要；费用硬上界为 null，保持不可执行，未请求付费批准。
P4-A/OQ9、既有 B 最终验收及原严格 P3 门保持开放；默认配置未切、未启用生产、未 commit/push。

# P4 挂起取消与活动 SSE 验收（2026-10-17）

[本轮实现、复现及完整证据](docs/implementation/2026-10-17-p4-cancel-and-live-sse.md)。
修复挂起工作流接受取消后无法领取/收敛的问题，覆盖审批、旧引擎与旧注册表不可用；
取消不执行新业务，unknown 继续保留预留。新增夹具先对账 W1/W2 后比较未知费用，
首轮完整回归 335 过/1 夹具失败保留，最终同运行候选 336 过，失败/错误/跳过均 0。

旧四窗口 40/40 与变体 4/4、OQ9 独立 HTTP 24/24（4 项预期 unknown）、
B 假业务终止 20/20 通过；均使用 60 秒自然租约。新活动 SSE 验证 1,000 事件、20 次实际
运行中断流和中途 API 重启，事件编号/类型/负载与 PG 一致；实际副本 API/worker 零模型复验通过。
195 份最终候选与进程验收源码一致，临时 schema/角色/连接清零；真实模型调用 0。

供应商询证已获发送授权；显式 @Gmail 后功能曾载入，但账户/去重读取实际返回 USER_NOT_LOGGED_IN，
随后插件状态为未安装，没有调用发送接口。正文、EML 和发送状态已保存；真实供应商硬上界和全链仍待证明，
P4 整体与原严格 P3 门继续开放，未启用生产、未提交、未推送。

2026-10-17 15:40（Asia/Shanghai）发送更新：Gmail 重新连接后账户核验与查重成功，
已发送供应商询证至 `contact@siliconflow.cn`，并从 SENT 邮件回读核对收件人、主题及完整正文。
message/thread ID 为 `1a148cdfbaf82a43`，发送调用一次；[回执](docs/review/2026-10-17-p4-live-sse/gmail-receipt.json)
与发送原文已保存，发件人在本地记录中脱敏。前述登录阻断已解除，尚未归档正式答复；
本次仅发送邮件和更新记录，没有重跑已通过的工程测试，没有模型调用、生产启用或提交推送。
