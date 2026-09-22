# FinTrace —— TODO

> P0 的审查（R-01 ~ R-08）已全部修复，见 [docs/reviews](./docs/reviews/)。
> 这里只记**还没做**的事，避免"改完就忘"。
> 每条都写清：为什么现在不做 + 什么时候必须做。

## P7 开工前必须处理（否则会变成静默故障）

### 1. `refresh(with_db=True)` 在 DB 抖动时清空已有 overrides

链路：`fetch_active_overrides` 降级返回 `{}` → `apply_overrides({})` → `_effective`
回落到静态配置。启动期无所谓（本来就没有覆盖），但 P7 的自动热重载上线后，
"一次 DB 抖动 = 运行时调参静默回退"，而日志只会显示一次 `config_refreshed`。

**应改为**：读取失败时保留 last known good（而不是把空 dict 当成"没有覆盖"）。
ADR-0007 目前把"读取失败返回空 dict"记为预期行为，需要一并更新。

来源：[2026-09-18 审查 §12](docs/reviews/2026-09-18-p0-code-review.md)。

### 2. 白名单部分键"只在构造期被消费"（改了要重启才生效）

在**不重启**的前提下，`dynamic_config` 的覆盖对下列键无效：

| 键 | 消费时机 | 为什么现在没改 |
|---|---|---|
| `logging.level` / `logging.format` | `setup_logging`，在 `create_app()` 里 | 改它需要先定"日志热切换"的语义（handler 重建 vs level 就地调整） |
| `llm.model` / `llm.timeout_s` | `_init_dependencies`，在 lifespan 里**早于** `manager.refresh()` | 顺手把启动顺序改成"先 refresh 再建依赖"即可，但那要求先决定热重载语义 |
| `health.*` / `storage.min_free_mb` | 注册表在 refresh 之后才建 | 无此问题，反例对照 |
| `http.request_timeout_s` | **每请求现读**（已修） | 无此问题，可作参考实现 |

**应做**：为每个可覆盖键明确一种策略 —— **每请求现读** 或 **订阅 reload hook**
（`ConfigManager.register_reload_hook` 已有入口），并让 `/api/v1/meta/config`
能报出每个键的生效方式。否则"白名单"这条承诺仍然只对部分键成立。

来源：[ADR-0013 的"已知的同类问题"](docs/adr/0013-request-timeout-middleware.md)。

## P4 开工前

### 3. SSE / 长连接端点必须加进 `http.request_timeout_skip_paths`

超时中间件默认对**所有**未被豁免的路径生效，而 SSE 的"慢"是正常的。
忘了加的表现是"前端收到前几条事件后就没有后续了"——很难第一时间联想到超时。

落地 P4 的 `/api/v1/runs/{id}/events` 之类接口时，**同时**在 `config.yaml` 补上
（前缀匹配，`/api/v1/runs` 即可覆盖其下全部子路径）。

### 4. 预算追踪的 token 字段命名必须用复数

脱敏层的键名规则刻意保持 fail-closed：单数 `token` 敏感，复数 `tokens` 不敏感。
所以预算维度字段请用 `prompt_tokens` / `completion_tokens` / `reasoning_tokens`；
写成 `token_count` / `token_budget` 会被整值替换成 `[REDACTED]`，预算耗尽时无法归因。

来源：R-01（见 [修复记录](docs/reviews/2026-09-18-p0-review-fixes.md)）。

## P3 开工前

### 5. `pg_jieba` 在本地 / CI 上不存在

ROADMAP 决定"优先用 PG 侧分词"，但本地镜像是 `pgvector/pgvector:pg16`，
`infra/postgres/init/00-extensions.sql` 只创建 `vector` + `pg_trgm` ——
**`pg_jieba` 只在目标服务器存在**，主路径在本地验证不了。

（2026-09-19 已在实库确认：目标实例 `192.168.100.128` 上装的是
`pg_jieba` / `pg_trgm` / `vector` 三个扩展 —— 这条判断成立，问题只在本地/CI 复现不了。）

**二选一**：补一个带 `pg_jieba` 的镜像；或把"应用层 jieba"从回退方案升为默认、
`pg_jieba` 降为可选优化。

来源：[2026-09-18 审查 §12](docs/reviews/2026-09-18-p0-code-review.md)。

### 5.9 `app/rag/` 落地时：rerank 的 lifespan + health 接线

rerank 是唯一"既无 health 检查、也无显式验证脚本"的模型通道（llm / embedding
各有 `/readyz` 配置齐备检查 + `scripts/dev.py llm|embedding` 真实调用两条路径）。
这不是遗漏而是**一个已知决定只活在 ADR 里**：ADR-0020 §代价与后果明确"lifespan /
health 接线不在本 ADR，`app/rag/` 落地时再把 rerank 加进 health checks"——
但 TODO 里没有对应条目，任何人都不会知道"rerank 没接 health"是故意的。

**接线清单**（P3 检索路径动工时逐项打勾）：

