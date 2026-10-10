# 代码审查缺陷修复（rag / facts / ingest / api）

> 日期：2026-10-10。来源：用户要求"审查当前项目代码"后的逐项修复。**纯工程质量修复，不改变任何已冻结的业务验收数字**（P2 v5、P3 公开 202 题、私有标注状态均未重跑，也不因本次修改而失效）。
> 全部修复都有单测兜底；质量门全绿。

## 修了什么

### 1. 健壮性：坏输入逃逸受控降级

| 位置 | 缺陷 | 修法 |
|---|---|---|
| `rag/rerank_stage.py` `build_ranking_chain` | 下标过滤只做在写回循环里，`reranked_ids` 却重新索引**未过滤**的 `ordered`：负下标静默回绕到错误的候选（比崩掉更糟），越界下标直接 `IndexError` 逃逸全部降级分支 | 过滤只做一次，两个消费点共用同一份 `valid`；顺带排掉 `bool` 与非 int 下标 |
| `rag/rerank_stage.py` `_reason_for` | 三个分支返回值完全相同，读起来像做了区分 | 合并成一个 `return`，注释说明"出口语义相同，细分只在日志里" |
| `rag/evaluation.py` `_finish` | ILLEGAL 组合裸 `raise ValueError` → 绕过 AppError 处理器落进 Starlette 500，**响应体失去信封与 trace_id** | 新增 `errors.InternalInvariantError`（SYS_1000、不可重试）；`retrieve` 的 FAILURE_ONLY 分支也改用该类——走到那里是代码缺陷，不是"数据库挂了"，报成 INF_2001 会把 bug 变成"稍后重试" |
| `rag/query_analysis.py` `formula_input_codes` | `ast.parse` 无 try，指标字典里一条坏公式就 500 且无 trace；`import ast` 写在函数里 | 提到模块级 + 转 `ConfigError`（SYS_1007），details 点名指标与公式原文 |
| `ingest/pdf_numbers.py` `repair_pdf_numeric_cells` | `table.grid[row][col]` 不校验 ragged grid，版面坐标与行列数错位即 `IndexError` | 越界跳过（本就是"恢复不了"的一种） |
| `facts/pdf_guard.py` `pdf_value_error` / `pdf_row_error` | 同上；坐标还可能来自**通道 B 的模型建议**，越界正是要拒收的形态 | 返回拒收原因（"源格坐标越界"）而不是崩；放在 extractor 判断之后，非 PDF 路径行为逐字不变 |
| `ingest/ocr.py` `recognize_page` | `2000 / max(width, height)`，退化页（宽或高为 0）→ `ZeroDivisionError` 打挂整个摄取任务 | 夹到 1pt，后续由质量闸门按"内容异常"拒收 |
| `chunking/tables.py` | **两处** `KIND_CN[str(...)]` 下标访问，新增报表分类忘同步就 KeyError | 收敛成 `_kind_cn()`，未知分类退回 `报表附注表` |

### 2. 预算纪律（ADR-0013）

`run_structured` 是**顺序多次事实查询**（直查 / 两期比较 / 公式全量输入），以前完全不接 deadline：前几条慢 SQL 就能吃掉整条请求的预算，后面的四路检索、rerank 与 hydration 一点不剩。

- 新增 `PROBE_BUDGET_FRACTION = 0.25`，`_run_structured_probe` 传 deadline；
- `run_structured` / `_run_fact` / `_run_compute` / `query_facts_scoped` 全链接下推；
- 预算已尽抛新增的 `RetrievalBudgetExhaustedError`（复用 SYS_1010，可重试）——**必须抛而不是返回空**：空结果会被 `decide_route` 解释成"库里没这个事实"，产出合法的 `insufficient` 200，一次超时就伪装成了一次业务结论。

### 3. 诊断断链

`rerank` 的 `reason_code`（`rerank_timeout` / `rerank_rate_limited` / `rerank_invalid_response` / `rerank_deadline_exhausted`）与 `RerankStageResult.error` 以前都没进 Bundle：`scoring_source=rrf` 分不清"没跑"和"跑了但失败"，而降级率是 P3 的正式退出门之一。现已汇入 `RankingRecord` → `RankingRecordModel` → 响应。

### 4. 错误码语义

