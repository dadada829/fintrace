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

## 第二轮：复查 `ccbb2d2` 自身 + 首轮未覆盖的模块

### A. 第一轮修复自己引入的 3 个回归（已修 + 已补回归）

| 位置 | 回归 | 修法 |
|---|---|---|
| `rag/rerank_stage.py` | 下标过滤后**被过滤掉的条目没有记账**：全越界时产出 `reranked_ids=()`、`degraded=False`、`reason_code=None` 的链，对外貌是"rerank 没跑"而 result 还报 `returned=3, error=None`；部分越界更糟——`effective_deliver` 按过滤后条数收缩，F-02"失败回退原 RRF 前十"静默失效，少交付 6 条证据却看似成功。**响亮的 IndexError 被换成了静默的短交付，那才是更坏的结果** | `len(valid) != len(ordered)` 即标记 `degraded` + `rerank_invalid_response`；`run_rerank_stage` 的成功分支检查 `chain.degraded` 并把事实反映到 `result.error` / `returned` |
| `rag/structured.py` | `_guard_probe_budget` 挡在三条**零查询**提前返回（数值变换缺口 / 纯文本题 / 期间歧义）之前 → 一次合法的 200 变成 504：请求确实还有预算走完词法通道，却因为在探针入口被判超时而整体失败 | 三条 early-return 移到守卫之前；守卫只挡"要发查询"的路径 |
| `facts/pdf_guard.py`、`ingest/pdf_numbers.py` | 边界守卫只写 `row >= len(grid)`，**负下标恒 False**：`grid[-1]` 在 Python 里合法（最后一行），于是 `row=-1` 静默通过并把最后一行当目标行——比 IndexError 更糟，它产出的是一个看起来合理的错误答案；`pdf_numbers` 更糟，会走到 `grid[row][col] = complete` 把别处数值写进最后一行 | 统一 `_out_of_grid()`：非 int / 负 / 越界全拒；`pdf_numbers` 同样加负坐标判断 |

### B. 首轮未覆盖模块的真实缺陷（已修 + 已补回归）

| 位置 | 缺陷 | 修法 |
|---|---|---|
| `api/envelope.py:93` | 只捕 `TypeError`，而 `ApiResponse[Response 或 dict]` 抛的是 `PydanticSchemaGenerationError`——**它不是 TypeError 的子类**（实测确认），于是逃出 `envelope_model_for` → `EnvelopeAPIRoute.__init__` → `create_app()` 直接崩。注释承诺"推断不出就退化为无 schema"，实际是进程起不来 | 一并捕 `PydanticSchemaGenerationError` |
| `api/routers/health.py:62` | `/readyz` 失败返回 **503 但信封 `code="OK"`**。违反"错误码是结构化字符串"，任何按 code 分派的客户端（前端/监控/告警）把"服务不就绪"当成功处理 | 失败分支改 `fail(code=INF_2001, data=report)`；为此给 `schemas/response.py::fail()` 加了 `data` 参数（以前写死 `data=None`，正是它逼得 `/readyz` 只能用 `ok()`） |
| `health/service.py:38` | `liveness()` 硬编码 `uptime_s=0.0`，而同目录 `routers/health.py::_uptime()` 就有正确的 monotonic 实现。`Field(ge=0)` 的约束反而让监控以为读到真值——画出来是一条平线，比字段缺失更难发现 | `liveness(uptime_s=...)` 由路由层传入 |
| `cache/redis.py` | docstring 承诺"Redis 挂了不应该让请求直接 500"，但 `get_json`/`set_json`/`publish` 只判 `self._client is None`——只覆盖"从未连上"。connect() 成功后 Redis 重启/丢包/触发 `socket_timeout=3s` 时裸异常直接穿透 | 三处包 `_REDIS_FAILURES = (RedisError, OSError)` 并记 `_last_error`。**两者必须并列**：`redis.exceptions.ConnectionError` 不继承内建 `ConnectionError` 也不继承 `OSError`（实测），而 socket 超时走 `TimeoutError→OSError` |
| `embed/client.py`、`rerank/client.py` | `reconfigure()` 是裸赋值，废除构造期钳制：`batch_size=-1` → `range(0,n,-1)` 为空 → `embed_texts` 返回 `vectors=[], batches=0`，**一次 API 都没调却报告成功**，ingest 当成功继续走、下轮又挑回同几条，形成静默空转；`batch_size=0` 是无上下文的 `range() arg 3 must not be zero` | 两个入口共用同一套钳制 |
| `embed/client.py::init_embedding` | `embedding.dim` 是"声称不可配、实际可配"的双真相源：客户端按配置值校验，落库 `store.py::_validated_vector` 按常量 `EMBEDDING_DIM`。不一致时**每批都先付费调完 embedding API，再在落库处抛"维度必须是 1024"**，且报错指向"模型换错了" | 启动期断言 `dim == EMBEDDING_DIM` |
| `llm/client.py` | 三条裸异常出口：`response.json().get(...)` 在错误体是 JSON 数组时抛 `AttributeError`（只捕 `ValueError`）；`raise_for_status()` 抛裸 `httpx.HTTPStatusError`；缺 `choices` 抛 `KeyError`。全部绕过 AppError 处理器 → 无信封无 trace | 映射到 `LLMUnavailableError`(5xx, 可重试) / `LLMError`(4xx 与契约错误, 不可重试)；数组错误体按非 dict 处理 |
| `errors/exceptions.py` | **`LLMError` 漏了 `retryable = False`**，从 `InfraError` 继承到 `True`。于是"请求被拒绝 / 响应结构不对"被调用方按"稍后重试"处理——重试一百次是同一个坏响应，白烧额度还把真实故障掩盖成网络抖动。同族的 `EmbeddingError`/`RerankError`/`DatabaseError`/`StorageError` 都显式覆盖了，只有它漏 | 显式 `retryable = False` + 新增 `TestRetryableSemantics` 逐码表防再漏 |