1. `app/health/checks.py` 的 `factories` 加 `make_rerank_check`（与
   `make_embedding_check` 同构：probe=False 只校验配置齐备，probe=True 才发请求）。
2. `app/main.py` 的 lifespan 里 `init_rerank(...)`（owner 判定用
   `get_rerank_or_none()`，关闭时只 dispose 自己建的实例）。
3. `config.yaml` 的 `health.checks.rerank` 段**已预写**（2026-09-21 R-18）——
   注册表对"配置里声明但代码未实现"的检查是静默忽略的，现在写不会坏启动；
   接线后即时生效。
4. README 健康表补 `rerank` 行（现在是"有意缺席"的说明）。

**过渡期自检**：`python scripts/dev.py rerank`（真实调用一次 `/models` +
`/rerank`，2026-09-21 已落地）——配错 key / 模型名时不用等 P3 接口上线才发现。

来源：[2026-09-21 审查 §9](docs/reviews/2026-09-21-p1-p3-retrieval-chain-code-review.md)（R-18）。

## P1 期间（表格抽取相关的已知缺口）

> 实测数据见 [P1 抽取层实现验证](docs/reviews/2026-09-19-p1-ingest-implementation-validation.md)
> （生产代码 × 5 份真实年报 × 1530 页）。
>
> **2026-09-22 重判**：[ROADMAP P1 退出标准已重定义](ROADMAP.md) —— 原四条里有
> TEDS 与"主要科目准确率 ≥95%"两条**从未被测量**，现分别裁定为"不测（主路径无信息量）"
> 与"移到 P2"。由此 5.1 改判为 P2 前置项；其余（5.2 跨页合并、5.3~5.8）性质不变，
> 仍是 P1 期间的真实缺口。

### 5.1 A 股 / 港股年报样本复测锚点词表

**状态（2026-09-22）**：从"P1 期间"改判为 **P2 前置项**。判定依据：[ROADMAP P1 退出标准口径重定义](ROADMAP.md)
将"主要科目抽取准确率 ≥95%"从 P1 移出（那条指标的验收对象是 `facts` 层，P1 阶段没有执行点），
而 A 股复测服务的是 `metric_dict` 的别名表与单位规则 —— 那是 P2 的第一项任务。
**行动顺序**：随 P2 的 `metric_dict` 一起做，单独跑一次探针没有消费者。
在此之前，`metric_dict` 不得声称覆盖 A 股科目。

P1 前置验证（[ADR-0014](docs/adr/0014-structured-table-extraction-first.md)）的
5 份样本**全部是 SEC 申报**（10-K / 20-F），锚点词表（`total assets` / `net income` …）
是从这些样本生长出来的。**A 股年报不在覆盖范围内**，而它的差异恰恰最大：

- 三栏式资产负债表（左侧资产、右侧负债+权益）—— 列语义与美股不同
- 单位行与币种（`单位：人民币千元` / `元`）
- 科目用语（`营业收入` / `归属于母公司股东的净利润` / `经营活动产生的现金流量净额`）
- 排版上更多"无边框 + 靠对齐"的表，回退路径的占比更高

**应做**：取 2~3 份 A 股年报（沪市 + 深市各一，含一份银行/保险）跑同一套探针
（`python scripts/p1_ingest_probe.py`），补齐锚点词表与单位识别规则，
并把实测数字补进 ADR-0014 的验证小节。
**在此之前，不要声称"A 股年报也能同等质量地抽取"。**

补充（2026-09-19 实现验证）：SEC 样本上的词表生长已完成 —— 修掉 MSFT 的两个缺口后
主路径到了 **15/15**，其中第二条是"凭印象写的词组在真实文件上静默失效"
（`financing activities` 在 MSFT 全文档出现 0 次）。A 股大概率还会重复一次同样的过程。

### 5.2 跨页表格的实测仍缺

验证里 `spans_pages` / `source_pages` 两个字段的**行为**没有被实测确认
（样本里跨页的三大表存在，但我只验证了单页内的矩阵还原）。
P1 实现跨页合并时，必须先跑"跨页表 → 合并后行数与数值是否连续"的专项验证，
再定合并算法（表头指纹 + 列数一致 + 页码连续这个组合是**未验证的假设**）。

**当前状态（2026-09-19 实现验证）**：合并逻辑未实现，5 份样本实测
`multi_page_tables = 0`（没有任何一张表跨页），`spans_pages` 也从未被填写。
也就是说：这个缺口既没实现、也还没被任何数据触发过。

### 5.3 `data_col_range` 的语义在真实表上退化（**已定，见下方结论**）

`tables.data_col_start/end` 的设立理由（ADR-0012）是"实测 18 列里只有 7 列有内容，
不存有效列范围，下游取数值列必然落空"。但第一版实现取的是**首个/最后一个有内容的列**，
在真实表上会退化：`aapl-10k` 利润表 18 列中只有 7 列有内容（fill counts
`[24,0,0,21,4,0,0,0,0,20,4,0,0,0,0,20,4,0]`），而 `data_col_range` 报 `(0, 18)` ——
下游依然会落到空列上。

