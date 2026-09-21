# 当前阶段代码优化机会审查（2026-09-21）

> **性质：优化机会审查（只读）。** 不回答"哪段算法写错了"，只回答"哪里的代价可以更低"。
> - 缺陷类审查见 [2026-09-21 检索链路审查](./2026-09-21-p1-p3-retrieval-chain-code-review.md)
>   （R-11 ~ R-20 已全部修复，本文**不重复报**）；
> - 已知缺口见 [TODO.md](../../TODO.md)（pg_jieba / 跨页表格 / 单位继承 / 质量闸门文字截断 /
>   嵌套表宿主行 / data_col_range）—— 本文也不重复。
>
> **一句话结论**：本地 CPU 侧有三处可量化的重复劳动（同一份 HTML 解析两遍占 parse 的 68%、
> 32,869 次注定返回 `None` 的 span 扫描、同一格文本被反复归一化 1.5~2 倍），
> 但**整条摄取链的墙钟由 embedding API 决定 —— 本地 CPU 只占 2.2%**；
> 基础设施侧有 6 处固定开销或风险（其中"集成测试不在任何自动门里"最该先处理）；
> 测试与脚本侧有 3 处"门看起来在跑"的假安全感。

## 0. 运行记录

| 日期 | 代码版本 | 方法 | 一句话结论 |
|---|---|---|---|
| 2026-09-21 | `6e6c7e2`（工作区干净） | 真样本实测（`backend/var/samples/html-new/gs-10k.htm` 9.6 MB）+ 计数器 monkeypatch + cProfile + tracemalloc + timeit + 开发库只读 SQL + 10 次真实 embedding 请求 | 抽取层 68% 的 parse 时间花在"同一份 HTML 被解析两遍"；本地 CPU 占一次完整摄取 2.2%（embedding 才是主项）；基础设施 6 处固定开销/风险；测试侧 3 处假安全感 |

**本次审查对外发出的请求**：10 次真实 embedding 请求（2 次探路 + 8 次串行序列，每次 32 条真实切片、
约 3k tokens），用于量化"每批 0.7 s / 历史记录 4.62 s"的差异。除此之外**全部只读**：
探针脚本未入库（按只读审查约定用完即删），未改任何生产代码，未写开发库。

## 1. 清单（按"影响面 × 收益"排序）

