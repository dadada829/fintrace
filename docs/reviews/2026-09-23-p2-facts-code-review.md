# 2026-09-23 P2 事实层代码审查（只读，未修）

## 运行记录

| 项 | 值 |
|---|---|
| 日期 | 2026-09-23 |
| 代码版本 | `50791d1`（P3-1 pg_jieba 最小探针），工作树 clean |
| 审查范围 | P2 事实层全部生产代码：`app/facts/`（models / calendar / metric_dict / extractor / committer / query，1721 行）+ `app/db/models/facts.py`（293 行）+ 4 个测试文件（1550 行）+ `scripts/p3_jieba_probe.py` 速读 |
| 方法 | 逐文件精读（按运行逻辑排序：models → calendar → metric_dict → extractor → committer → query）→ 纯函数探针 → 真库 DB 探针（单事务 + rollback）→ 测试门基线复跑 |
| 测试基线 | 单测 `test_facts_extractor.py` + `test_facts_query.py` **72 passed**（72.5s）；集成 `-m integration` committer + query **10 passed**（2.7s，DB 192.168.100.128 可达）。**基线全绿，下列发现不影响当前测试通过** |
| 一句话结论 | 无架构级问题；共 **8 项（2 高 / 3 中 / 2 低 / 1 信息）**。两项高风险都是"**防线在、承诺在，但依赖一个没写进契约的前提**"：同事务多次 `commit_facts` 的幂等、抽取层 gap 进 `fact_gaps`。另有一项 schema 阻塞（`superseded_by` 版本链当前插不进去）与两项**潜伏**问题（中文别名收编扣非净利润、"月+年"吞日），前者随 A 股期间列修复即激活，后者当前语料全部落在 `other` 表不可达 |

## 审查中核实为"没问题"的疑点（留档，防后人重复怀疑）

| 疑点 | 结论 |
|---|---|
| `match_metric` 每次调用编译约 200 个正则，疑似性能问题 | 实测 **0.104~0.118 ms/次**（1000 次调用 0.118s，re 模块内部有缓存），10 份样本全量抽取约 1s 量级 —— **不值得加缓存** |
| `resolve_scopes` 用"TABLE 块位置下标"当 ordinal，jd-20f 618 块/102 表疑似对不齐 | 对齐机制正确：`TableData.ordinal` 是**过滤前**的 `<table>` 序号（`html_tables.py:212`），TABLE 块按 `<table>` 开标签逐个发（`layout.py:118`），两者同序 —— 与 `unit_inherit.py` 同一套机制，`2026-09-22-unit-inherit-rule-decision.md` 已实证 |
| 中文"营业总成本"疑似被"营业成本"别名包含误命中 | 探针证伪：`营业总成本` **不含** `营业成本` 子串（中间有"总"），`match_metric` 返回 None。真正存在的是 **F-04** 的扣非净利润 |
| `scalar_one_or_none()` 的同身份多行风险 | 当前无任何生产代码写 `superseded_by`（只有测试写），且版本链**根本写不进去**（F-03），所以今天不可达；修 F-03 时必须同步处理（F-07） |

## 发现汇总

| # | 严重度 | 状态 | 一句话 |
|---|---|---|---|
| F-01 | 高 | 契约洞（无当前触发方） | 同事务内第二次 `commit_facts` 的 SELECT 看不到第一次 pending 的行（`autoflush=False`）→ 同身份候选再次"写入"，flush 时 `uq_facts_identity` **崩溃**而非按设计"冲突拒收"；docstring 却承诺"重跑不会翻倍" |
| F-02 | 高 | 当前生效 | 抽取层 gap（aapl-10k 实测 121 条）**一条都不进 `fact_gaps`** —— `metric_dict.py` docstring 与 ARCHITECTURE §5.3 的"抽不出来就写 fact_gaps 用于诊断"只覆盖了 committer 两条路径 |
| F-03 | 中 | schema 阻塞 | `superseded_by` 版本链（ADR-0021 §4 更正公告）在当前 `uq_facts_identity` 下**不可写**：同身份插新行即 `UniqueViolationError`；`query_facts(include_superseded=True)` 对真实数据是死参数 |
| F-04 | 中 | 潜伏（A 股激活） | 中文别名包含匹配把"扣除非经常性损益后的净利润"收编成 `net_income` —— 词边界正则只防拉丁字符；A 股期间列修好后，扣非行可能以 first-writer-wins 留下错值 |
| F-05 | 低-中 | 潜伏（新语料） | `_month_day_of` 的 `(\d{1,2})?` 吞掉紧跟月份的四位年的前两位（`February 2025` → day=20，静默错日期）；裸 30 天月份兜底 31 → `date()` ValueError。当前语料 122+13 处命中**全部落在 `other` 表**，三大报表类 0 命中 |
| F-06 | 低-中 | 设计耦合 | `unit_source` 与 `period_precision` 两个语义字段都由 `confidence < 0.8` 一个阈值推导；通道 B / 任何非期间原因的降 confidence 都会顺带错标两个字段 |
| F-07 | 低 | 当前生效 | `fact_gaps` 无唯一约束，同口径 gap 重跑即翻倍（gap 统计随重跑漂移）；`_existing_fact_query` 未过滤 `superseded_by`，F-03 修好后会 `MultipleResultsFound` |
| F-08 | 信息 | — | `commit_facts` 目前**没有生产消费方**（只有 e2e 脚本与测试）；"唯一入口"是尚未接线的管道规范；`extract_table` docstring 有一处与实现漂移（"取第一个格子" → 实际按期间分组取首格） |

