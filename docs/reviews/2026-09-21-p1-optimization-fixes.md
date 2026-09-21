# 优化机会修复记录（O-15 / O-02 / O-01 / O-11 / O-16~O-18 / O-19 / O-20 / O-25，2026-09-21）

> 修复对象：[2026-09-21 优化机会审查](./2026-09-21-p1-optimization-opportunities.md)（O-01 ~ O-27）。
> 按审查 §7 的建议顺序执行：**O-15 → O-02 → O-01 → O-11 → O-16/17/18 → O-19/20/25**。
> 未做的项（O-03 ~ O-10、O-12 ~ O-14、O-21 ~ O-24、O-26、O-27）见 §4，都写清了"为什么先不做"。
>
> 一处新增实测（本次修复过程中发现，不在原审查清单里）：**DB 写侧每批约 236 ms**
> （upsert 203 ms + commit 33 ms，HNSW 建图主导），见 §3.1。

## 0. 运行记录

| 日期 | 代码版本 | 方法 | 一句话结论 |
|---|---|---|---|
| 2026-09-21 | `1113379`~`b191b8d` + 本记录所属提交 | 真样本 A/B（10 份 SEC 申报）+ 同进程旧实现对照 + 真库/真 API 实测 + 变异测试验证新断言 | 抽取层两处重复劳动已消（单遍解析省 38%、bbox 空转省 47%）；集成测试与覆盖率成为**会失败的门**；每批计量落盘并在第一次运行就暴露了 DB 写侧的真实代价 |

**全门复跑**（`python scripts/dev.py check`，四道门顺序执行）：

| 门 | 结果 |
|---|---|
| lint（`ruff check` + `ruff format --check`，app/tests/migrations/scripts） | All checks passed! / **118** files already formatted |
| 类型（`mypy`） | Success: no issues found in **104** source files |
| 单元 + 覆盖率（`pytest --cov=app`，带分支与阈值） | **540 passed**；**89.63%**（3429 stmts / 292 missed / 852 branches / 88 partial；`fail_under = 89` 达标，TOTAL 行四舍五入显示 90%） |
| 集成（`scripts/run_integration.py`） | **34 passed**（110.75 s）；库不可达时打印 SKIP 与原因 |

用例数变化：**495 → 540**（+45 单测）。覆盖率口径变化：行覆盖 91% → **分支覆盖 89%**（不是下降，是**换了更严的口径**，见 §3.7）。

## 1. 逐项结果

