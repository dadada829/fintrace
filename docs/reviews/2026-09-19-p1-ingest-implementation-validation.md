# P1 抽取层实现验证（生产代码 × 真实样本）

- **日期**：2026-09-19
- **范围**：`app/ingest/*`（P1 抽取层的落地实现）
- **前置验证**：[P1 表格抽取验证](./2026-09-19-p1-table-extraction-validation.md)（探针脚本 × 5 份真实年报 × 1530 页，决定"结构化源优先"）
- **本次目的**：前置验证回答的是"该走哪条路"，本次回答"**按那条路写出来的代码，在真实样本上到底是什么水平**"

## 0. 一句话结论

主路径（结构化申报源）**15/15** 定位三大表，994 张表 4.0 秒；回退路径（原生 PDF）
把 **93.1%** 的"表"判为低质量（aapl / jpm / tsla 的锚点命中表**全部**被拦下），
且抽查发现"通过闸门的表也可能是碎的" —— 与 ADR-0014 的预期一致，但闸门只是下限过滤。
**过程中发现 5 处"静默失效"型缺陷并修复**（其中 2 处会让整条能力归零却不报错）。

## 1. 与前置验证的分工（为什么必须再测一遍）

| | 前置验证（已完成） | 本次（实现验证） |
|---|---|---|
| 被测对象 | 各自实现的最小探针脚本 | `app/ingest` 的**生产代码路径** |
| 回答的问题 | 该选哪条路 | 实现出来的东西够不够用 |
| 判据 | 探针统计（表数、列数、数字占比） | 生产 API（`parse_document`）+ 落库字段（ADR-0012 定义） |

`find_tables` 的失败是**静默的**（ADR-0014）：它总返回"表"，只是切错了。因此实现验证
不能只看"跑通了没有"，必须逐条核对可落库的**质量标志**。

## 2. 样本与复现命令

样本：`backend/var/samples/`（前置验证留下的真实申报文件，5 份 × 两类来源）

```bash
# 主路径（结构化申报源）
python scripts/p1_ingest_probe.py --source html

# 回退路径（原生 PDF；全量 17~23 分钟，取决于机器负载；逐样本落盘可中断）
python scripts/p1_ingest_probe.py --source pdf
```

明细落盘：`backend/var/samples/ingest-probe-{html,pdf}.json`

## 3. 主路径实测（结构化申报源）

| 样本 | 表数 | 低质量 | 耗时 | 三大表定位 |
|---|---:|---:|---:|---|
| `aapl-10k` | 62 | 24 | 0.20s | 3/3 |
| `msft-10k` | 83 | 79 | 1.17s | 3/3 |
| `tsla-10k` | 86 | 43 | 0.49s | 3/3 |
| `jpm-10k` | 679 | 450 | 1.82s | 3/3 |
| `baba-20f` | 84 | 65 | 0.66s | 3/3 |
| **合计** | **994** | **661** | **4.0s** | **15/15** |

- 与前置验证的 `14~15/15` 对照：**修复前实测 14/15**（缺 MSFT 现金流量表），
  定位到缺口后修好 → **15/15**。同一天里"实现复现探针结论"与"实现超过探针结论"
  都发生了，这也是为什么两条数字都要留下。
- 表格还原规模可核对：Apple 资产负债表 **42×12**、利润表 32×18、现金流量表 44×18
  —— 与前置验证记录的 42×12 一致（`Total assets 364,980` 等式成立）。
- **`header_path` 覆盖率：56 张已分类报表中 51 张有路径（91%）**，例如
  BABA 资产负债表产出 `As of March 31, 2025 / Parent / RMB / (in millions)`。
  修复前这个数字是 **0**（见 §5.1）。

## 4. 回退路径实测（原生 PDF，best-effort）

| 样本 | 页数 | 表数（lines / text） | 低质量 | 耗时 |
|---|---:|---|---:|---:|
| `aapl-10k` | 93 | 1040（958 / 82） | 1015 | 107.0s |
| `msft-10k` | 351 | 372（230 / 142） | 192 | 72.8s |
| `tsla-10k` | 195 | 1396（1239 / 157） | 1360 | 173.5s |
| `baba-20f` | 248 | 272（92 / 180） | 218 | 204.5s |
| `jpm-10k` | 643 | 5873（5275 / 598） | 5553 | 472.3s |
| **合计** | **1530** | **8953** | **8338（93.1%）** | **1030s（17.2 分钟）** |