---

## F-01（高）同事务内 `commit_facts` 的冲突检测失效，重跑从"冲突拒收"退化为 flush 时崩溃

**位置**：`backend/app/facts/committer.py:252-254`（SELECT 兜底）与 `:158-163`（幂等承诺 docstring）；根因在 `backend/app/db/session.py:65`（`autoflush=False`）。

**为什么是问题**：committer 的 docstring 写"落库幂等由唯一索引 + 冲突裁决保证（重跑同一份文档不会翻倍，也不会改已有事实）"。这个承诺在当前调用方式下成立（e2e 一文档一次 commit、集成测试在两次 commit 之间显式 `flush()`），但**成立的前提没有被写进契约**：`_existing_fact_query` 的 SELECT 在 `autoflush=False` 的 session 上看不见本事务此前 `session.add` 但未 flush 的 Fact。于是同事务内第二次提交同一身份 → 走到"库里没有 → 写"分支 → `report.written` 再 +1 → flush 时两条撞 `uq_facts_identity`。

`2026-09-22-p2-3-duplicate-accounting.md` §4 记了这个环境坑，但记的是"测试要显式 flush"的**测试侧绕法**；生产侧的承诺与前提不匹配没有记录。

**复现**（真库，单事务 + rollback）：

```bash
cd backend
.venv/Scripts/python.exe var/_p2rev_db_probe.py     # E1 段（全文见附录 A）
```

真实输出：

```text
=== E1: 同事务内两次 commit_facts（完整候选，模拟"重跑同一文档"） ===
  第一次: 写入 1 / 冲突拒收 0 / 同值重复 0 / 缺口 0 / 溯源失败 0
  第二次: 写入 1 / 冲突拒收 0 / 同值重复 0 / 缺口 0 / 溯源失败 0
  flush 时 IntegrityError: <class 'asyncpg.exceptions.UniqueViolationError'>: duplicate key value violates unique constraint "uq_facts_identity"
DETAIL:  Key (entity_id, metric_...
```

注意第二次是 `写入 1` 而不是 `同值重复 1` —— 冲突拒收的统计与防线在同事务第二次调用时**一起失效**，错误以 IntegrityError 的形式推迟到 flush 才爆。

**影响面**：当前无触发调用方（e2e 每文档一次 commit；集成测试显式 flush）。P4 之后任何"同一事务多文档 / 同文档重试"的调用方都会踩；且表现形式是数据库层异常，不是 committer 承诺的"留痕拒收"，违反"冲突不静默"的设计意图。

**修正建议**（待确认后修）：在 `commit_facts` 循环开始前 `await session.flush()`（flush ≠ commit，不破坏"事务由调用方给"的约定），把前提收回函数内部；退而求其次是 docstring 明写"同一事务多次调用之间调用方必须 flush"。同步在集成测试加一条：同事务两次 commit 同身份 → `duplicates=1 / written=1` 且 flush 不炸（失败样例直接变用例）。

**回归测试建议**：`tests/test_facts_committer_integration.py` 增补"同事务重复提交不炸不翻倍"；变异：去掉新增的 flush → 用例应变红。