| 编号 | 结论 | 关键改动 | 回归测试 |
|---|---|---|---|
| **O-15** | ✅ 修（并加严：`--require` 让"跳过"可以变成失败） | 新增 `scripts/run_integration.py`：TCP 探测（2 s）→ 可达则真跑并透传 pytest 退出码；不可达打印 SKIP + 原因（含 DSN 形态、**不含密码**）并退出 0；`--require` 时退出 1。接入 `dev.py check`（新任务 `integration`）与 `make check`（新目标 `test-integration`） | `tests/test_run_integration.py` 8 条：DSN 解析（含缺端口默认值）、**真起监听 socket 判可达**、关掉的端口判不可达且有原因、DSN 坏掉不抛异常、SKIP 文案含"这不是通过"、`mask_dsn` 不回显密码 |
| **O-02** | ✅ 修（+ 顺手消掉同样在 `iter_cells` 里的 O(行数²)） | `TableData._anchor_bbox_of` 先判 `cell_bboxes` 是否为空（HTML 路径恒空 → 直接返回 None）；`iter_cells` 把 `n_cols` 提到行循环外 | `tests/test_ingest_store.py` +2：用计数 dict 钉住"**不再遍历 spans**"、用计数 property 钉住"每表只读一次 n_cols"；既有跨度/bbox 语义断言不变 |
| **O-01** | ✅ 修（单遍解析，输出逐字段不变） | 新增 `app/ingest/html_pass.py`：`_FanOutParser` 把 `handle_starttag/endtag/data` 原样转发给两个收集器；`html_tables._TableCollector → TableCollector` 并抽出 `tables_from()`；`layout._HtmlBlockCollector → HtmlBlockCollector`；`parse_html_filing` 改走单遍 | `tests/test_ingest_html_pass.py` 7 条：脏样本（嵌套表 / 跨度继承 / 注释与 script 里的假 table / ix:header 抑制 / 实体引用 / 未闭合标签）上**逐字段等价**、跨度语义、空输入、无跨调用状态泄漏、**计数 `HTMLParser.feed` 恰好 1 次**（含"分别调用 = 2 次"的对照组，证明不是恒真） |
| **O-11 第 1 步** | ✅ 修（可计量；并借它量出新事实） | `EmbeddingResult` 加 `retries`；`_request_batch` 返回 `(payload, attempts)`；`run_ingest` 每批追加一行 JSONL（`--meter-log`，默认 `backend/var/embed-meter.jsonl`，只追加）；进度行改报真实批号（原先打的 `encoded.batches` 恒为 1） | `tests/test_run_ingest_verify.py` +3（字段齐备含三个耗时、JSON 可序列化且 ts 为带时区 UTC、**只追加不覆盖**）+ `tests/test_embedding_client.py` +2（重试记账 =1 / 无重试 =0） |
| **O-11 第 2 步** | ✅ 修（三个通道统一） | 新增 `app/utils/http_pool.py` 的 `SharedHttpClient`（懒加载 + 锁 + 幂等关闭）；embed / rerank / llm 三个客户端的 `close()` 从空实现接上；`main._shutdown_dependencies` 真的释放 | `tests/test_http_pool.py` 8 条（复用同一实例、关闭后可重建、幂等、**并发首用只建一个**、注入 transport 生效、超时生效）+ embed/rerank 各 2 条"多次调用只建一个 / 关闭后重建"（计数 `httpx.AsyncClient` 构造） |
| **O-16** | ✅ 修 | `db_session.ping()` 不再自己发 `SELECT 1`：连接池的 `pool_pre_ping` 已在取连接时探过 | `tests/test_db_session.py` 2 条：事件日志必须是 `["enter","exit"]`（**没有 execute**）、取连接失败必须抛出 |
| **O-17** | ✅ 修（映射 503 留作后续，需新错误码） | 新增 `DEFAULT_POOL_TIMEOUT_S = 10.0` + `FINTRACE_DB_POOL_TIMEOUT_S`（env 可配）+ lifespan 透传；日志带 `pool_timeout_s` | `tests/test_db_session.py` 3 条：显式传入且 `pool_pre_ping` 未被顺手丢掉、默认值远小于 SQLAlchemy 的 30 s、**小于随仓库发布的 `http.request_timeout_s`**（读 config.yaml，防"改了请求超时忘了看池超时"） |
| **O-18** | ✅ 修 | `cache/redis.py` 补 `socket_connect_timeout=2.0` / `socket_timeout=3.0`（与探针 2 s 对齐），两个常量带理由 | `tests/test_redis_client.py` 3 条：超时确实传给 `from_url`、既有选项（decode_responses / health_check_interval）未被挤掉、量级足够短（≤3 s / ≤5 s） |
| **O-19** | ✅ 修 | `handle_app_error` 里 `redact_mapping(error.details)` 的日志与响应**共用一次计算** | `tests/test_envelope.py` +1：计数 `redact_mapping` 必须恰好 1 次，同时响应里 details 仍在（没被顺手删掉） |
| **O-20** | ✅ 修 | 校验错误 `issues` 封顶 `MAX_VALIDATION_ISSUES = 20`，超出部分**显式报告** `issues_truncated`；日志与响应共用同一份 details | `tests/test_envelope.py` +2：60 条错误请求 → issues 恰好 20 且 `issues_truncated=40`；条数没超时**不出现**该字段（前端要能区分） |
| **O-25** | ✅ 修（三处，全部用变异验证） | ① 夹具补上 `embedding`（新增 `make_health_checks()` 作为唯一清单定义点，`make_registry` 同步）；② `enabled=false` 的用例改走**生产注册表**；③ 覆盖率打开 `branch = true` 并设 `fail_under = 89`，`check` 跑 `cov` 而不是裸 `test` | `tests/test_health.py`：加了"夹具 / 注册表必须覆盖**配置声明且应接线**的检查项（`rerank` 作为显式豁免）"与"禁用链路走生产注册表且原因来自禁用分支"；前者删 embed 接线即红、后者去掉 `enabled=` 传参即红 |

## 2. 关键实测数字（before → after）

### 2.1 O-01 单遍解析（10 份真实 SEC 申报，表/块逐字段一致）

| 样本 | 两遍（s） | 单遍（s） | 省 |
|---|---:|---:|---:|
| amzn-10k | 0.362 | 0.214 | 41% |
| gs-10k | 2.518 | 1.614 | 36% |
| jd-20f | 1.656 | 1.047 | 37% |
| ko-10k | 0.841 | 0.609 | 28% |
| nvda-10k | 0.441 | 0.285 | 36% |
| aapl-10k | 0.347 | 0.215 | 38% |
| baba-20f | 1.515 | 0.855 | 44% |
| jpm-10k | 2.883 | 1.894 | 34% |
| msft-10k | 1.467 | 0.780 | 47% |
| tsla-10k | 0.868 | 0.530 | 39% |
| **合计** | **12.898** | **8.042** | **38%** |