（耗时是同一台机器上的一次完整跑批，与其他进程争 CPU 时会更长 —— 早先一次有并发任务时
同一批样本用了 1371s。表数与低质量数是确定的，与负载无关。）

**逐策略表数与前置验证完全一致**（JPM 5275 / 598、TSLA 1239 / 157、AAPL 958 / 82 …），
说明生产代码与被用来做决策的探针行为等价 —— 这是"结论可追溯"的关键一环。

定位到的三大表**绝大多数被质量闸门拦下**，数字占比 0.01~0.22：

| 样本 | 首个命中的三大表（规模 / 数字占比） | 命中表里通过闸门的 |
|---|---|---|
| `aapl-10k` | balance_sheet 66×34 / 8.2%、cash_flow 64×34 / 6.7%、income_statement 69×14 / 6.1% | **0/4** |
| `jpm-10k` | income_statement 102×9 / 8.8%、balance_sheet 71×16 / 5.2%、cash_flow 77×4 / 1.0% | **0/26** |
| `tsla-10k` | balance_sheet 66×31 / 14.6%、cash_flow 8×24 / 11.8%、income_statement 40×10 / 0.5% | **0/8** |
| `msft-10k` | balance_sheet 59×6 / 16.1%、income_statement 34×8 / 5.1% | 3/4 |
| `baba-20f` | balance_sheet 37×8 / 22.3%、cash_flow 52×10 / 7.1%、income_statement 39×9 / 13.7% | 4/18 |

aapl 的 `balance_sheet 66×34` 就是前置验证记录的"34 列撕裂"在实现里原样复现。

这条正是 ADR-0014 要的效果：**PDF 路径的失败不再静默** —— 表被抽出来、被标成低质量、
不参与指标抽取，而不是以"看起来有数据"的形态流进事实层。

### 4.1 但"通过闸门"不等于"可用"（闸门的盲区实测）

回退路径上确实有少数表**通过**了闸门（baba 4/18、msft 3/4 的锚点命中表）。抽查其中两张
（`pdf_text` 策略，数字占比 0.161 / 0.223），结论是它们**仍然是碎的**：

| 对照 | 结果 |
|---|---|
| MSFT 资产负债表（PDF 版 59×6 vs HTML 版 65×9） | HTML 版 38 个长科目名里，**完整出现 6 个（16%）**、**只剩截断残片 24 个（63%）**、未出现 8 个 |
| BABA 资产负债表（PDF 版 37×8 vs HTML 版 39×17） | 完整 4 个（14%）、残片 2 个、**未出现 23 个（79%）** —— 连表的覆盖范围都不对 |

截断的形态是**固定宽度切字**：`Current assets:` 在 PDF 版里是 `Current asset` + `s:`，
`Cash and cash equivalents` 是 `Cash and cas` + `h` + `equivalents`，尾部落进了相邻列。

**这两张表都通过了闸门** —— 因为闸门只量"数字密度"与"行宽是否齐"，
量不出"文字被截断"与"表边界抓错"。同一条盲区也适用于前置验证里的"碎格率"指标
（它查的是"无空格的多词"，而实测形态是"有空格但被截断"）。

由此得到两条实现约束（已记入 ADR-0014 与 TODO）：

1. **"通过闸门"不能当作可用性判据**：闸门是**下限过滤**（滤掉明显是碎片的），不是正确性证书；
2. 下游（P2 事实层）对 `extractor in (pdf_lines, pdf_text)` 的行需要**额外的结构校验**，
   不能只看 `extract_quality`。

> 需要注意的边界：闸门目前只产出标志位（`tables.extract_quality` + `is_low_quality`），
> **"不参与指标抽取"的真正执行点在 P2 的事实层**（`facts` 表还不存在）。
> ROADMAP 里"演示指标层不采纳碎表"这条验收要等 P2 才能闭环，现在能演示的是标志位正确。

## 5. 实测发现的缺陷与修复

5 条都是"跑通了但结果错"的类型 —— 不实测就发现不了。

### 5.1 `header_rows` 恒为 0：多级表头还原整条能力归零

真实申报的三大表**第 0 行整行为空**（`aapl-10k` 62 张表里 54 张、`msft-10k` 83 张里 80 张），
而 `detect_header_rows` 从第 0 行起计数、遇到第一个非表头行就停 → 深度直接是 0 →
`header_path` 永远为 `NULL`。