## F-02（高）抽取层 gap 一条都不进 `fact_gaps`，I5 的诊断承诺只覆盖 committer 两条路径

**位置**：`backend/app/facts/extractor.py:475-491`（`extract_facts` 返回的 `gaps` 无落库消费方）；`backend/app/facts/metric_dict.py:24-26`（docstring 承诺"未匹配的标签进 fact_gaps，由人决定是加别名还是这个科目本就不抽"）；ARCHITECTURE.md:379（"抽不出来就不写入 facts，而是写进 fact_gaps 表用于诊断"）。

**为什么是问题**：`extract_facts` 返回 `(candidates, gaps)`，而**全部现有消费方都把 gaps 丢掉了**——e2e / 评测 / 探针脚本统一写作 `candidates, _gaps = extract_facts(...)`。落进 `fact_gaps` 的只有 committer 自己产生的两类：口径不全、溯源失败。抽取层最大量的缺口（标签未匹配、报表类型不符、行内无可归属期间的数值、other 表、期间列未识别）在库里**不可查**。

**复现**（真库，单事务 + rollback，探针 E4 段为 aapl-10k 建齐 table_cells）：

```bash
cd backend
.venv/Scripts/python.exe var/_p2rev_db_probe.py     # E4 段
```

真实输出：

```text
=== E4: 真实样本（aapl-10k）抽取 gap vs 落库 fact_gaps ===
  extract_facts 抽取层 gap: 121 条（labels+原因）
  commit_facts: 写入 57 / 冲突拒收 2 / 同值重复 0 / 缺口 0 / 溯源失败 0
  落库 fact_gaps 新增: 0 条
```

121 条抽取层 gap（含"标签未匹配到指标"这类最该被人看的）对应 `fact_gaps` 新增 **0 条**。这也意味着 P2-2 记录里的"缺口 0→16"只是 committer 口径，抽取层缺口从未进入任何统计。

**影响面**：I5 的"必须能查为什么"对最大一类缺口失效；"由人决定加别名还是不抽"的工作流没有数据入口；缺口类型统计（哪类标签老是匹配不上）做不了。

**修正建议**（待确认后修）：在落库路径把 `ExtractionResult.gaps` 写进 `fact_gaps`（`ExtractionResult` 已带 `table_ordinal`，`fact_gaps.label/reason/missing_fields` 字段够用；label 已带小节前缀信息，reason 是中文分类）。先接进 e2e 与未来的 ingest pipeline，再谈 API。若有意暂不落库，则应改 `metric_dict.py` docstring 与 TODO，别让承诺空转。

**回归测试建议**：e2e/集成级断言"aapl-10k 抽取层 gap 数 == 该文档 fact_gaps 行数"（当前 121 vs 0，修复后应相等）；单测覆盖每条 gap reason 的映射。

## F-03（中）`superseded_by` 版本链在当前 schema 下不可写

**位置**：`backend/app/db/models/facts.py:191-204`（`uq_facts_identity` 六列唯一，不区分是否已被取代）。

**为什么是问题**：ADR-0021 §4 的版本链与 `query.py:18-20 / :126` 的 `superseded_by IS NULL` 过滤都假设"同一身份可以同时存在旧行（`superseded_by` 非空）与新行"。但往库里插新行的那一刻，它与旧行身份完全相同 → 直接撞唯一索引。写入路径不存在。

**复现**（真库，探针 E3 段）：

```bash
cd backend
.venv/Scripts/python.exe var/_p2rev_db_probe.py     # E3 段
```

真实输出：

```text
=== E3: superseded 版本链不可写：同身份插新行即撞 uq_facts_identity ===
  插入新行即 IntegrityError: <class 'asyncpg.exceptions.UniqueViolationError'>: duplicate key value violates unique constraint "uq_facts_id...
DETAIL:  Key (entity_id, metric_code, period_end, scope, unit, scale)=(dc97d0b8-..., total_assets, 2024-12-31, consolidated, million, 1000000) already exists.
```

**影响面**：更正公告（restatement）场景没有落地路径；`query_facts(include_superseded=True)` 与 `FactView` 的版本语义对真实数据是死代码。不是当前 bug（没有写入方），是**修不了 ADR-0021 §4 的 schema 阻塞**。