等价性：10/10 样本的 `tables` 与 `blocks` 与分别调用两个抽取函数**逐字段相同**（`TableData` / `BlockData` 是 dataclass，`==` 比全部字段）。

### 2.2 O-02 bbox 空转（同进程 A/B，GS 10-K，493 表 / 68,532 格）

| 实现 | 三轮耗时（s） | 均值 |
|---|---|---:|
| 旧（每格线性扫 spans） | 0.450 / 0.590 / 0.655 | 0.565 |
| 现（空 bbox 短路） | 0.253 / 0.335 / 0.306 | **0.298** |

覆盖格触发 `_anchor_bbox_of` 的次数：**32,869**（HTML 路径下这些扫描结果恒为 `None`）→ 现为 0 次。

### 2.3 O-11 固定开销（本机 timeit）

| 项 | 耗时 |
|---|---|
| `httpx.AsyncClient(timeout=60)` 构造+关闭 | **38.37 ms/次** |
| `ssl.create_default_context()` | 13.94 ms/次 |
| `redact_mapping`（50 条 issues） | 388.5 us/次 |

含义：检索路径每个查询要 `embed_query` + `rerank` 各建一次连接 ≈ **77 ms** 直接叠在交互延迟上；摄取一轮 160 批 ≈ 6 s。

## 3. 过程中发现的新事实

### 3.1 DB 写侧每批约 236 ms（原审查漏掉的一段）

第一次跑通计量就暴露：审查里写"DB 侧 0.2~0.6 ms/批"量的是 **SELECT**，
而 `upsert_embeddings` 才是大头。真跑（64 条 / 2 批）与隔离测量：

```text
真跑计量（embed-meter.jsonl）：
  batch 1: texts=32 chars=11495 prompt_tokens=3078 retries=0 api=0.769s db=0.494s wall=1.263s
  batch 2: texts=32 chars=11768 prompt_tokens=3239 retries=0 api=0.558s db=0.226s wall=0.784s

隔离测量（32 条，事务内 upsert 后 rollback）：
  build_embedding_rows  0.1 ms
  upsert_embeddings   203.2 ms   ← HNSW 建图
  commit               33.2 ms
```

按 160 批外推：DB 写侧 ≈ 38 s，与 API 的 ≈ 110 s 同量级（原判断"本地 CPU 只占 2.2%"依然成立，但 **DB 写侧不在那 2.2% 里**）。
候选优化（未做，见 §4）：批量导入期间降低 `hnsw.ef_construction`，或先装数再建索引。

### 3.2 变异测试：两条新断言都真的会红

新写的断言必须被证明"不是恒真"（本项目"假安全感"口径）。两个变异：

| 变异 | 预期 | 实测 |
|---|---|---|
| 去掉 `checks.py` 的 `enabled=check_cfg.enabled` | 禁用链路用例变红 | ✅ 红（`assert <CheckStatus.FAILED> is <CheckStatus.SKIPPED>`） |
| 从 factories 删掉 `embedding` 接线（config.yaml 仍声明） | 夹具/注册表一致性用例变红 | ✅ 红（`配置声明了但注册表里没有（未接线）：['embedding']`） |

**过程中自己踩了一次同类坑**：第一版"夹具一致性"断言是拿**生产注册表的 names()** 做对照的 ——
删掉接线时生产集合同步变小，两边一起缩，测试照样绿。改成以"config.yaml 声明 − 显式豁免清单"为准后，
变异才被抓住。这条记在这里，因为它是 O-25 想防的那个病的原样复现。

### 3.3 集成门的口径（默认不硬失败的理由）

开发库是同网段机器、会休眠（2026-09-20 实测），硬失败会让日常检查不可用。
所以默认策略是**显式跳过**：打印 SKIP 与原因、退出 0；CI / 发布前用
`python scripts/run_integration.py --require` 让它失败。**跳过不等于通过**已写进 README 与输出文案。

## 4. 仍未做 / 留给后续