修复：跳过前导空行后计数，返回值仍是"前 N 行属于表头"的下标语义（空行计入）。
另外补上模块文档里写明、但调用方漏掉的门控：**只对 `statement_kind != other` 的表探表头** ——
否则 `aapl-10k` 的目录页会被算成 3 级表头（目录里有页码 = 有数字，能骗过"表头后必须跟数据行"）。

### 5.2 `parse_pdf` 没有跑质量闸门与分类

`parse_pdf` 直接返回 `extract_pages()` 的结果，没走 `_enrich_table`，于是 PDF 表的
`quality` 停在默认值（`numeric_ratio=0.0`、`is_rectangular=True`）。后果不是"少个字段"：
**"闸门没跑"与"全部低质量"在数据上完全一样** —— 第一次实测就被读成了后者（1040 张表
全部"低质量"其实是默认值）。修复：与主路径同样 enrich，并加回归测试
（断言 `numeric_ratio > 0` 才能区分这两种情况）。

### 5.3 锚点匹配只读前 40 行 → 现金流量表永远定位不到

MSFT FY2025 的现金流量表把 `Net cash used in investing` 放在第 **50 行**（全表 62 行），
截断到 40 行后词组被拆散。修复：默认读整张表（一个 66×34 的表拼文本只有几千字符，
不值得为这点开销引入静默漏检）。

### 5.4 多类型命中时的平局规则按"词数"，导致现金流量表被判成利润表

同一张 MSFT 现金流量表同时命中 `("net income", "revenue")`（17 字符）与
`("net cash from operations", "net cash used in investing")`（50 字符），词数 2:2 平局，
字典序在前的 `income_statement` 赢。修复：改为按**命中字符数**比具体程度。

### 5.5 锚点词表缺 MSFT 的真实措辞

MSFT 用的是 `Net cash from operations` + `Net cash used in investing`，而全文档里
`financing activities` 出现 **0 次**（原有词组 `("net cash from operations", "financing activities")`
因此永远匹配不上）。按"词表从样本生长"补一组。**这是继 Apple 弯引号之后，
第二条"凭印象写的词组在真实文件上静默失效"的记录。**

### 5.6 环境与依赖（两条，非代码缺陷）

- `pymupdf` 未在 `pyproject.toml` 声明（README 已称其为核心依赖）→ 已补进 `dependencies`。
- venv 里残留了 ADR-0014 被否决实验的依赖（`pymupdf-layout` + `onnxruntime` + `numpy`），
  其中 numpy 2.5.3 的 stub 用了 PEP 695 语法，导致 `mypy app tests`（README 里声明的检查范围）
  直接报语法错误。移除残留后恢复通过 —— **"被否决的实验"留下的不只是磁盘占用，
  它会让质量门变红，而红的原因与被测代码无关。**

## 6. L1 建表：迁移与 ORM 的等价比对

P1 的 L1 五张表由两份**必须一致**的描述产生：ORM 模型（`app/db/models/ingest.py`）
与迁移（`migrations/versions/20260919_1930_p1_l1_tables.py`）。迁移刻意**不 import** 模型
（迁移要能在模型继续演进之后照旧跑起来），所以两者会漂移 —— 靠等价比对来盯。
当前环境没有 Docker，无法起库跑 `alembic upgrade head`，改用**离线渲染 + 元数据编译**比对：

```bash
cd backend
# 1) 迁移渲染成离线 SQL（不连库）
FINTRACE_MIGRATION_DATABASE_URL="postgresql+psycopg://probe:probe@127.0.0.1:1/probe" \
  .venv/Scripts/python.exe -m alembic upgrade head --sql
# 2) 把 Base.metadata 的 CreateTable / CreateIndex 用 postgresql dialect 编译成 DDL
# 3) 两边的 CREATE TABLE 按括号深度拆成子句（列、约束各算一条），排序后比集合；
#    COMMENT ON COLUMN 与 ORM 的 comment= 逐字比
```

结果：5 张表 **77 条子句**（documents 16 / pages 8 / blocks 12 / tables 23 / table_cells 18）
+ **4 条独立索引**完全一致，列注释逐字一致。

比对中出现的两类差异，需要区分对待：

- **子句顺序**：SQLAlchemy 的渲染顺序与手写顺序不同 —— 语义无关，不修；
- **列注释文案**：第一版有 9 处缺失、6 处措辞不同 —— **已按 ORM 逐字对齐**。
  两处文案不一致时，"哪个才是权威说明"没有答案，最后两边都不可信（R-07 的同类问题）。

### 6.1 在目标实例上真跑（2026-09-19 补做）