**结论（2026-09-19 定）**：改成按**数值列**取范围（`parse_number` 判定的口径，
与质量闸门同源）。实测对照：

| 样本 | 有内容的列 | 数值列 | 旧范围 | 新范围 |
|---|---|---|---|---|
| `aapl-10k` 利润表 | `[0, 3, 4, 9, 10, 15, 16]` | `[3, 4, 9, 10, 15, 16]` | `(0, 18)` | `(3, 17)` |
| `baba-20f` 利润表 | 23 列 | `[3, 7, 11, 13, 15, 19, 23, 27]` | `(0, 29)` | `(3, 28)` |

没有数值列的表返回 `(0, 0)`（语义：无数据列）。**逐列选数据列**请用
`TableData.numeric_column_counts()` —— 范围只给首尾，跨不过中间的空列
（`[3,4,9,10]` 的中间列 5~8 是空的）。已在 ADR-0012 与 ARCHITECTURE §5.3 同步措辞。

**残留问题（留给 5.1 的 A 股复测）**：表头里的**纯年份**（`2024`）会被算成数值列，
SEC 申报的 `September 27, 2025` 形态不受影响，但 A 股常见的 `2024` / `2024年`
会把表头列计入范围 —— 已用一条测试把这个已知粒度钉住（`test_bare_year_header_counts_as_numeric`），
复测时确认是否影响下游取列。

### 5.4 摄取任务状态表（**已定，见 ADR-0015**）

P1 任务清单里有"摄取进度事件（SSE 四段进度）+ 支持中断续跑"，而 ADR-0012 的
22 张表里没有对应的任务表；`documents` 也不该承担它（L1 是"一次写入、不可变"）。

**结论（2026-09-19 定）**：新建 `ingest_jobs` 表（[ADR-0015](docs/adr/0015-ingest-job-state-table.md)），
`status` / `stage` / `progress`（jsonb 水位）/ `attempt` / `error`，
并用**部分唯一索引**保证"同一份文件同时只有一个未结束的任务"。
关键语义：**`parse` 阶段不支持半份文档续跑**（靠 `file_hash` 幂等跳过），
真正的断点在 `chunk` / `embed`。

### 5.5 `other` 表不再产出 `header_path`（门控的代价，chunker 阶段要复看）

表头探测只对 `statement_kind != other` 的表开启（实测要求：不门控则 `aapl-10k`
目录页被算成 3 级表头）。代价是**附注表、分部表也没有 `header_path`** ——
而 P1 的 `table_row_chunk`（"一行 + header_path 拼成自然语言"）正需要它。

**应做**：做 chunker 时评估"附注表的列标签从哪来"：要么放宽门控并接受目录页噪声
（再用其他信号过滤），要么给 `other` 表单独的表头启发式。
现在保持保守（宁缺勿错），但这会影响检索质量，不能一直不决。

**进展（2026-09-19，已关闭）**：[ADR-0016 已采纳并实现](docs/adr/0016-other-table-header-path.md)
——分层探测 + 四个实测调参轮次（目录/封面/深度否决器、"数字全为年份"表头判据、
宽松未闭合括号负数、罗马数字目录签名）。两批 10 份真实年报（994+868 张表）实测：
other 表 **928 张拿到 header_path**（基线 0）；多数值列表覆盖 **879/907（97%）**；
三大表覆盖 **100/102（98%）**，JPM/MSFT/BABA 深表头逐张核对均为改善。
配套的 [ADR-0017](docs/adr/0017-table-row-chunk-format.md)
（行片文本模板）仍为提议状态，随 chunker 实现前拍板。

### 5.6 单位行常常不在表格里 → `tables.unit/scale` 为空（P2 会因此丢事实）

实测（5 份样本，"三大表各自首次出现的那张表"）：`unit` / `scale` 识别 **10/15**，
缺的 5 处是 Apple 三张全缺、Tesla 缺两张。原因**不是识别规则不行** ——
`detect_unit_scale("in millions")` 能正确返回 `('million', 1000000)` ——
而是**单位声明不在该表的网格里**：Apple 的
`(In millions, except number of shares ...)` 出现在文档里的其他表格中（全文档出现 2 次，
但都不在这三张表内）。

这件事的分量在 P2：`facts` 的 `unit` / `scale` 是 **NOT NULL**（ARCHITECTURE §5.3），
抽不出来就写进 `fact_gaps` —— 单位识别率直接决定"有多少数字能进事实层"。

**应做**：定一条"单位继承"规则再实现 —— 按阅读顺序向前找最近的单位声明
（同 section 内的前一张表或标题块），或引入文档级默认单位（一份年报通常只声明一次）。
在此之前，别把 `tables.unit` 当成"抽到了就有、没抽到就没有"的普通字段。

