# P1 摄取落库与任务状态验证（生产代码 × 目标实例）

- **日期**：2026-09-19
- **范围**：`app/ingest/store.py`（落库）、`app/db/models/jobs.py` + `ingest_jobs` 迁移、
  `TableData` 的两处接口补齐、`data_col_range` 语义修正
- **上一轮**：[P1 抽取层实现验证](./2026-09-19-p1-ingest-implementation-validation.md)（抽取层 × 5 份真实年报 × 1530 页）
- **目标实例**：`192.168.100.128`（PostgreSQL 16.15），迁移已执行

## 0. 一句话结论

L1 五张表从"建好但没人写"变成**有落库路径且实测可用**：真实年报（62 表 / 13632 格）
往返一致、重复上传幂等不重写、版本链正确；任务状态表 `ingest_jobs` 落地
（[ADR-0015](../adr/0015-ingest-job-state-table.md)）并验证了"同一文件只允许一个未结束任务"。
过程中**修正了一处会让下游落空列的语义**（`data_col_range`）与**两处接口缺口**
（原文保真、`header_path` 分级）。

## 1. 落库路径（`app/ingest/store.py`）

事务边界由调用方给（`session_scope()`），落库函数不 commit；五张表在同一事务里写。
实测（`-m integration`，全程回滚不留数据）：

| 检查项 | 结果 |
|---|---|
| 真实年报往返 | `aapl-10k`：62 张表 / 13632 格，落库计数与解析结果**逐项一致**；三大表都能按 `statement_kind` 用 SQL 查回来 |
| 幂等 | 同一份字节第二次落库返回 `created=False` 且 `doc_id` 相同，`documents` 只有 1 行、`tables` 不重复写 |
| 版本链 | 内容改动后带 `supersedes_id` 落库 → `version=2` 且 `supersedes_id` 指向旧版本；`supersedes_id` 指向不存在文档时**显式报错**（不是静默建新版本） |
| 逻辑坐标取值 | `(row_idx, col_idx)` 命中 `norm_text='364,980'` / `value_num=364980` / `header_path=['September 27, 2025']` |
| PDF 页 | 生成的 2 页 PDF 落出 2 行 `pages`（页码 1/2、宽高非零、`text_layer_ok=true`）；HTML 源**不落**占位页（`page_no=0`） |
| 单元格批量插入 | 13632 格一次事务写完（`insertmanyvalues`），不是逐行 `add()` |

## 2. 为此补的两处接口缺口

### 2.1 `raw_text` 原本存不下来（抽取时就被归一化覆盖了）

`grid` 存的是**归一化后**的文本，而 ADR-0012 要求 `raw_text` 保真 ——
弯引号那条教训（`stockholders’ equity` 匹配不上）正是靠"原文 vs 归一化文本"的对照
才复现出来的。全量存两份会让 12 万格的表内存翻倍（`models.py` 的既有顾虑），
所以改成**稀疏记录**：只记归一化**改写过的**格子（`TableData.raw_overrides`）。

实测改写比例：`aapl-10k` **6.5%**（886/13632 格）、`jpm-10k` **8.5%**（10900/128826 格）——
稀疏策略把开销从"翻倍"降到"几个百分点"。

### 2.2 `header_path` 之前是拼接串，而库里是 `text[]`

`build_header_paths` 返回 `"Years ended / September 27, 2025"`，
而 `table_cells.header_path` 是 `text[]`（ARCHITECTURE §5 的例子 `{流动资产,应收账款}`）。
拼接串再按 `" / "` 切回来有歧义（某一级本身可能含 `" / "`），所以新增
`header_path_levels()` 返回**分级**形式，落库用它；字符串形态保留给展示与切片文本。
实测产物：`['Years ended', 'September 27, 2025']`、
`['For the year ended March 31, 2025', 'Parent', 'RMB', '(in millions)']`。

## 3. 语义修正：`data_col_range` 改成**数值列**范围

ADR-0012 引入 `data_col_start/end` 的理由是"实测 18 列里只有 7 列有内容，
不存有效列范围，下游取数值列必然落空"。但实现取的是"首个/最后一个**有内容**的列"，
在真实表上退化（标签列与排版占位列被算进来）：