`backend/.env` 里的 `FINTRACE_DATABASE_URL` 指向可达的 PostgreSQL 16.15，所以上面那句
"没有可用实例"不成立 —— 迁移已在**目标实例**上执行并验证：

```bash
python scripts/dev.py migrate        # alembic upgrade head
python -m alembic check              # 模型 vs 实库的漂移检查
```

| 检查项 | 结果 |
|---|---|
| `alembic_version` | `20250917_1200_p0_baseline` → **`20260919_1930_p1_l1_tables`** |
| 五张表与列数 | `documents` 11 / `pages` 6 / `blocks` 8 / `tables` 19 / `table_cells` 14 —— 与 ORM 一致 |
| 约束 | 4 个主键、5 个外键、4 个枚举 CHECK、2 个唯一约束全部就位（`pg_constraint` 直查） |
| **`alembic check`** | **"No new upgrade operations detected"** —— 模型与实库**零漂移**（含类型、约束、列注释） |
| 写入冒烟（事务内，最后回滚） | `documents` 的 `gen_random_uuid()` / `version` 默认值 / `created_at` 正常回读；`table_cells.value_num` 以 `numeric` 落库（`364980.0000000000`）；插入非法 `statement_kind='income_statment'` **被 CHECK 拦住**；回滚后 `documents` 行数为 0 |
| 回退路径 | `python scripts/dev.py migrate-down` 可回退（`downgrade` 会删掉这五张表及其数据） |

顺带在实库上确认：目标实例已装 `pg_jieba` / `pg_trgm` / `vector`（TODO 第 5 条关于
"`pg_jieba` 只在目标服务器存在"的判断成立，剩下的只是本地/CI 的选择）。


## 7. 尚未覆盖（已记入 TODO）

| 缺口 | 状态 |
|---|---|
| A 股 / 港股 PDF 样本（锚点词表、单位行、三栏式） | 未测 —— 现有 5 份样本全是 SEC 申报（TODO 5.1） |
| 跨页表格合并 | 未实现；实测 `multi_page_tables = 0`（TODO 5.2） |
| `data_col_range` 语义退化 | 实测 Apple 利润表 18 列只有 7 列有内容，而 `[start, end)` 报 `[0, 18)`（TODO 5.3） |
| 摄取任务状态表（进度 / 续跑 / SSE） | 未定（TODO 5.4） |
| `other` 表的 `header_path` | 门控生效后恒为 NULL，chunker 阶段需复看（TODO 5.5） |
| **单位识别（`unit` / `scale`）** | 实测 **10/15**：识别规则本身没问题（`detect_unit_scale("in millions")` 正确），但 Apple 的 `(In millions, except number of shares ...)` **不在该表网格内**，出现在文档其他表格里 → P2 的 `facts.unit/scale` 是 NOT NULL，会直接丢事实（TODO 5.6） |
| L1 迁移在目标实例上执行 | **已验证**（§6.1）：`alembic check` 零漂移，写入冒烟回滚无残留 |

## 8. 本次对文档的修改

| 文档 | 改了什么 |
|---|---|
| [ADR-0014](../adr/0014-structured-table-extraction-first.md) | 新增"实现阶段实测"小节：主路径 15/15、回退路径的闸门效果与**盲区**（通过闸门 ≠ 可用）、5 处缺陷的类别 |
| [ADR-0012](../adr/0012-entity-tables-by-phase.md) | 追加 L1 建表实现时的三个补充决定（枚举表达、`doc_id`+`ordinal`、`parse_warnings`），并记录迁移与 ORM 的等价比对 |
| [TODO.md](../../TODO.md) | 5.1 / 5.2 补实测数字；新增 5.3~5.7 五条缺口（含"闸门拦不住文字截断"） |
| [ROADMAP.md](../../ROADMAP.md) | P1 任务清单后加"实现进度"表（已实现并实测 / 已写未跑 / 未开工） |
| [docs/reviews/README.md](./README.md) | 索引新增"实现验证"这一类，并说明它与"前置验证"的分工 |
| [README.md](../../README.md) | 质量门表的实测数字刷新（mypy 文件数 / 用例数 / 覆盖率），并记录 numpy stub 导致类型检查变红的环境陷阱 |
| 代码 | `app/ingest/{header,parser,pdf_tables,quality}.py`、`app/ingest/models.py`、`app/db/models/{ingest,__init__}.py`、`migrations/versions/20260919_1930_p1_l1_tables.py`、`scripts/p1_ingest_probe.py`、`tests/test_ingest_{header,parser,pdf_tables,quality}.py` |