**结论（2026-09-22 拍板，实测见 [决策记录](docs/reviews/2026-09-22-unit-inherit-rule-decision.md)）**：
**三级 + 两道闸门** —— ① 表自有单位（现行 hint 行识别）**优先且永不被覆盖**；
② 否则取阅读顺序上**向前最近**的单位声明（来源 = title/para 文本块 **或** 前一张表自有单位，
后者自动处理 section 切换），带两道闸门：
**闸门 A** 句式过滤（单位词前必须紧跟 `in` / `dollars in` / `per` / `$` 等引导词，
实测挡掉 18 处"billions of people / thousands of parts"式正文叙述）；
**闸门 B** 位置优先（一段里多个单位词取位置最早的 —— 治
`(In millions, except number of shares, which are reflected in thousands...)` 被判成
thousand 的 1000 倍错误）；
③ 仍无则 `unit` / `scale` = **None**（语义"口径未知"，触发 P2 的口径校验，**绝不默认
scale=1**）。

**明确否决"文档级默认单位"**（本条目原文的第二个候选）：覆盖率看着最高
（1836/1862 vs R1 的 1772），但会把 **256 张本来有正确自有单位的表**盖成文档首个声明
（jpm 一家 25 张 billion↔million 混淆）。R1 的对应数字是 0。

覆盖率实测（10 份真实 SEC 申报 × 1862 表 / 102 三大表）：R0 现状 547/1862（三大表 68/102）
→ R1 **1772/1862（三大表 102/102）**；加两道闸门后 1669/1862（三大表仍是 102/102，
即**闸门在三大表上零代价**）。

**实现时要注意的两件事**（同一份记录里）：`blocks` 的 TABLE 块与 `tables` 不是 1:1
（jd-20f 618 块 / 102 张表），对齐必须用 `TableData.ordinal`；闸门 A 的引导词只有英文形态，
A 股的 `单位：人民币千元` 等中文句式随 5.1 的 A 股复测补齐后再定稿。
**`currency` 本次不纳入继承**（只继承 unit/scale）。

**已实现（2026-09-22，生产路径全绿）**：`app/ingest/unit_inherit.py` 的
`apply_unit_inheritance(tables, blocks)` 接在 `parser.parse_html_filing` 与
`parser.parse_pdf` 的 `_enrich_table` 之后；读取端 `normalize.detect_unit_declaration()`
（自带两道闸门）。回归测试 `tests/test_ingest_unit_inherit.py` 24 条 + `normalize` 2 条。
生产数字与决策记录**逐项一致**：基线（关掉继承）547/1862 与三大表 68/102 →
继承后 1669/1862 与 **102/102**；`scripts/p1_unit_inherit_verify.py` 是同进程 A/B。

**顺带修掉一个 P1 既存 bug（比本条更贵）**：`_UNIT_PATTERNS` 里 `\bbillions\b` 的
scale 写成 1_000_000（与标签 billion 不配套，**差 1000 倍**），10 份样本里 **88 张表**
命中（GS / AMZN / JPM 的 "in billions" 段）。既有三条单位测试只断言 million / thousand /
中文，从没覆盖 billions，所以它一直静默。已修（`1_000_000_000`）并用一条**全表**测试
`test_unit_labels_and_scales_are_paired` 钉住每个 label↔scale 配套。三条新断言都用
变异测试证明会红（把 scale 改回去 / 把闸门 B 退回模式表顺序 / 把 ordinal 对齐换成位置对齐）。

**留给 P2 的一件事**：`tables` 表只落 `unit` / `scale`，**没有"这个单位是表自带的还是继承来的"**
这一列。P2 做 `facts` 的冲突消解与置信度时需要区分（继承来的单位置信度低于表头自带的），
届时要加 `unit_source` 列 + 迁移，现在不加是因为动 schema 要单独拍板。



### 5.7 质量闸门拦不住"文字被截断"，回退路径需要第二道校验

实测：PDF 回退路径上有少数表**通过**了闸门（`numeric_ratio ≥ 0.15` 且矩形），
但它们仍然是碎的 —— MSFT 资产负债表（59×6，数字占比 0.161）里，HTML 版 38 个长科目名
只有 6 个（16%）完整出现、24 个（63%）只剩截断残片（`Current assets:` →
`Current asset` + `s:`，固定宽度切字，尾部落进相邻列）；BABA 那张只抓到 37×8 的子区域，
79% 的科目名根本不出现。

闸门量的是"数字密度"与"行宽是否齐"，量不出"文字被截断 / 表边界抓错"；
前置验证里的"碎格率"指标同样量不出（它查"无空格的多词"，实测形态是"有空格但被截断"）。

**应做**（P2 之前必须定，因为 P2 的事实层要消费它们）：
① 给抽取结果加一个"文本完整性"指标（例如标签列里出现截断残片的比例），
纳入 `extract_quality` 并参与 `is_low_quality` 判定；或
② 明确写成下游规则：`extractor in (pdf_lines, pdf_text)` 的行在进入 `facts` 前
必须过结构校验，不只看 `extract_quality`。
**在此之前，不要把"通过闸门"当成"这张 PDF 表可用"。**

**结论（2026-09-22 拍板，实测见 [决策记录](docs/reviews/2026-09-22-pdf-truncation-rule-decision.md)）**：
**采纳 ②，否决 ①**。