| 编号 | 优先级 | 位置 | 一句话 | 影响面 | 本次实测收益 |
|---|---|---|---|---|---|
| O-01 | **高** | `ingest/parser.py:163-174` | 同一份 HTML 被 `extract_tables` 与 `html_blocks` 各解析一遍 | 每份 HTML 摄取 | parse 的 **68%**（1.692 s / 2.484 s） |
| O-02 | **高** | `ingest/models.py:282-290` | `_anchor_bbox_of` 线性扫 spans，而 HTML 路径结果**必为 None** | 每格（落库） | 32,869 次空转调用 |
| O-03 | 中高 | `ingest/normalize.py` + 4 处消费方 | 同一格文本跨阶段被归一化/解析 1.5~2 倍 | 每格 | `normalize_text` 249k 次、`parse_number` 108k 次 |
| O-04 | 中 | `ingest/store.py:309-328` | 落库前把全文档行握在手里 | 每次落库（内存） | 峰值 **36.0 MB** / 68,532 格（525 B/行） |
| O-05 | 中 | `ingest/store.py:111` + `chunking/tables.py:109` | `header_path_levels` 每表算两次 | 每次落库 | 986 / 493 表 = **2.00×** |
| O-06 | 低中 | `ingest/quality.py:126` + `header.py:278` | 全表文本 `table_text` 每表重建 1.43 次 | 每表 | 706 / 493 = 1.43× |
| O-07 | 低 | `ingest/header.py:76-83` | 数据行最多两遍 `parse_number` | 每表前 8 行 | 代码级确认 |
| O-08 | 低 | `ingest/parser.py:143-149` | 同一段 hint 被 3 个 `detect_*` 各归一化一次 | 每表 | 3× → 可 1× |
| O-09 | 低 | `chunking/tables.py:125-140` | 列路径按格重算（本可每表一次） | 每格（切片） | 46×27 表 → 360 次 `_split_path` |
| O-10 | 低 | `ingest/layout.py:226-243` | PDF 每块构造两遍 `BlockData` | PDF 回退路径 | 代码级确认 |
| O-11 | **高·待确权** | `embed/client.py:148-155` + `run_ingest.py:204-218` | 向量化严格串行 + 每批新建 `AsyncClient` | 整条摄取墙钟 | 实测 0.63~0.81 s/批；**历史记录 4.62 s/批 未复现** |
| O-12 | 中 | `run_ingest.py:210-214` | 相同文本重复送 API | 请求数 + token | gs **667/5,092 = 13.1%**；全库 850/11,586 = 7.3% |
| O-13 | 中 | `config.yaml:124` + `embed/client.py:140-143` | `batch_size=32` 未与供应商上限对齐 | 请求数 | 每批实测 3,078 tokens（≈上限的 38%） |
| O-14 | 低 | `db/models/chunks.py:46,98` | 排序键在文档内退化为随机 UUID 序 | 去重/打包/排查 | 6/6 文档 `distinct(created_at)=1` |
| O-15 | **中** | `pyproject.toml:145`、`.pre-commit-config.yaml:58`、`Makefile:121`、`scripts/dev.py` | 集成测试**不在任何自动门里**，README 却列为质量门 | 回归保护 | 4 处命令证据 |
| O-16 | 中 | `db/session.py:50` + `:120-124` | `/readyz` 每次打两条 `SELECT 1` | 每个就绪探针 | 代码级确认 |
| O-17 | 中 | `db/session.py:45-53` | 连接池无 `pool_timeout`（默认 30 s）与 300 s 请求超时错配 | 每请求（容量） | 代码级确认 |
| O-18 | 中 | `cache/redis.py:62-67` | Redis 无 socket 连接/读超时 | 每请求 + 探针 | 代码级确认 |
| O-19 | 中 | `api/middleware/errors.py:127,135` | 错误 `details` 被脱敏两遍 | 每次错误响应 | 单次 **388.5 us**（50 条 issues） |
| O-20 | 中 | `api/middleware/errors.py:148-159` | 校验错误条数无上限（请求体可控） | 错误路径（风险） | 7.8 us/条（由 O-19 推算） |
| O-21 | 低中 | `health/checks.py:134-171` | 磁盘检查每次 `to_thread`，且 `wait_for` 停不掉线程 | 每个就绪探针 | **580 us/次** |
| O-22 | 低 | `api/middleware/trace.py:128-144` | 访问日志固定成本（脱敏 + 序列化 + 两次上下文） | 每请求 | 74 us/请求（侦察实测，未独立复核） |
| O-23 | 低 | `observability/sse.py:35-66` | 每帧递归脱敏，且无背压原语 | 每 SSE 帧 | **7.6 us/帧** |
| O-24 | 低 | `config/manager.py:175-177` | `get()` 每次全树 `model_dump` | 启动/按调用方 | **10.47 us/次**（`model_dump` 占全部） |
| O-25 | 中 | `tests/test_health.py:294-302`、`tests/conftest.py:56-89`、`pyproject.toml:157` | 三处假安全感：断言自己的桩 / 夹具少一项检查 / 覆盖率无分支无阈值 | 门的可信度 | 代码级确认 |
| O-26 | 低中 | `tests/*integration*.py`、`tests/test_health.py` 等 | 夹具逐字重复、27 处手工 `reset_config()` 无常驻兜底、同一样本解析 3 次、2 处恒真断言 | 维护 + 偶发失败 | 见 §5 |
| O-27 | 低 | `scripts/check_*.py`、`smoke.py`、`dev.py` | 4 份 `check()/_report()` 框架、2 份判据常量、client 装配二次实现、解释器混用 | 维护 | 约 80~115 行重复 |

---

## 2. 抽取与落库层（本地 CPU）

### O-01 [高] 同一份 HTML 被完整解析两遍

**位置**：`app/ingest/parser.py:163-174`（`parse_html_filing`）→ `html_tables.py:200 extract_tables`
（内部 `_TableCollector().feed(html)`）与 `layout.py:163 html_blocks`（内部
`_HtmlBlockCollector().feed(html)`）；两个收集器互不知道对方存在。

**现象**：同一份 9.6 MB 字符串被两个独立 `HTMLParser` 按字符回调完整词法解析两遍。

**实测证据**（本次，`gs-10k.htm`）：