**修正建议**（待确认后修，属 schema 决策）：迁移把 `uq_facts_identity` 改成部分唯一索引（`CREATE UNIQUE INDEX ... ON facts (...) WHERE superseded_by IS NULL`），ADR-0021 回写一笔；配套 `_existing_fact_query` 加 `Fact.superseded_by.is_(None)` 过滤（见 F-07）。

**回归测试建议**：集成测试造"旧行 + superseded 新行"两行：`include_superseded=False` 只见新行、True 两行都见；升级流程（insert new + update old.superseded_by）不炸。

## F-04（中，潜伏）中文别名包含匹配把"扣非净利润"收编成 `net_income`

**位置**：`backend/app/facts/metric_dict.py:744-761`（包含匹配的词边界 `(?<![a-z\-])...(?![a-z\-])` 只防拉丁字符与连字符）；`net_income` 的别名 `"净利润"`（`models.py:485` 附近字典定义）。

**为什么是问题**：中文没有词边界，别名的前后向断言对中文字符全部放行。A 股常见的"扣除非经常性损益后的净利润"（主要会计数据表 / 附注的强制披露行）含子串"净利润" → 命中 `net_income`。若该行落在被分类为**利润表**的表里并排在真"净利润"前面，Committer 的 first-writer-wins 会让**扣非值留下、真值被当冲突拒收** —— 与 F 系列一直在治的"同名不同数"同族，且更隐蔽（不是冲突，是静默选错）。

激活条件说清楚（不夸大）：探针只证明"匹配层会收编"；收编能否变成错事实，还要求该行所在表被 `statement_kind` 分类成 `income_statement`。P2-5 记录显示平安银行 11 条候选"全来自管理层讨论表"，说明分类器把很多 A 股表判为 `other`（不抽）—— 所以 today 不可达；但"主要会计数据表被判成利润表"或附注里的扣非披露行落在利润表分类表里， miss 一次就静默错。随 A 股期间列修复（P2-5 下一步）必须一起处理。

**复现**（纯函数）：

```bash
cd backend
.venv/Scripts/python.exe -c "
from app.facts.metric_dict import match_metric
for lb in ['扣除非经常性损益后的净利润','扣非净利润','净利润','营业总成本']:
    m = match_metric(lb); print(lb, '->', m.code if m else None)
"
```

真实输出：

```text
扣除非经常性损益后的净利润 -> net_income
扣非净利润 -> net_income
净利润 -> net_income
营业总成本 -> None
```

（"营业总成本 → None"是**正确**行为：它不含"营业成本"子串。反面对照说明这不是"中文一律乱命中"，而是特定子串关系。）

**影响面**：A 股路径（P2-5 的下一步）。美股不受影响（英文词边界有效）。

**修正建议**（待确认后修，可与 P2-5 的 A 股复测同一轮做）：两条路，建议先做 (a)：(a) 给 `net_income` 加中文排除短语（`"扣除非经常性损益"` / `"扣非"`，排除机制已支持且已归一化）；(b) 中文侧边界规则（别名后不许紧跟 CJK 字符）——更通用但波及面大，需全字典回归。修完 `metric_dict` 对 A 股的覆盖声称仍要等复测（P2-5 结论不变）。

**回归测试建议**：`TestExcludeList` 增补中文用例：`match_metric("扣除非经常性损益后的净利润") is None`、`match_metric("扣非净利润") is None`、`match_metric("净利润").code == "net_income"` 不受影响；顺带钉住 `营业总成本 → None`。

## F-05（低-中，潜伏）`_month_day_of` 吞掉月份后四位年的前两位；裸 30 天月份兜底 31 会 ValueError

**位置**：`backend/app/facts/calendar.py:43-47`（`_MONTH_DAY_RE` 的 `(\d{1,2})?`）与 `:84-91`（`_month_day_of` 无日时兜底 `day=31`）、`:124-126`（`date(year, md[0], md[1])` 无夹紧）。

**为什么是问题**（两条路径，同一根因）：

1. **静默错日期**：`February 2025` 的日组贪婪匹配四位年的前两位 → `(2, 20)` → `period_end=2025-02-20`，且 `precision=exact`、confidence 0.9 —— 下游无法察觉。
2. **硬崩溃**：裸月份（无日）兜底 31 → `November`/`September`/`April`/`February` 等 30 天或 2 月 → `date(2025, 11, 31)` ValueError，`detect_period_columns` 无捕获 → 整份文档抽取崩。现有测试 `test_full_month_names` 钉的 `March → (3, 31)` 是"月末兜底"的意图，但意图与实现（吞年数字 / 不夹紧）不一致。