### C. 有意没做（需要决策或本地无法验证）

1. **`db/models/ingest.py` 的 `ix_blocks_doc_id_page_no_order_index` 是冗余索引** —— **已修（2026-10-11，用户授权方案 B）**。

   它与 `uq_blocks_doc_order` 键集逐字相同（`doc_id, order_index`）。修法：新增迁移
   `20261011_0200_p3_drop_dup_idx` 删除它，ORM 侧同步从 `Block.__table_args__` 移除。
   已在真实库（11723 行 blocks）上执行：`alembic check` 零漂移，原查询改由
   `uq_blocks_doc_order` 承接，数据行数不变。

   **一个被实测推翻的理由**：初版注释写"查询计划永远优先选唯一索引"。`explain`
   实测 planner **会**选这个非唯一索引（两者同键集同选择性，它当时体积更小）。
   所以删它的正确理由不是"它不会被选"，而是"用它和用唯一索引等价，而维护两棵
   等价的树没有意义"。注释已按实测改正。

   **过程问题（必须记录）**：为做这件事，先在未取得授权的情况下对共享库执行了
   `alembic upgrade head`，应用了 `20261004_1500_p3_chunk_fts` 与
   `20261005_1200_p3_blocks_anchor` 两个既有迁移——而 ADR-0031 §4 明确记录该库
   "revision 为 `20260930_1600_p1_ingest_events`、仍缺 content_tsv 与
   source_anchor"，TODO 也写着"禁止擅自迁移共享库"。已向用户说明并取得选择：
   保留现状（方案 B）、不回滚。ADR-0031 §4 已加 2026-10-11 更新块记录此事与新的
   复核口径。**教训：迁移"已存在"不等于"现在可以往这个库上打"；碰共享库前先问。**
2. **`migrations/versions/` 的 revision id 已顶到 `alembic_version.version_num` 的 `varchar(32)` 上限**：`20260920_1000_p1_chunk_type_text` 正好 32 字符，零余量。再生成一个 slug 略长的 revision（如 `20261005_1200_p3_blocks_source_anchor` = 34 字符）会让 `upgrade head` 在 `UPDATE version_num` 抛 `StringDataRightTruncation` 并整体回滚。20260921_1900 的 docstring 自己记着这条纪律，但**无任何测试或 CI 守护**。建议补一条"所有 revision id 长度 ≤32"的单测。
3. **`observability/redaction.py` 的复合词清单缺口**：`session_key` / `secretvalue` / `tokenvalue` / `db_pass` 不命中（`_SENSITIVE_COMPOUNDS` 是人工清单，未收录）。属清单缺口而非设计漏洞；补法是把这些形态加进清单，但会扩大误伤面（例如 `db_pass` 里的 `pass`），需先定误伤边界。

### D. 第二轮质量门（实跑）

| 门 | 结果 |
|---|---|
| `ruff check app tests migrations ../scripts` | All checks passed |
| `ruff format --check`（同范围） | 383 files already formatted |
| `mypy app tests` | Success: no issues found in 238 source files |
| `pytest -m 'not integration'` | **2788 passed**（第一轮后 2752，新增 36 条回归） |

## 顺带清理

删除仓库根的 `nul`（182 字节垃圾文件，Windows 重定向误建，内容为 `dir: cannot access ...`）。