```text
extract_tables 单跑       0.914 s  → 493 表
html_blocks   单跑       0.779 s  → 3719 块
两者相加                 1.692 s   占全量 parse（2.484 s）的 68%
cProfile（parse_html_filing，tottime 第 1）：
  200266 次  html/parser.py:426(parse_starttag)  tottime 1.697 s
  1760408 次 re.Pattern.match                    tottime 1.391 s
```

> 同一份样本的 parse 全量在多次运行间为 **1.9 ~ 2.5 s**（缓存/负载抖动）；
> 上面的比例是**同一次运行内**的三项相除，不受该抖动影响。绝对耗时本身也不稳定，
> 引用时以"两遍解析 ≈ 单遍的两倍"这个结构事实为准。

复跑（`cd backend`，本次命令简写）：

```bash
.venv/Scripts/python.exe -c "
import time; from app.ingest.html_tables import extract_tables; from app.ingest.layout import html_blocks
h=open('var/samples/html-new/gs-10k.htm',encoding='utf-8',errors='replace').read()
for f,n in ((extract_tables,'tables'),(html_blocks,'blocks')):
    t=time.perf_counter(); r=f(h); print(n, round(time.perf_counter()-t,3),'s', len(r))"
```

**影响面**：每份 HTML 申报摄取的本地 CPU（GS 级约 1.7 s，PDF 路径不受影响）。
注意它**不是摄取墙钟的主项**（见 O-11）：本地 CPU 合计占一次完整摄取 2.2% —— 但它是
`parse_document` 单独调用（探针脚本、P2/P3 离线任务、未来的重新解析）的 100%。

**建议改法**：一次 `feed` 挂两个收集器（或合并状态机）。**这不是纯机械改动**：
tables 与 blocks 是下游契约（`table_cells` / `blocks` / `chunks` 全量重建），
必须用 golden 测试逐字钉住两份输出与改前一致，再谈合并。

### O-02 [高] `_anchor_bbox_of` 的 32,869 次注定无果的扫描

**位置**：`app/ingest/models.py:282-290`（`TableData._anchor_bbox_of`），调用点
`models.py:266-267`（`iter_cells`）；`cell_bboxes` 只在 PDF 路径被填充
（`html_tables.extract_tables` 不产 bbox）。

**实测证据**（本次）：GS 493 张表里 `cell_bboxes` 非空的 **0 张**，但
`_anchor_bbox_of` 被调用 **32,869 次**；每次都在 `self.spans.items()` 上线性扫描寻找 anchor。

**影响面**：`store_document` → `build_cell_rows` 的每格路径；覆盖格（colspan/rowspan）比例
越高越放大（GS 覆盖格占比近半）。纯浪费，且结果恒为 `None`。

**建议改法**：① 一行短路 —— `if not self.cell_bboxes: return None`（HTML 路径直接归零）；
② 要更彻底就在 `TableData` 里预建 `covered(r,c) → anchor(r,c)` 索引，把 O(covered×spans) 降为 O(1)。
① 已能拿到绝大部分收益，且不改任何语义。

### O-03 [中高] 同一格文本被反复归一化/解析

**位置**：`quality.py:139-163`（`compute_quality`）、`models.py:219-248`
（`numeric_column_counts` / `data_col_range`）、`store.py:124-125`（`build_cell_rows`）、
`normalize.py:205-222`（`classify_cell`）、`chunking/tables.py:132`（`chunk_table`）。

**现象**：`parse_number` 内部要 `normalize_text`（NFKC + 两条正则）再建 `Decimal`；
而同一个格的文本被 quality 判定、列范围统计、落库 `value_num`、`value_type`（内部又
`is_blank`→`normalize_text` + `parse_number`）、切片共 4~5 处各算一遍。

**实测证据**（本次计数器，GS 一份文档 / 68,532 格）：

```text
parse 阶段：      normalize_text 141,404 次（2.06× 格数）  parse_number 24,897 次
build_cell_rows： normalize_text 107,850 次（1.57× 格数）  parse_number 83,448 次（1.22× 格数）
```

**影响面**：本地 CPU（GS 级约 0.3~0.5 s），随格数线性放大；**并且它是 O-05/O-06 之外的
"另一层重复"** —— 即便把 O-05/O-06 修掉，格级归一化仍是重复的。

**建议改法**：引入一次性的"单元格视图"（`(row,col) → (norm_text, Decimal|None, CellKind)`），
quality / 列范围 / 落库 / 切片都从它取，而不是各自重算。范围较大，建议与 O-01 分开做。