**实测状态**（重要，不夸大）：对 10 份真实 SEC 样本全量扫描（`var/_p2rev_cal_probe.py` + `var/_p2rev_cal2.py`）：

- "月+4位年"形态 **122 处**（gs-10k 的 `As of December 2025` 是大头，jd-20f 表271 `May 2035`、ko-10k 表8 `October 2022` 等）；
- 裸月份单元格 **13 处**，其中 4 处（jpm 表40 / gs 表75/181/183 的 `November`/`September`）会触发 ValueError；
- **但上述命中全部落在 `statement_kind == "other"` 的表** —— `detect_period_columns` 对 other 表在扫描前就返回 `{}`（`calendar.py:250-253`），三大报表类表中"月+年"命中 **0 处**。所以**当前语料不可达**，属新语料形态风险（A 股 / 港股 / 版式更松的申报）。

**复现**（纯函数 + 合成表）：

```bash
cd backend
.venv/Scripts/python.exe -c "
from app.facts.calendar import _month_day_of, detect_period_columns
from app.ingest.models import TableData, StatementKind, Extractor
print(_month_day_of('February 2025'), _month_day_of('February'))
t = TableData(grid=[['February 2025','2024'],['Total assets','1','2']],
              statement_kind=StatementKind.BALANCE_SHEET, ordinal=0,
              unit='million', scale=1000000, extractor=Extractor.HTML_TABLE)
print(detect_period_columns(t))
"
```

真实输出：

```text
(2, 20) (2, 31)
{0: ColumnPeriod(period_end=datetime.date(2025, 2, 20), precision='exact'), 1: ColumnPeriod(period_end=datetime.date(2024, 2, 20), precision='exact'), 2: ColumnPeriod(period_end=datetime.date(2024, 2, 20), precision='exact')}
```

（2025-02-20 应为 2025-02-28；`(2, 31)` 进 `date()` 即 ValueError。）

**修正建议**（待确认后修）：日组加"后面不许再跟数字"的约束（`(\d{1,2})?(?!\d)`，回退后 `February 2025` 取无日）；无日时不在 `_month_day_of` 里拍 31，改为返回 `day=None`，由 `_scan_column_periods` 用 `calendar.monthrange(year, month)[1]` 取该年该月真实月末（同时消灭 ValueError 路径）。

**回归测试建议**：`_month_day_of("February 2025")` 无日、`detect_period_columns` 对 `February 2025` 表头给出该年 2 月末；裸 `November` + 同年份 → 11 月末不炸；用 jd-20f 表271 的 `May 2035` 原样钉一个真实形态。

## F-06（低-中）`unit_source` 与 `period_precision` 都由 `confidence < 0.8` 一个阈值推导

**位置**：`backend/app/facts/committer.py:297-298`（写 Fact 时两个三元表达式）与 `:306-313`（`_is_inherited`）；`extractor.py:386-388` 是 confidence 的唯一赋值处。

**为什么是问题**：`confidence` 现在只由 `period.precision` 决定（0.9 / 0.7 两档），所以推导恰好正确。但 `unit_source`（单位是不是继承来的）与 `period_precision`（日期是不是补的）是两个独立语义，各自由一个有消费者的字段（`FactView.is_inherited_unit`、P2 冲突降权规划）承担。通道 B（LLM）或任何以非期间原因降低 confidence 的抽取，都会顺带把单位错标 `inherited`、期间精度错标 `year` —— 两个消费者拿到错值且无从分辨。

**复现**（纯函数）：

```bash
cd backend
.venv/Scripts/python.exe -c "
from decimal import Decimal
from datetime import date
from app.facts.committer import _is_inherited
from app.facts.models import FactCandidate, PeriodType, Scope
c = FactCandidate(metric_code='total_assets', value=Decimal(1), source_table_ordinal=0,
    source_cell=(0,1), period_end=date(2025,3,31), period_type=PeriodType.POINT_IN_TIME,
    scope=Scope.CONSOLIDATED, unit='million', scale=1000000, confidence=Decimal('0.75'))
print(_is_inherited(c), c.confidence < Decimal('0.8'))
"
```

真实输出：`True True` → 该候选落库会同时得到 `unit_source=inherited` 与 `period_precision=year`，而它的期间其实是 `exact`。