| 样本 | 有内容的列 | 数值列 | 旧范围 | 新范围 |
|---|---|---|---|---|
| `aapl-10k` 利润表 | `[0, 3, 4, 9, 10, 15, 16]` | `[3, 4, 9, 10, 15, 16]` | `(0, 18)` | `(3, 17)` |
| `msft-10k` 利润表 | `[0, 2, 3, 6, 7, 10, 11]` | `[2, 3, 6, 7, 11]` | `(0, 12)` | `(2, 12)` |
| `tsla-10k` 现金流量表 | `[0, 6, 7, 12, 13, 18, 19]` | `[6, 7, 12, 13, 18, 19]` | `(0, 20)` | `(6, 20)` |
| `jpm-10k` 资产负债表 | `[0, 6, 7, 9, 12, 13, 15, 18, 19, 20]` | `[6, 7, 12, 13, 18, 19]` | `(0, 21)` | `(6, 20)` |
| `baba-20f` 利润表 | 23 列有内容 | `[3, 7, 11, 13, 15, 19, 23, 27]` | `(0, 29)` | `(3, 28)` |

判据与质量闸门同源（`parse_number`），无数据列的表返回 `(0, 0)`。
**逐列选数据列**用 `numeric_column_counts()` —— 范围只给首尾，跨不过中间的空列。

> 已知粒度（已用测试钉住）：表头里的**纯年份**（`2024`）会被算成数值列。
> SEC 申报的 `September 27, 2025` 不受影响，A 股的 `2024` / `2024年` 形态会计入 ——
> 留给 TODO 5.1 的 A 股复测确认。

## 4. 任务状态表 `ingest_jobs`

决策与取舍见 [ADR-0015](../adr/0015-ingest-job-state-table.md)。实测的约束行为：

| 检查项 | 结果 |
|---|---|
| 同一文件只允许一个未结束任务 | 第二条 `pending`/`running` 插入被**部分唯一索引**拒绝（`IntegrityError`） |
| 已结束的任务不占槽位 | 前一条 `succeeded` 之后，新任务可正常插入（`attempt=1`、`progress={}`） |
| `progress` jsonb | `{"parse": {...}, "chunk": {...}}` 往返一致 |
| 非法 `status` | 被 CHECK 拦住 |

关键语义（写在 ADR 与模型 docstring 里，避免被误读成"可以从第 50 页接着解析"）：
**`parse` 阶段没有半份文档**（L1 一次写入、不可变），续跑的水位在 `chunk` / `embed`。

## 5. 迁移与实库状态

| 迁移 | 版本号 | 结果 |
|---|---|---|
| L1 五张表 | `20260919_1930_p1_l1_tables` | 已应用 |
| 任务状态表 | `20260919_2100_p1_ingest_jobs` | 已应用 |

`alembic check` 报 **"No new upgrade operations detected"**（模型与实库零漂移，含类型、
约束、索引条件与列注释）。集成测试全程回滚，五张表 + `ingest_jobs` 在测试后行数为 0。

## 6. 质量门

| 门 | 结果 |
|---|---|
| ruff（`app` + `tests` + `migrations` + `scripts`） | 通过 |
| mypy（`app` + `tests`） | 78 文件 0 错误 |
| 单元测试（默认套件，不依赖外部服务） | **333 passed**（+ 11 条 `integration` 默认不跑） |
| 覆盖率 | **90%**（2341 stmts / 232 missed） |
| `alembic check` | 零漂移 |

顺带修掉一处**门与文档不一致**：`integration` 标记的说明写着"默认不跑"，
但 `addopts` 里没有 `-m 'not integration'`，于是默认套件会去连真实数据库
（与"单测不依赖任何外部服务"这条原则冲突）。已补上，并验证 `-m integration` 能覆盖它。

## 7. 仍未做

- **chunker / BGE-M3 向量化 / 全文索引**（P1 剩下的主体）、
  `POST /documents` 与 `GET /documents/{id}/tables`、SSE 进度事件（表已就绪）
- 版面块切分（`blocks` 表已就绪但没有产出）
- 跨页合并（TODO 5.2）、A 股样本复测（TODO 5.1）、闸门的"文字截断"盲区（TODO 5.7）、
  单位行继承（TODO 5.6）、`other` 表的表头（TODO 5.5）