- 量到了：5 份样本 PDF 全量解析，通过闸门且被识别为三大表的 **10 张里 8 张是碎的**
  （标签完整率 0.06~0.29，用 HTML 孪生当真值，零人工标注）。`numeric_ratio` 在
  碎表（0.160~0.273）与好表（0.196~0.201）上**完全重叠**——闸门对碎不碎是盲的，数据坐实。
- **① 为什么不行**：碎法有两种——(a) 水平切字（`Current asset` + `s:`，
  "切词签名"能抓）与 (b) 竖着拆行（标签一个词一行、数字只落在最后一行，
  `Accounts` / `receivable and` / `contract assets,` / `net of` / `allowance 13,676…`，
  会让"按行取事实"直接取错行，切词签名对 10 张里的 5 张为 0）。
  第二个判据"标签独行率"对两种都敏感（碎表 0.15~0.57、好表 0.00/0.07），
  **但健康 HTML 三大表本身就有中位 0.10 / p95 0.22 / 最大 0.90（jpm）** ——
  阈值不存在：取 0.25 会把 jpm 的健康三大表整批拦在事实层外。
- **② 的规则（P2 事实层需求，已写进决策记录 §3）**：`pdf_lines` / `pdf_text` 来源的行
  进 `facts` 前必须过结构校验（标签能在表内拼回完整科目名 / 不被相邻列切碎）；
  同一 `entity+period+metric` 若有 HTML / XBRL 来源，以结构化源为准、PDF 降权；
  校验不过 → 进 `fact_gaps` 并记 reason，**不写 facts**。
- **验收工具已就位**：`scripts/p1_pdf_truncation_eval.py`（HTML 孪生真值算完整率）。
  P2 实现结构校验后重跑，完整率应从 0.06~0.29 抬起来，且 2 张 `pdf_lines` 好表不能被打下去。
- **明确不做**（免得后人再试）：不给 `is_low_quality` 加这两个判据；不用 `n_cols`
  （"列数 > 15 视为切碎"是 2026-09-19 已实测失败的第一版启发式，本批 17~18 列 vs 3~9 列的
  巧合不能当判据）；不一律否决 `pdf_text`（ADR-0014 记录两策略表集合互不包含，
  且本批证据量只有 2 vs 8）；不动 `extract_quality` 的 schema。

### 5.8 嵌套表：外层宿主行被丢弃、rowspan 继承跨嵌套边界丢失（已钉住，待修）

`_TableCollector` 在 `<table>` 开始时无条件重置 `_row` / `_pending`
（`html_tables.py`），于是外层表遇到嵌套表时会发生两件事：

1. **宿主行被整体丢弃**：正在构建的外层行（包含内层表的那个 `<td>`）永不落进 rows；
2. **rowspan 继承断链**：跨嵌套边界登记的 `_pending` 被清空，后续行少掉继承格，
   可能整体左移一列。

影响面：SEC 申报里"布局表包数据表"很常见——**内层数据表能幸存**（栈处理保证
内层独立成表），代价由外层布局表承担。当前质量闸门对"少一行"无感，对"整齐但
左移一列"也无感，所以这是静默的。当前行为已被测试钉住
（`test_nested_table_drops_host_row_and_pending`），修复时先改测试再改实现。

**修复方向**：`<table>` 进入时把 `(_row, _col, _pending, _row_index)` 压入栈帧，
`</table>` 退出时恢复——宿主行保住、rowspan 继续传。
**何时必须修**：当外层布局表本身也要产出 blocks / 参与检索时（P1 chunker 阶段
评估 text_chunk 数据源时复核一次）。

**在此之前，不要假设"外层表的行数与源 HTML 一致"。**

## 质量门范围（不是缺陷，是明确的边界）

### 6. `scripts/` 与 `migrations/` 不在 mypy 范围内

两者已在 ruff 范围内，但类型检查只覆盖 `app` + `tests`（写在
[README 质量门](./README.md) 与 `backend/pyproject.toml`）。
纳入需要先给 `scripts/` 的 CLI 代码补注解，属独立任务。
**在此之前，不要声称"全部代码都做了类型检查"。**

### 7. 覆盖率数字由命令产生，不要写死

README 的质量门表记的是实测值。每次复核请重跑：

```bash
cd backend
.venv/Scripts/python.exe -m pytest --cov=app --cov-report=term   # 看 TOTAL 行
.venv/Scripts/python.exe -m pytest --collect-only -q              # 用例数
```

上一版 README 停在 `178 passed / 84%` 而实测已是 `208 / 89%` ——
数字漂移本身不伤人，但它让"我验证过"变得不可信（这也是 R-07 的由来）。

---

# P2 待办（2026-09-22 开工后的剩余项，按依赖顺序排）

> 前置三裁决已清零：5.6 单位继承**已实现**、5.7 PDF 截断**已定（下游硬规则）**、
> 5.1 A 股复测**改判随 metric_dict 一起做**。以下是事实层起跑的剩余工作。
> 实测依据：`docs/reviews/2026-09-22-p2-facts-e2e.md` 与 `docs/adr/0021-facts-layer-schema.md`。