| 编号 | 现状 | 为什么现在不做 / 什么时候做 |
|---|---|---|
| O-03 格级重复归一化 | 未做 | 需要引入"单元格视图"（一次算 norm_text / value_num / CellKind 供 quality、列范围、落库、切片共用），属结构性改动，建议单独一轮（收益：本地 CPU 0.3~0.5 s/份 GS 级文档） |
| O-04 落库内存 36 MB/文档 | 未做 | 按表分批 `execute` 可把峰值降到最大单表（本次 ≈3.6 MB）；改动小但会动事务/批次边界，建议与 O-03 一起做 |
| O-05 ~ O-10 其余重复计算 | 未做 | 都是长尾（`header_path_levels` 2.00×、`table_text` 1.43×、`looks_like_header_row` 两遍 parse、`_enrich_table` 3 次 normalize、`_split_path` 按格重算、PDF 每块两遍 BlockData）—— 随"谁先碰这块代码"顺手做 |
| O-12 重复文本 13.1% | 未做 | 需要"先扫一遍建映射"的两趟做法，且依赖 O-14；另需确认供应商对同输入返回逐位相同向量 |
| O-13 `batch_size` 放大 | 未做 | **必须先向供应商确权单请求上限**（实测每批 3,078 tokens，bge-m3 上限 8,192）；放大后 commit 粒度同步变粗，要与"断点续跑"一起定 |
| O-14 排序键在文档内退化为随机 UUID 序 | 记录 | 改排序键要新列/迁移；与 R-16 的游标索引耦合，建议 P4 任务编排时一并定 |
| O-21 ~ O-24 低优先项 | 未做 | 磁盘检查 TTL、访问日志脱敏复用上下文、SSE 背压、`ConfigManager.get` 走属性链（**明确不加缓存**） |
| O-26 / O-27 测试与脚本重复 | 部分 | 本次已顺手做掉两处（`count_async_client_constructions` 上移 conftest；`make_health_checks` 成为唯一清单）；其余（两份 integration `session` 夹具、27 处手工 `reset_config()`、4 份 check 脚本框架、`dev.py` 混用解释器）留作小 PR |
| §3.1 DB 写侧 236 ms/批 | 记录 | 需先做一次"关索引批量导入 vs 现方案"的 A/B（含建索引时间），再决定是否改导入流程 |
| O-17 的 503 映射 | 未做 | 把池等待超时映射成 `DatabaseUnavailableError`/503 需要**新增错误码**（对外契约变更），要单独拍板 |

## 5. 提交清单（本次 6 个 commit）

| commit | 内容 |
|---|---|
| `2be64b7` | fix: 集成测试进自动门 —— 库可达就真跑，不可达显式 SKIP（O-15） |
| `bc943e6` | perf: 表格覆盖格的 bbox 查找短路 —— HTML 路径不再空转扫 spans（O-02） |
| `1113379` | perf: HTML 单遍解析 —— 同一份字符串不再被两个 HTMLParser 各解析一遍（O-01） |
| `9515e54` | perf: 向量化可计量 + 三个模型通道连接池复用（O-11 第 1、2 步） |
| `b191b8d` | fix: 就绪探针只打一条语句 + 连接池等待显式化 + Redis socket 超时（O-16/17/18） |
| 本记录所属提交 | fix: 错误路径脱敏只算一次 + 校验错误封顶 + 三处假安全感（O-19/20/25） |

## 6. 复跑方法

```bash
cd backend
# 四道门一次跑完（含覆盖率阈值与集成测试）
python ../scripts/dev.py check          # 或 make check

# 单独复跑
.venv/Scripts/python.exe -m pytest --cov=app --cov-report=term        # 覆盖率（fail_under=89）
.venv/Scripts/python.exe ../scripts/run_integration.py                # 集成（不可达会 SKIP）
.venv/Scripts/python.exe ../scripts/run_integration.py --require       # 严格模式
.venv/Scripts/python.exe -m pytest tests/test_ingest_html_pass.py -v   # O-01 等价性与"只有一遍"
.venv/Scripts/python.exe -m pytest tests/test_health.py -k fixture -v  # O-25 的一致性断言

# O-01 的真实样本复跑（10 份申报，逐字段比对 + 计时）
.venv/Scripts/python.exe - <<'PY'
import time
from pathlib import Path
from app.ingest.html_pass import extract_tables_and_blocks
from app.ingest.html_tables import extract_tables
from app.ingest.layout import html_blocks
for path in sorted(Path("var/samples").glob("html*/*.htm")):
    html = path.read_text(encoding="utf-8", errors="replace")
    fused_tables, fused_blocks = extract_tables_and_blocks(html)
    assert fused_tables == extract_tables(html) and fused_blocks == html_blocks(html), path.name
    print(path.name, "一致", len(fused_tables), len(fused_blocks))
PY

# O-11 的每批计量（真跑会调用 API；--max-vectors 控制成本）
.venv/Scripts/python.exe ../scripts/run_ingest.py --sample gs-10k --stage embed --max-vectors 64
cat var/embed-meter.jsonl | tail -3
```

> 本次的临时探针（O-01 等价性/计时、O-02 同进程 A/B、计量真跑）**未入库**，用完已删；
> 上面的内联片段是可复跑的最小版本。若要长期保留，建议做成 `scripts/` 下的正式探针。