### O-04 [中] 落库内存峰值 36.0 MB / 68,532 格

**位置**：`app/ingest/store.py:309-328`（三条 `rows` 列表 + 六次 `execute(insert(...), rows)`）。

**实测证据**（本次 tracemalloc，完全模仿 `store_document` 的持有方式）：

```text
68532 格 → cell_rows 68532 行 / chunk_rows 3720 行
当前持有 36.0 MB，峰值 36.0 MB（525 B/cell_row）
```

**影响面**：单文档峰值内存；JPM 级（约 12 万格）外推 ≈63 MB，再加 SQLAlchemy 绑参构造。
**建议改法**：按表（或每 N 行）分批 `execute`，峰值降到最大单表量级（本次最大单表 ≈3.6 MB）。
注意别退回"逐行 `session.add()`"（既有代码刻意避开了它）。

### O-05 / O-06 / O-07 / O-08 / O-09 / O-10 [低~低中] 其余重复计算

| 编号 | 实测 | 建议 |
|---|---|---|
| O-05 | `header_path_levels` **986 次 / 493 表 = 2.00×**（`store.py:111` 与 `chunking/tables.py:109`） | 在 `TableData` 上缓存一次（或 `build_chunk_rows` 接受已算好的 levels） |
| O-06 | `table_text` **706 次 / 493 表 = 1.43×**（`quality.py:126` 与 `header.py:278` 各拼一次全表文本） | 拼接结果挂到 `TableData`；封面签名只需前若干行，可加行窗口（需实测不误伤） |
| O-07 | `header.py:76-83`：`all(parse_number(c) is None ...)` 之后又 `[parse_number(c) for c in texts]` | 复用第一次结果；影响仅表头前 8 行，属长尾 |
| O-08 | `detect_unit_scale` / `detect_currency` / `detect_period_hint` 各自 1 次 `normalize_text`（源码确认），而 `parser.py:143-149` 传的是同一段 hint | 归一化一次后传 `*_normalized` 变体 |
| O-09 | `chunk_table(46 行 × 27 列)` → `_split_path` 调用 **360 次**（列路径是每表常量） | 进循环前 `{col: _split_path(levels[col])}`；`row_sections/seen_periods` 用 set |
| O-10 | `layout.py:226-243` 每块先建 `order_index=0` 的 `BlockData`，收尾再复制成新对象 | 就地赋 `order_index`（PDF 回退路径，未实测耗时） |

---

## 3. 向量化链路（摄取墙钟的主项）

### O-11 [高·需先确权] 串行请求 + 每批新建 client

**位置**：`app/embed/client.py:148-155`

```python
async with httpx.AsyncClient(timeout=self._timeout_s, transport=self._transport) as client:
    for batch in batches:
        payload = await self._request_batch(client, batch)   # 批间零重叠
```

配合 `scripts/run_ingest.py:204-218`（每批只传 `batch_size=32` 条 → 内部 `batches` 恒为 1）。

**实测证据（本次，10 次真实请求）**：

```text
1 条         墙钟 0.57 s（客户内计 0.45 s，162 tokens）
32 条        墙钟 0.67 s（3078 tokens）
连续 8 批（每批 32 条真实切片，串行）：
  A 每批新建 client：0.81 / 0.76 / 0.74 / 0.73 s
  B 复用同一 client：1.30 / 0.92 / 0.76 / 0.63 s     ← 差异落在抖动内
httpx.AsyncClient(timeout=60) 构造+关闭：38.37 ms/次（timeit，本机）
```

**与历史记录的矛盾（必须先解决再谈并发）**：审查记录里那次向量化是 **734.6 s / 约 160 批
≈ 4.62 s/批**；本次实测**同一模型、同样 32 条一批，只有 0.63~0.81 s/批**（差 6.6×）。
按今日实测，同一份 5,092 片文档 ≈ **112 s**。差异未定位，可能的解释是那次的**持续负载下
被服务端限速/排队**（8 批太短，测不到稳态）——若成立，**加并发不但无效还可能更糟**。

**影响面**：整条摄取链的墙钟（本地 CPU 只占 2.2%）；对检索路径是每查询 2 次建连
（`embed_query` + `rerank`）≈ 77 ms 白付。

**建议改法（按确定性排序）**：