## P2-1（最高优先，危险）同名不同数：A 类冲突

> **状态（2026-09-22 深夜：四层防线已修，实测记录
> [2026-09-22-p2-1-a-class-conflicts.md](docs/reviews/2026-09-22-p2-1-a-class-conflicts.md)）**。
> A 类冲突 **308 → 155 组**、候选 1970 → 1531、外部真值 13/13 不变、
> 质量门 617 passed / 覆盖率 89.62%，四个点名实例全部有回归测试
> （10 个变异测试证明会红）。**但 `query_facts` 仍然不许写** ——
> 残留 155 组见下方"残留与去向"，其处置依赖 P2-4 的评测集判据。

550 条冲突拒收里有一类是真错误：**同一 `metric_code` 名下混着不同主体/不同计算口径的值**。
唯一索引只是让它不冲突，**没有消除误读风险** —— `query_facts` 拿到哪个取决于插入顺序。

| 指标 | 两个值 | 实际是什么 |
|---|---:|---|
| `total_assets` | 1,764,829 / 159,545 | 后者是 **VIE 简明报表**的数字（baba 表33，引导句 "financial information of the consolidated VIEs"）——**不是** e2e 原文写的"Parent 列"，该表无 Parent 列 |
| `total_liabilities` | 714,121 / 1,804,227 | 后者是"负债 + 夹层权益 + 权益"合计，被 `total liabilities` 前缀抢中 |
| `total_loans` | 1,493,429 / 1.83 | 后者是 `Allowance for loan losses` 的**比率**行 |
| `deposits` | 12,737 / -560 | 后者是现金流量表里的 `Merchant deposits`（**变动行 vs 余额行**，两行标签逐字相同） |

**已修（四层防线，详见记录文档）**：

1. `MetricDef.exclude` 排除短语（P2-1 原定做法）+ 更长的其他别名可接住
   （`Total liabilities and stockholders' equity` 归位 `total_liabilities_and_equity`）；
2. **报表类型门**：现金流量表的变动行不许以资产负债表科目落库。
   ⚠️ e2e 原文建议的"exclude Merchant deposits"**实测是错的**（会把 baba 表25 的
   真实科目 12,737 一起杀掉），已按病灶改成报表类型门；
3. **实体级表 scope 状态机**：VIE 引导句 / `parent company only` 披露句式 /
   `Group Inc. - Condensed ...` 单体标题，优先级 未定 < consolidated(弱提及) <
   parent(强句式) < VIE；裸 "parent company" 与裸 "consolidated" 都不作数
   （实测 95% 是正文噪声/引用）；
4. **裸标签优先**：小节前缀只在裸标签谁都不中时兜底（否则 `Operating expenses`
   小节下的 `Operating income` 行被节名抢成 `total_operating_expenses`）。

**残留与去向（155 组，不凭感觉动）**：

- **小节前缀污染**：裸标签匹配不到、前缀兜底又命中"节名自己的别名"
  （jpm `Revenue` / `Noninterest expense` / `Operating expenses` 节下的行）。
  候选方案"兜底时排除只由节名贡献的匹配"会同时杀掉 aapl 靠前缀救的
  `Products` / `Services` 行 —— 与 C 类分部行的去留是同一个决策，等 P2-4；
- **C 类分部行**（P2-4）：`Cost of sale Products` / `Services` 等；
- **B 类跨表同值**（P2-3）：主表 vs Selected 数据 vs 分部表的同指标重复；
- **期间列误判**一条：jpm 表72 `Selected income statement data Net income` 把
  2023 的值填进 2024 期间列（58,471），是 `calendar.py` 的问题，待查；
- **落库级 A/B 未重测**（当晚 PG 不可达）：`scripts/p2_facts_e2e.py` 的
  "写入 / 冲突拒收 / 缺口"三数与 e2e 的 426 / 550 / 0 的对比，留给有库环境。

## P2-2 `query_facts(entity, metric, period, scope)`

P2 交付物的第一项（ROADMAP）。**前置 = P2-1 修完**：现在开放查询等于把已知缺陷产品化。
同时补 `source_chunk_id`（现在全 NULL）。

> **状态（2026-09-22 深夜，已落地，见 [P2-2 记录](docs/reviews/2026-09-22-p2-2-query-facts.md)）**：
> `app/facts/query.py` 的 `query_facts(entity_id, metric_code, period_end, scope)` +
> `FactView` / `FactSource`。契约三件套：① `scope` 可过滤，不给则两个口径都返回
> （各带 scope 字段）**不默认合并**；② 排序确定（来源优先级 → confidence →
> period_end 倒序 → fact_id），与 Committer 排行表同源（测试钉死）；③
> `superseded_by` 旧事实默认隐藏。单测 12 + 真库集成 5 + 变异 5 全过。
> 落库级 e2e（欠两轮后跑成）：候选 976→632、冲突拒收 **550→158**、写入 458、
> 缺口 0→16（jd 的 VIE 表候选正确地拒绝猜 scope，进 fact_gaps）。
> **两笔欠账**：`source_chunk_id` 仍全 NULL（TODO 原文要求的回填要 schema 决策，
> 查询层透出 NULL 不让调用方误读成 0）；§B 的 4 例 jpm 跨表仍在（MD&A 抢先于
> 主表），需要表级权威度，与 ADR-0021 §3 一起拍板。