**影响面**：今天无错（单一赋值源）；是通道 B 与"confidence 语义扩展"的前置坑。TODO"挂着的小项"第一条（`unit_source` 做成显式字段）正是这个，本轮把它升级为带证据的契约问题。

**修正建议**（待确认后修）：`FactCandidate` 增加显式 `period_precision: PeriodPrecision` 与 `unit_source: UnitSource`（或 `unit` 的来源标记），extractor 照填、committer 照抄不再推导；`is_complete()` 不变。这是通道 B 落地的前置，建议排在 P2 收官或通道 B 开工前。

**回归测试建议**：单测：confidence=0.75 但 exact 的候选 → 落库 `unit_source=table / period_precision=exact`；extractor 产出的 year 精度候选 → `period_precision=year`。

## F-07（低）`fact_gaps` 无唯一约束重跑翻倍；`_existing_fact_query` 不过滤 `superseded_by`

**位置**：`backend/app/db/models/facts.py:207-232`（`fact_gaps` 无任何唯一约束）；`backend/app/facts/committer.py:131-147`（冲突查询不带 `superseded_by` 条件）。

**复现**（真库，探针 E2 段，同事务两次提交同一不全候选）：

```text
  两次报告: 写入 0 / 冲突拒收 0 / 同值重复 0 / 缺口 1 / 溯源失败 0 | 写入 0 / ... 缺口 1 ...
  fact_gaps 行数: 2（无唯一约束 → 重跑即翻倍）
```

**影响面**：gap 统计随重跑漂移（数字漂移红线）；facts 侧有 uq 兜底、gaps 侧什么都没有。`_existing_fact_query` 今天不可达（F-03：版本链写不进去），但 F-03 一修（同身份可存在旧+新两行），它就会 `MultipleResultsFound`。

**修正建议**（待确认后修）：`fact_gaps` 加 (entity_id, metric_code, document_id, label, source_table_ordinal, source_row) 唯一约束或 upsert 语义；`_existing_fact_query` 与 F-03 的迁移同步加 `Fact.superseded_by.is_(None)`。

**回归测试建议**：同事务两次提交同一不全候选 → fact_gaps 1 行（失败样例变用例）；F-03 修好后 `_existing_fact_query` 只返回非 superseded 行。

## F-08（信息）无生产消费方 + 一处 docstring 漂移

1. `commit_facts` 在 `backend/app/` 内**没有任何调用方**（grep 证实：只有 `committer.py` 自身定义与 e2e/测试）。"事实的唯一落盘入口"目前是管道规范而非接线事实。P4 接入 API 时连 F-01 的契约一起定（含"谁给事务、谁 flush、失败的 API 语义"）。
2. `extractor.py:14-15` docstring 说"取该行**第一个**能 parse 出数字、且其列有期间的格子作为值"，实现是按**每个期间组各取第一个**（`_value_cells_by_period`，P2 修同期对比时改的）。docstring 落后于实现一行，下轮顺手订正，防后人按旧文档改错。

## 明确不改的地方（防后人"优化"）

- `match_metric` 的每次正则编译：实测 0.1 ms/次，不加缓存（re 内部已缓存，再套一层只会多一类失效）。
- `autoflush=False` 本身：与 `ingest/store.py` 既定约定一致，是有意设计；要改的是 `commit_facts` 的自洽（F-01），不是 session 配置。
- `_PAGE_FURNITURE_MAX_LEN = 60` 的长度判据与 VIE 状态机的显式措辞白名单：都是实测踩坑后收窄的边界（extractor.py 注释有案可查），不因"看起来糙"放宽。
- `exclude` 短语清单：e2e 已证明"加 `exclude merchant deposits` 是错的"（会误杀真实科目），扩充必须有探针。
- `resolve_scopes` 的 TABLE 块下标对齐：核实为正确机制（见上表），与 `unit_inherit` 同源。

## 复跑方法（精确命令）