1. **先补计量**：把 `(批序号, 条数, 字符数, prompt_tokens, elapsed_s, HTTP 状态, 重试次数)`
   落成 JSONL（`EmbeddingResult.elapsed_s` 现在被 `run_ingest` 丢掉），跑一份完整文档，
   才能把 4.62 s/批 拆成"服务端推理 / 网络 / 限速等待"。**没有这一步，并发是猜的。**
2. **确定的小赢**：client 生命周期提到进程级（lifespan 建、close 关），检索路径每查询省
   ~77 ms（实测构造 38.4 ms/次）；这一项不依赖任何确权。
3. **并发化**：确权能用（例如半份文档 A/B：串行 vs `Semaphore(3)` 流水线，比总墙钟与 429 次数）
   再上。注意**语义代价**：`AsyncSession` 不能并发复用，需 K 个独立 session，且
   "每批一个 commit"的检查点粒度会从 32 变 K×32（崩溃后重算窗口变大，断点续跑仍然成立）。

### O-12 [中] 相同文本重复送 API（13.1% @gs）

**实测证据（本次，开发库只读 SQL）**：

```text
全库：   11,586 行 / 10,736 唯一文本 → 重复 850 行（7.3%）
gs-10k：  5,092 行 /  4,425 唯一文本 → 重复 667 行（13.1%）
退化 intro 片：'报表附注表。' × 280（6 字符）；intro 合计 835 条 / 平均 53 字符
```

**影响面**：请求数（按今日 0.7 s/批计，gs 约省 13% ≈ 15 s；若稳态真为 4.62 s/批则省 ~95 s）；
token 只省约 1.7%（重复文本偏短）。**附带收益**：少往 HNSW 里塞 280 条无信息向量（R-11 的候选集压力）。

**建议改法**：按 `md5(text)` 归组，只编码唯一文本、把同一向量扇出到各 `chunk_id` 的 upsert 行。
两点注意：① 跨窗口的重复（`报表附注表。`×280 散落在文档内随机序里）需要"先扫一遍建映射"的两趟做法；
② 需确认供应商对同输入返回逐位相同的向量（否则同一文本在不同批次会得到不同向量）。

### O-13 [中] `batch_size=32` 与供应商上限的关系没人验过

**实测证据**：每批 32 条实测 **3,078 prompt_tokens**（32 条真实切片、11,495 字符）；
bge-m3 单请求上限是 8,192 token → 当前只用了约 38%。`config.yaml:124` 的注释只写"折中"，无出处。

**建议改法**：先发一次 64 / 128 条的测试请求确权（200 / 400），再决定是否放大。
放大后请求数近似减半，但**检查点粒度同步变粗**（一请求一 commit），
要拆开"API 批大小"与"commit 粒度"两个旋钮才没有这个代价。

### O-14 [低，记录] 排序键在文档内退化为随机 UUID 序

**实测证据**：6 份文档 `count(DISTINCT created_at)` **全部 = 1**（`store_document` 在一个事务里
插入整份文档，`server_default func.now()` 同值）→ `ORDER BY created_at, chunk_id` 在文档内
实际按随机 `chunk_id` 排。

**影响**：R-16 游标的"顺序可复现"只在**跨文档**成立；文档内批次是随机分区 →
O-12 的两趟去重、按类型做 token 打包、按插入序排查"某批为什么慢"都受影响。
**不属缺陷**（游标本身工作正常），记缺口：改排序键要新列/迁移，建议与 P4 的任务编排一起定。

---

## 4. 基础设施（每请求固定开销与容量风险）

### O-15 [中] 集成测试不在任何自动门里，README 却把它列为质量门

**证据（4 处命令）**：

```text
backend/pyproject.toml:145   addopts = "-q --strict-markers -m 'not integration'"
.pre-commit-config.yaml:58   pytest -q -x --no-header -m "not integration"
Makefile:121                 test: cd backend && pytest        ← 继承 addopts
scripts/dev.py（check 任务） 走 pytest，同样继承
README.md:270                | 集成测试 | pytest（-m integration，需要真实 PostgreSQL） | 34 passed |
```

**影响**：向量通道最有价值的行为（anti-join 挑待办、`ON CONFLICT` 幂等、HNSW 可用性、
级联删除、R-16 游标不重不漏）**只在有人手动敲命令时才被验证**。README 的数字由此变成
手工维护项 —— 与本仓库 R-07 的教训同型（数字漂移）。