| 位置 | 原码 | 现码 | 理由 |
|---|---|---|---|
| `api/routers/retrieve.py` `_deps` | `SYS_1001` + 503 | `INF_2001` | `SYS_1001` 的对外约定是"调用方改输入就能好"；没连上库改请求没用，该按 INF_2xxx 稍后重试 |
| `api/routers/documents.py` `_runtime` | 同上 | 同上 | 同上 |
| `ingest/jobs.py` 两处 409 | `SYS_1001` + 409 | `RUN_4002` | 冲突主体是**已有任务的状态**，不是这次请求的参数。HTTP 状态不变 |

### 5. facts 层

- **`facts/models.py` `missing()` 补 `currency`**：缺币种候选以前能过 `is_complete()` 落库，而读侧 `validation.py:69` 与 `calculations.py:60` 都把"缺币种"判成不可用——写入门宽于使用门，同一字段在读、写两边答案相反。现在与缺单位同路走 `fact_gaps`。
- **`facts/committer.py`**：`EXTRACTOR_RANK[existing.extractor]` 下标访问改 `.get(..., 0)`（历史行/别的抽取器版本写的值可能在表外，一条脏数据就让整条摄取流水线 KeyError 500），并抽成可单测的 `_existing_rank()`；删掉从未使用的 `extractor` 死参数与 `_EXTRACTOR_RANK` 未用别名。
- **`facts/pipeline.py`**：`covered` 集合未随 `candidates` 增长，同一源格的多条 LLM 建议去重失效；`xbrl_agreement == "mismatch"` 的候选补一条显式 warning（**不改变落库策略**——那属于 P2 冻结行为，读侧已有 validation / calculations / evaluate 三道防线，本次只让运维看得见数量）。

### 6. 坏味道

- 默认召回数收敛到 `rag/models.py` 的 `NARRATIVE_DEFAULT_LIMIT` / `TABLE_DEFAULT_LIMIT`：`lexical.py` 原来写死 `limit=40`，**table 空间被多召 10 条**，与 `fanout.DEFAULT_LIMITS` 编排表不一致，缺额诊断跟着失真。改为按空间取默认值。
- `evaluation.py` 的 `_last_day_of` 与 `query_analysis.py` 的 `_last_day_of_month` 是逐字重复 → 后者提为公开 `last_day_of_month`，前者删除。
- `rrf.py` 删死代码 `RankedCandidate.space` / `FusedCandidate.best_rank`（后者 `default=0` 语义还是反的：rank 从 1 起，0 会被读成"比第一名还前"）。
- `vector.py` `total_rows = requested_rows` 自赋值删除（读起来像两个独立读数，实际是同一条 count）。

## 质量门（本机实跑）

| 门 | 结果 |
|---|---|
| `ruff check app tests migrations ../scripts` | All checks passed |
| `ruff format --check`（同范围） | 383 files already formatted |
| `mypy app tests` | Success: no issues found in 238 source files |
| `pytest -m 'not integration'` | **2752 passed**（修复前 2720，新增 32 条回归） |

新增测试：`tests/test_facts_committer_rank.py`（新文件），以及在 `test_rag_rerank_stage` / `test_rag_evaluation` / `test_rag_facts_scope` / `test_rag_structured` / `test_rag_query_analysis` / `test_rag_lexical` / `test_p3_retrieve_api` / `test_facts_extractor` / `test_facts_pdf_guard` / `test_chunking_tables` / `test_p1_ingest_contracts` / `test_p2_extraction_regressions` 中补充。

## 有意没做的两件（需要业务决策，不建议顺手改）

1. **独立来源 mismatch 的候选仍然落库**。改成"不写 facts"会动 P2 已封存的官方来源比对数字（442/446 一类）。读侧三道防线已在，本次只补记账。若要改，需先决定新策略并重跑 P2 核心验收。
2. **hydration / 词法通道仍无子超时**。`fanout.py:334-336` 明示词法不设子预算，`load_hydration_snapshot` 与 hydrate 全链无 deadline、无 `statement_timeout`。要做的话需要 DB 侧 `statement_timeout` 或按查询分包 deadline，属独立改动。

## 顺带清理

删除仓库根的 `nul`（182 字节垃圾文件，Windows 重定向误建，内容为 `dir: cannot access ...`）。