## P2-3 B 类无害去重（已落地：分账，不是删除）

同表在 "Selected income statement data" 小节与主表各出现一次，**同值**。

> **状态（2026-09-22 深夜，见 [P2-3 记录](docs/reviews/2026-09-22-p2-3-duplicate-accounting.md)）**：
> 做法没有照原文"比较 value_num + source_cell_id 后去重"——两行来自不同格子，
> `source_cell_id` 永远不同，那样比永远去不了重。改成 **Committer 规则 3 按值分账**：
> 同身份同值 → `duplicates`（先到者留下，与原来落库结果一致），异值才是
> `rejected_conflicts`。落库效果：**冲突拒收 158 → 71，同值重复 87**
> （jd 的 65 条"冲突"全是同值）。意义：P2-1 以来所有判断都读
> "冲突 = 同名不同数 = 危险"，指标虚高会让真冲突被噪声埋掉。
> 真库集成 5 条（同值/异值/跨批/溯源失败/口径不全）+ 变异 3 条全红。

## P2-4 C 类分部行（评测集已建，表内已修，跨表待表级排序）

`Cost of sale Products`(194,116) 与 `Services`(26,844) 都匹配 `cost_of_revenue`。

> **状态（2026-09-22 深夜）**：评测集 `scripts/p2_eval_set.py` 已建成并入库。
> 它把原问题修正为两问：**"合计行被骗位置"（已修）**与
> **"要不要拆成分部指标"（仍开放，不要凭感觉加）**。
>
> - **已修（表内合计行优先）**：同表同指标多行时该指标自己的合计行胜出，
>   被丢的行进 gaps。§A 判据 38 失败 → 0（10 份样本），顺带修了合并行
>   （`Total cash, cash equivalents, and short-term investments`）、
>   `total stockholders' equity` 撇号别名、`Total liabilities assumed` 排除。
>   **连带订正**：e2e 抽查的 aapl net_sales / cost_of_revenue "真值"其实是
>   Products 分部行的值，现已改按合计行口径。
> - **仍开放（要评测集继续回答）**：分部行要不要拆成独立指标
>   （`cost_of_revenue_products` / `_services` 之类）。拆之前先让 §A 覆盖面
>   扩到更多指标/更多样本。
> - **残留（需要表级权威度，不是行级规则）**：§B 4 例全在 jpm —— MD&A
>   Selected 数据表抢先于主表；分部汇总表（表156）的 `Total net income`
>   与主表 `Net income` 撞身份（实选值本身是对的）。信号候选：F 页位置 /
>   引导句 "audited" / "by business segments" / "Parent Company-only"，
>   与 ADR-0021 §3 的冲突消解优先级一起拍板。

## P2-5 A 股样本复测（TODO 5.1，首轮已跑，缺口已量化）

2~3 份 A 股年报（沪/深各一 + 银行或保险）跑探针复测。

> **状态（2026-09-22 深夜首轮，见 [P2-5 记录](docs/reviews/2026-09-22-p2-5-a-share-retest.md)）**：
> 样本已抓（沪 600519 茅台 / 深 000001 平安银行 / 沪 601318 中国平安，
> 抓取脚本 `scripts/p2_fetch_a_share.py`，巨潮 API）。**中文单位引导词的
> 开放项关闭**（单位句式 468 条命中全部正确判定）；中文科目别名可用
> （营业收入→146,695 与真值一致）。但**三大表抽取基本为零**（中国平安 0 候选、
> 茅台 0、平安银行 11 且全来自管理层讨论表），缺口按修复优先级：
> ① 期间列中文日期（`2024 年12 月31日` 不能识别，`2024 年` 可以）；
> ② 跨页拆表表头丢失（TODO 5.2 升级为 A 股主路径阻塞项）；③ 三栏式 BS 分类
> （茅台识别出、平安银行没有）；④ 单位继承漏网与归母净利润的"本行"用语。
> **在此之前 `metric_dict` 不得声称覆盖 A 股科目。**

## P3-1 `chunk_fts` 全文索引（P3 BM25 的地基）

`pg_jieba` 在目标实例已装（2026-09-22 用户确认，本地镜像装不上不再是阻塞）。
内容：迁移建 `tsvector` 列 + GIN 索引、读写路径、回归测试。