**建议改法（二选一，别两不做）**：① 给 `make check` 加一步"真库可用则跑集成、不可用则显式
打印跳过原因"（跳过必须可见，不能静默）；② 或把 README 该行改口径为"需手动执行，
最近一次实测 34 passed（日期）"。**①优先**，因为它是唯一能拦住回归的形态。

### O-16 [中] `/readyz` 每次打两条 `SELECT 1`

**位置**：`db/session.py:50`（`pool_pre_ping=True`）+ `:120-124`（`ping()` 里再显式 `SELECT 1`）。

**现象**：`engine.connect()` 从池里取连接时已触发 pre-ping（对 asyncpg 也是 `SELECT 1`），
紧接着又显式打一条 —— 就绪探针每次两条往返（k8s 多副本按秒探活时是纯开销）。

**建议改法**：探针里只留 `engine.connect()` 或只保留显式查询，二选一；
顺带在压测里量一次 `pool_pre_ping` 对**业务请求**的增量（每次取连接 +1 RTT，
本地 0.2~1 ms、跨机房 1~5 ms）——那是刻意的可靠性取舍，但要知情。

### O-17 [中] 连接池无 `pool_timeout`，与 300 s 请求超时语义错配

**位置**：`db/session.py:45-53`（只设 `pool_size=10` / `max_overflow=5` / `pre_ping` / `recycle`）。

**影响**：池上限 15；慢查询把连接占满后，第 16 个请求按 SQLAlchemy 默认**静默等 30 s**
再抛 `TimeoutError`，而客户端按 `http.request_timeout_s=300` 才看到 504 ——
表现为"偶发 30 s 卡顿"而不是可解释的错误。

**建议改法**：显式 `pool_timeout`（5~10 s），并把池等待超时映射成
`DatabaseUnavailableError` / 503（而不是 500）。

### O-18 [中] Redis 无 socket 超时（可选加速层能拖住请求）

**位置**：`cache/redis.py:62-67`（`from_url` 只给 `encoding` / `decode_responses` /
`health_check_interval`）。**影响**：Redis 变黑洞（SYN 无响应）时，`ping()` / `get_json` 挂到
OS 级超时（分钟级），而 Redis 被定位成"可选加速层"，本应快速降级；就绪侧因
`health.timeout_s=2.0` 一律报"检查超时"，把"认证失败 / 连不上"这些有用的原因丢掉。
**建议改法**：`socket_connect_timeout≈1~2 s`、`socket_timeout≈1~3 s`。

### O-19 [中] 错误响应的 `details` 被脱敏两遍

**位置**：`api/middleware/errors.py:127`（进日志）与 `:135`（进响应信封）各调一次
`redact_mapping(error.details)`。**实测**：`redact_mapping(50 条 issues)` = **388.5 us/次**
（本次 timeit）→ 每次错误响应白付约 190~390 us。**建议**：算一次存局部变量。

### O-20 [中] 校验错误条数无上限（请求体可控的 CPU 放大）

**位置**：`errors.py:148-155` 把 `error.errors()` 全量逐条构造成 `issues`，`:156-159` 交给日志
（出口再全量脱敏，约 7.8 us/条，由 O-19 推算）。**影响**：一个畸形 body 能把单次请求的
CPU 放大成 O(错误数)，且这条路径无需认证。**建议**：只保留前 N 条并显式报告被截断的数量
（既不丢定位信息也封顶成本）。

### O-21 ~ O-24 [低中~低] 探针与日志路径的固定开销

| 编号 | 本次实测 | 建议 |
|---|---|---|
| O-21 | 磁盘检查（含 `to_thread`）**580 us/次** | 加 5~10 s TTL（明确"可容忍的陈旧窗口"）；`resolve()` 移到启动期。注意 `registry.py:157` 的 `wait_for` **取消不了已提交的线程** —— 慢挂载上会不断误报超时并占用 executor |
| O-22 | 访问日志约 74 us/请求（**侦察实测，未独立复核**） | `ContextFilter` 已算好的上下文让 `JsonFormatter` 复用；或命中跳过路径时根本不进 logging |
| O-23 | `format_sse` **7.6 us/帧** | P4 生产端加**有界队列** + 满时降级（当前模块只产出字符串，无背压入口） |
| O-24 | `ConfigManager.get` **10.47 us/次**，其中 `model_dump(mode="json")` 10.64 us（即成本全在这里） | **不是缓存建议**（项目已裁决不加缓存）：把点号路径映射到 pydantic 属性链，或只 dump 命中的子树 |