```bash
cd backend
# 测试基线（本审查的通过数出处）
.venv/Scripts/python.exe -m pytest tests/test_facts_extractor.py tests/test_facts_query.py -q        # 72 passed
.venv/Scripts/python.exe -m pytest -m integration tests/test_facts_committer_integration.py tests/test_facts_query_integration.py -q  # 10 passed

# F-04 / F-05 / F-06 纯函数探针：见各发现内的一行命令
# F-01 / F-02 / F-03 / F-07 真库探针（单事务 + rollback，不留数据）：
.venv/Scripts/python.exe var/_p2rev_db_probe.py
# F-05 语料扫描（"月+年"与裸月份在 10 份样本中的落点与 statement_kind）：
.venv/Scripts/python.exe var/_p2rev_cal_probe.py
.venv/Scripts/python.exe var/_p2rev_cal2.py
```

注意：`backend/var/` 被 `.gitignore` 忽略，探针不在版本控制内 —— 本记录附录 A/B 收录全文，复跑需先落盘；若修 F-01~F-07 时这些探针要长期保留，建议随修复提交一个 `scripts/p2_facts_contract_probe.py`（主题命名，入库）。

---

## 附录 A：DB 探针全文（`backend/var/_p2rev_db_probe.py`）

```python
# P2 审查探针 4（DB 层，只读：外层 rollback，不给开发库留数据）
import asyncio, uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from app.config.settings import EnvSettings
from app.db.session import init_engine, get_session_factory, dispose_engine
from app.db.models.facts import Entity, Fact, FactGap
from app.db.models.ingest import Document, Table, TableCell
from app.facts.committer import commit_facts, seed_metric_dict, _existing_fact_query
from app.facts.extractor import extract_facts
from app.facts.models import FactCandidate, PeriodType, Scope
from app.ingest.models import Extractor, SourceKind
from app.ingest.parser import parse_html_filing


async def seed_ids(s):
    await seed_metric_dict(s)
    entity = Entity(name=f"probe-{uuid.uuid4().hex[:8]}")
    s.add(entity); await s.flush()
    doc = Document(file_hash="f" * 64, source_kind=SourceKind.HTML_FILING, filename="probe.htm")
    s.add(doc); await s.flush()
    table = Table(doc_id=doc.doc_id, ordinal=1, n_rows=5, n_cols=3, extractor=Extractor.HTML_TABLE)
    s.add(table); await s.flush()
    cells = [TableCell(table_id=table.table_id, row_idx=r, col_idx=1, raw_text="x") for r in (2, 3)]
    s.add_all(cells); await s.flush()
    return entity.entity_id, doc.doc_id


def cand(cell_row, value, **over):
    d = dict(metric_code="total_assets", value=value, source_table_ordinal=1,
             source_cell=(cell_row, 1), label="Total assets", period_end=date(2025, 12, 31),
             period_type=PeriodType.POINT_IN_TIME, scope=Scope.CONSOLIDATED,
             unit="million", scale=1_000_000)
    d.update(over)
    return FactCandidate(**d)


async def main():
    settings = EnvSettings()
    init_engine(settings.database_url)
    factory = get_session_factory()
    async with factory() as s:
        entity_id, doc_id = await seed_ids(s)

        print("=== E1: 同事务内两次 commit_facts（完整候选，模拟'重跑同一文档'） ===")
        complete = [cand(2, Decimal("1000"))]
        c1 = await commit_facts(s, entity_id=entity_id, document_id=doc_id, candidates=complete)
        c2 = await commit_facts(s, entity_id=entity_id, document_id=doc_id, candidates=complete)
        print(f"  第一次: {c1.summary()}")
        print(f"  第二次: {c2.summary()}")
        try:
            await s.flush()
            n = (await s.execute(select(func.count()).select_from(Fact))).scalar()
            print(f"  flush 成功，facts 行数: {n}")
        except IntegrityError as e:
            print(f"  flush 时 IntegrityError: {str(e.orig)[:150]}")
            await s.rollback()
            entity_id, doc_id = await seed_ids(s)

        print("\n=== E2: 口径不全候选两次提交 → fact_gaps 行数 ===")
        incomplete = [cand(2, None, scope=None)]
        r1 = await commit_facts(s, entity_id=entity_id, document_id=doc_id, candidates=incomplete)
        r2 = await commit_facts(s, entity_id=entity_id, document_id=doc_id, candidates=incomplete)
        await s.flush()
        n = (await s.execute(select(func.count()).select_from(FactGap))).scalar()
        print(f"  两次报告: {r1.summary()} | {r2.summary()}")
        print(f"  fact_gaps 行数: {n}（无唯一约束 → 重跑即翻倍）")

        print("\n=== E3: superseded 版本链不可写：同身份插新行即撞 uq_facts_identity ===")
        await commit_facts(s, entity_id=entity_id, document_id=doc_id,
                           candidates=[cand(3, Decimal("2000"), period_end=date(2024, 12, 31))])
        await s.flush()
        old = (await s.execute(select(Fact).where(Fact.metric_code == "total_assets",
                Fact.period_end == date(2024, 12, 31)))).scalars().one()
        try:
            new_fact = Fact(entity_id=entity_id, metric_code="total_assets", scope="consolidated",
                            period_type="point_in_time", period_end=date(2024, 12, 31),
                            unit="million", scale=1_000_000, value_num=Decimal("2001"),
                            source_cell_id=old.source_cell_id, source_table_ordinal=1,
                            source_row=3, source_col=1, label="Total assets")
            s.add(new_fact); await s.flush()
            print("  插入成功（异常：版本链同身份两行居然能共存）")
        except IntegrityError as e:
            print(f"  插入新行即 IntegrityError: {str(e.orig)[:110]}")
        await s.rollback()
        entity_id, doc_id = await seed_ids(s)

        print("\n=== E4: 真实样本（aapl-10k）抽取 gap vs 落库 fact_gaps ===")
        sample = sorted(Path("var/samples").glob("html/aapl-10k.htm"))[0]
        result = parse_html_filing(sample.read_bytes(), filename=sample.name)
        cands, gaps = extract_facts(result.tables, result.blocks)
        entity2 = Entity(name=f"probe2-{uuid.uuid4().hex[:8]}")
        s.add(entity2); await s.flush()
        doc2 = Document(file_hash="a" * 64, source_kind=SourceKind.HTML_FILING, filename="aapl-10k.htm")
        s.add(doc2); await s.flush()
        for ordinal in sorted({c.source_table_ordinal for c in cands}):
            grid = result.tables[ordinal].grid if ordinal < len(result.tables) else []
            n_rows = max([len(grid), *[c.source_cell[0] for c in cands
                                       if c.source_cell and c.source_table_ordinal == ordinal]]) + 1
            n_cols = max([len(grid[0]) if grid else 0, *[c.source_cell[1] for c in cands
                                       if c.source_cell and c.source_table_ordinal == ordinal]]) + 1
            t = Table(doc_id=doc2.doc_id, ordinal=ordinal, n_rows=n_rows, n_cols=n_cols,
                      extractor=Extractor.HTML_TABLE)
            s.add(t); await s.flush()
            for r in range(n_rows):
                for c in range(n_cols):
                    s.add(TableCell(table_id=t.table_id, row_idx=r, col_idx=c, raw_text="x"))
        await s.flush()
        before = (await s.execute(select(func.count()).select_from(FactGap))).scalar()
        rep = await commit_facts(s, entity_id=entity2.entity_id, document_id=doc2.doc_id, candidates=cands)
        await s.flush()
        after = (await s.execute(select(func.count()).select_from(FactGap))).scalar()
        print(f"  extract_facts 抽取层 gap: {len(gaps)} 条（labels+原因）")
        print(f"  commit_facts: {rep.summary()}")
        print(f"  落库 fact_gaps 新增: {after - before} 条")

        await s.rollback()
    await dispose_engine()
    print("\n（已 rollback，开发库无残留）")


asyncio.run(main())
```

## 附录 B：语料扫描探针要点（`backend/var/_p2rev_cal_probe.py` / `_p2rev_cal2.py`）

两个脚本做一件事：对 `var/samples/{html,html-new}/*.htm` 逐表扫前 8 行，找出"月份+4位年"与"裸月份"单元格，报出所在表与 `statement_kind`，并合成"表头 = February 2025"的表喂给 `detect_period_columns`。结论数字已引在 F-05（122 / 13 / 4 处，全部 `other` 表；三大报表类 0 命中）。合成表示例：

```python
from app.facts.calendar import detect_period_columns
from app.ingest.models import TableData, StatementKind, Extractor
t = TableData(grid=[["February 2025", "2024"], ["Total assets", "1", "2"]],
              statement_kind=StatementKind.BALANCE_SHEET, ordinal=0,
              unit="million", scale=1000000, extractor=Extractor.HTML_TABLE)
# 实际输出：{0: ColumnPeriod(2025-02-20, 'exact'), 1: ..., 2: ...}  ← 2-20 应为 2 月末
```