> **状态（2026-09-22 深夜，最小探针已跑，见 [P3-1 探针记录](docs/reviews/2026-09-22-p3-jieba-probe.md)）**：
> `pg_jieba 1.1.1` 在开发库真实可用（config `jiebacfg`）。分词形态两个关键发现：
> ① 英文多词科目名被切成单词（`total cash and cash equivalents` 不保留短语，
> 但 token 可搜）；② **数字按标点/中文单位切开**（`416,161`→416+161、
> `2024年12月31日`→2024/年/12/月/31/日）——精确数字串查询会一条都匹配不上。
> 建议（待拍板）：**tsvector 落库生成** + 写入时追加归一化数字 token
> （去千分位/小数点的纯数字串），存量 11,586 片迁移内回填；精确数字查询
> 走 `query_facts`（P2）分工。迁移与读写路径是下一会话的第一件事。

## P3-2 `app/rag/` 起步（依赖 P2-2 或 P3-1 任一先落地）

顺序：BM25 通道 → RRF 融合 → `query_analysis` 确定性路由 → 表格行级独立通道 →
`EvidenceBundle`。验收口径（ROADMAP）：完整管线 Recall@10 ≥ 0.90 / MRR ≥ 0.75。
rerank 已就绪（Qwen3-Reranker-8B + 候选集契约），**它是唯一"零件造好未装机"的模块**。

## 挂着的小项（不阻塞上面任何一项）

- `facts.unit_source` 现在用"置信度 < 0.8"权宜判断，P2 应做成显式字段
- TODO 5.8 嵌套表宿主行丢失（P1 chunker 评估 text 片数据源时复核一次）
- TODO 1 / 2 动态配置热重载语义（P7 开工前必须处理）
- O-03 / O-04 单元格视图 + 落库内存峰值 36 MB（优化长尾，建议合成一轮）

## 开新任务前必读的坑（都实测踩过）

1. **质量门从 `backend/` 目录跑**；ruff 的 scripts 路径是 `../scripts`（从仓库根跑会丢
   `backend/pyproject.toml`，行宽 100→88、per-file-ignores 失配，实测 1160 误报）。
2. **新文件必须 LF**：`mixed-line-ending` 钩子拒 CRLF，写完先转行尾再 commit。
3. **这个环境里 heredoc / `python -c` 有时不执行**（无输出、断言通过的假象）——
   改文件用 Edit 工具，改完必须复核文件内容。
4. **表级 `comment=` 会造成 alembic 漂移**：既有表只有列注释。`server_default`
   也要与模型一致（模型用 Python 端 `default` 时，迁移别写 server_default）。
5. **迁移两个陷阱**：`alembic_version.version_num` 是 varchar(32)，revision id 超长
   会让整个 upgrade 事务回滚；列注释是 schema 契约，`alter_column(new_comment)`
   在仅注释变化时**不 emit 任何 SQL**，必须 `COMMENT ON COLUMN`。
6. **Facts Committer 需要同批次去重**：同指标同期间同口径可在候选里出现多次
   （aapl 的 `Net sales Products` 与 `Services` 都匹配 `net_sales`），
   只查库看不见还没插入的行，同一 executemany 会撞唯一索引整批回滚。
7. **月份正则必须词边界**：`Gross margin` 的 "mar" 会被判成三月（MSFT 财年 6 月底
   曾因此被填成 3 月 31）。
8. **期间列要扩展到列组**：年份表头常在 `$` 列上方、数值在右边一列。
   且 VIE 明细表的模式判定必须用**扩展前**的表头列数。
9. **别名匹配要两侧词边界**：`current assets` 会在 `non-current assets` 里命中
   （AAPL 的 "Total assets" 曾因此被判成 "Total current assets"）。连字符算边界字符。
10. **`blocks` 的 TABLE 块与 `tables` 不是 1:1**（jd-20f 实测 618 块 / 102 张表），
    对齐必须用 `TableData.ordinal`。
11. **`backend/var/` 被 gitignore**：样本要 `python scripts/p1_fetch_samples.py` 先抓，
    探针输出落在那里、不入库。
12. **单元测试不碰外部服务**（`-m "not integration"`），集成测试 `-m integration`；
    库不可达时 `run_integration.py` 打印 SKIP + 原因并退出 0 —— **跳过不等于通过**。

## 明确不做（都实测否决过，别重复走）

- **不 push**（用户 2026-09-22 明确要求：可以 commit，不要 push）
- PDF lines/text 来源的行**不直接进 facts**：先过 P2 结构校验（TODO 5.7）
- 不给 `is_low_quality` 加"文本完整性"判据：健康 HTML 三大表本身就有 0.90 的
  标签独行率（jpm），阈值不存在
- 不用 `n_cols` 当判据："列数 > 15 视为切碎"是 2026-09-19 实测失败过的第一版启发式
- 不默认 `scale=1` / 不默认 `scope=consolidated` / 不默认 `currency`
- 不做"文档级默认单位"：会盖掉 256 张本有正确单位的表
- 不在没有稳态延迟数据时给 embedding 加并发：历史"734.6 s/批"本次未复现
  （实测 0.63~0.81 s/批），先测量再确权
- 不用裸词别名（`revenue` / `sales`）：BABA 的 `Revenue from third parties`
  会被误判成营业总收入。**词组而不是单词**（与 `app/ingest/quality.py` 的锚点同规则）