---

## 5. 测试与工具链（假安全感与重复）

### O-25 [中] 三处"门看起来在跑"

1. **断言自己的桩**：`tests/test_health.py:294-302`

   ```python
   registry = make_registry(llm=CheckOutcome.skipped("已禁用"))   # 恒返回 skipped 的桩
   manager_ok = manager  # 保持引用，避免误删
   assert manager_ok is not None                                  # 恒真
   ```

   用例名叫 `test_disabled_llm_check_reports`，本意应是"配置 `llm.enabled=false` 时
   **默认注册表**把它注册为 SKIPPED"，但真正的生产路径
   （`health/checks.py:205-223` 的 factory + `enabled=check_cfg.enabled`）从未被约束
   —— 把 `enabled` 传参改坏，这条依然绿。

2. **夹具与生产不一致**：`tests/conftest.py:56-69` 的健康检查只有 database/redis/llm/disk
   **4 项**，而生产 `config.yaml` 与 `smoke.py:169` 是 **5 项**（含 embedding）
   → 所有端点测试跑在 4 项注册表上，`test_health.py:214` 断言的也是夹具而非生产配置。

3. **覆盖率不是约束**：`pyproject.toml:157-162` 无 `branch = true`、无 `[tool.coverage.report] fail_under`，
   且 `Makefile` 的 `check` 不含覆盖率 —— 91% 是展示数字，不是会失败的约束。
   对"以降级路径为卖点"的项目，行覆盖会把 `except` 分支的缺席藏起来。

### O-26 [低中] 测试夹具重复与全局状态泄漏

- 两份**逐字相同**的 `session` 夹具：`test_embedding_store_integration.py:76` 与
  `test_ingest_store_integration.py:55`（都不在 `conftest.py`，且 function 作用域 →
  每个用例 `init_engine` + `dispose_engine` 一次）。
- **27 处**手工 `reset_config()` 写在用例体末尾（`test_envelope` / `test_lifecycle` /
  `test_timeout` / `test_trace` / `test_health`）→ 断言失败时根本不会执行，脏单例留给下一个用例
  （`conftest.py` 开头自陈要避免的"顺序相关偶发失败"）；`test_lifecycle.py:112` 等还调了
  `init_engine` 而无 `dispose_engine`。**建议**：`conftest.py` 加 `autouse` yield 清理。
- `aapl-10k.htm` 在集成测试里被读取并解析 **3 次**（`test_ingest_store_integration.py:274/398/423`），
  其中 `:274` 那条**没有** `skipif` 保护 → 干净 checkout 上会假红。建议 module 级夹具解析一次。
- 恒真断言 2 处：`test_embedding_store_integration.py:359`（`assert doc_id_a` —— UUID 恒真）、
  `:570`（`assert count >= 0`）；`test_embedding_client.py:99` 用 `# pragma: no cover`
  把一个 `AssertionError` 分支从覆盖率里藏起来。

### O-27 [低] 脚本层的重复

4 份 `check()/_report()`/颜色常量（`check_llm.py:25-37`、`check_rerank.py:28-49`、
`check_embedding.py:33-60`、`smoke.py:40-52`）；2 份 `QUERY/RELATED/UNRELATED` 判据
（`check_embedding.py:42-47` 与 `check_rerank.py:36-41`，注释自称"同源"）；
`_rerank_client()` 与 `run_ingest.py:420-452` 逐行相同（注释也自陈"同源"）；
`dev.py:230-246` 的 smoke/llm/embedding/rerank/ingest 用 `sys.executable`，
而 lint/test/typecheck 用 `venv_python()` → 用系统 python 跑 `dev.py llm` 会 ImportError，
与 Makefile 同名目标行为分叉。约 80~115 行重复，其中"判据同源"与"装配同源"是**正确性**问题
（两份独立副本会悄悄分叉）。

---

## 6. 明确**不改**的地方（已核对，避免后人误优化）

- **落库没有 N+1、没有逐行 INSERT**：五张表都是 `insertmanyvalues` 批量
  （`store.py:293-332`）；幂等去重走 `file_hash` 唯一索引的单次 `session.scalar`（`store.py:234`）；
  事务边界在调用方（模块 docstring 的刻意约定）。
- **`ConfigManager.get()` 不加缓存**：项目已裁决（缓存会引入一整类失效 bug）。O-24 给的是
  "改成属性链"，不是缓存。
- **`pdf_tables.py` 的 `lines` + `text` 双策略全保留**：文档化的保真取舍。
- **游标的 `after=None` 形态更重**：迁移后不带游标走 `Index Scan + Nested Loop Anti Join`
  （91.4 ms / 46,318 buffers）vs 强制 Seq Scan 的 27.4 ms / 1,000 buffers —— 只在每轮第一批出现，
  已在 [R-16 独立复测](./2026-09-21-r16-cursor-independent-measurement.md) 记录为"不修"。
- **`scripts/` 与 `migrations/` 不在 mypy 范围**：README 已声明（TODO §6）。
- **文档数字手工维护**：除 O-15 外，README 的质量门表是手工对账，属已知机制。

## 7. 建议动手顺序

1. **O-15**（集成测试进自动门 / 或改口径）—— 它决定后面所有修复是否被防线看住，成本半天。
2. **O-02 + O-01**（抽取层最大两块重复劳动）—— O-02 是一行短路，先做；O-01 需 golden 测试配合。
3. **O-11 第 1、2 步**（落盘每批计量 → client 进程级复用）—— 先测量再谈并发；
   第 3 步（并发）在没有稳态延迟数据前不要动。
4. **O-17 / O-18 / O-16**（容量与超时语义）—— 都是几行配置，风险收益比高。
5. **O-19 / O-20 / O-25**（错误路径与门的可信度）—— 小改动，直接对应"假安全感"口径。
6. **O-12 / O-13**（token 层面的省钱项）—— O-13 先确权上限；O-12 与切片模板解耦后再做（别顺手动模板）。
7. 其余（O-03 ~ O-10、O-21 ~ O-24、O-26 / O-27）按"谁先碰这块代码谁顺手做"，不必专程开一轮。

## 8. 复跑方法（最小命令）

```bash
cd backend
# O-01 两遍解析       见 §2 O-01 的内联命令
# O-02 空转扫描       在 models.TableData._anchor_bbox_of 上加计数器，跑 parse_html_filing
# O-03 重复归一化     monkeypatch 各消费模块的 parse_number / normalize_text 计数
# O-04 内存峰值       tracemalloc 包住"把 build_cell_rows 结果全部 retain"的循环
# O-05/O-06/O-09      同上计数 header_path_levels / table_text / _split_path
# O-11~O-13           真实请求：1 条 / 32 条 / 连续 8 批，记录 elapsed_s 与 prompt_tokens
# O-14/O-12           开发库只读 SQL（DISTINCT md5(text)、DISTINCT created_at）
# O-15                grep -rn "not integration" Makefile .pre-commit-config.yaml backend/pyproject.toml scripts/dev.py
# O-24 / O-21 / O-23  timeit（见 §4 各条的实测数字）
# O-25                pytest -q --collect-only -k disabled_llm ; grep -n "checks" -A 8 tests/conftest.py
```

> 探针脚本按只读审查约定**未入库**（用完即删）。若要把 O-11/O-12 的计量长期留着，
> 建议做成 `scripts/` 下的正式探针（带日期命名），而不是留在 `backend/var/`。

---

## 附：本次审查的方法与边界

- **做了什么**：4 路只读侦察（抽取/落库、切片/向量化、基础设施、测试/工具链）+ 我自己的
  复现（计数器、cProfile、tracemalloc、timeit、真库只读 SQL、10 次真实 embedding 请求）。
  侦察给出的候选**没有直接采信**：本文所有数字都是本次在本机复现过的，或明确标注
  "代码级确认"（读代码即可判定）/"侦察实测未独立复核"。
- **被复核推翻的一处**：侦察报告称 `parse_number` 被调 145,255 次（2.1× 格数）；
  本次实测为 parse 阶段 24,897 + 落库阶段 83,448 = **108,345 次（1.58×）**，
  重复的主体是 `normalize_text`（249,254 次）而不是 `parse_number`。数值以本文为准。
- **未覆盖**：PDF 路径（O-10）只做代码级确认，未在 300+ 页样本上实测；
  真实 rerank 链路与 P3 检索接口尚未写代码，不在本次范围。
