# P2-1 修复记录：A 类冲突（同名不同数）—— 四层防线（2026-09-22 深夜）

> 对象：`backend/app/facts/`（`metric_dict` / `extractor` / `models` / `committer`）。
> 关联：[TODO P2-1](../TODO.md)（四个点名实例 + `MetricDef.exclude` 做法）、
> [2026-09-22-p2-facts-e2e](2026-09-22-p2-facts-e2e.md) §2（冲突三分类的出处）。
> 探针：`scripts/p2_a_conflict_probe.py` / `scripts/p2_scope_probe.py` /
> `scripts/p2_table_dump.py` / `scripts/p2_table_context.py`（均已入库）。

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-09-22 夜 | `07b4ff1`（P2-1 修复前） | 10 份本地真实 SEC 申报 × 通道 A | A 类冲突 **308 组**、候选 1970、外部真值 13/13 —— e2e 记录的四例只是冰山一角 |
| 2026-09-22 夜 | 本提交（四层防线） | 同上 + 探针口径与落库语义对齐 | A 类冲突 **155 组**、候选 1531、外部真值 13/13；残留全部有归属，见 §5 |

> 复跑命令见 §6。A/B 都只读样本、不碰库；开发库当晚不可达（PG 5432 超时），
> 落库级 A/B（`scripts/p2_facts_e2e.py`）**未复跑**，留给有库环境 —— 探针级
> 冲突身份与 `commit_facts` 唯一索引六列一致，结论方向不受影响，但
> "拒收数"这个落库后数字本轮没有重测。

## 1. 排查结论：四个点名实例，四个不同的病灶

e2e 记录 §2 说做法是"给 `MetricDef` 加 exclude 列表"，并点名四例。
逐例挖到真实表之后发现：**exclude 只治得了一个**，另外三个的病灶在别处。
两处对 e2e 记录的订正也在这里。

| e2e 点名 | 真实位置（表/行） | 实际是什么 | 病灶 | 修法 |
|---|---|---|---|---|
| `total_liabilities` 714,121 / 1,804,227 | baba 表13 r21 `Total liabilities, mezzanine equity and equity`；jd 表81 r35 同句式 | 负债+夹层+权益三者合计（值=资产总计） | 别名前缀抢中 | ✅ exclude `mezzanine equity` |
| `total_assets` 1,764,829 / 159,545 | baba **表33**（引导句 [977] "financial information of the consolidated **VIEs**"） | **VIE 简明报表**（子集主体，既非合并也非母公司） | scope 漏判 + 那句里的 "consolidated" 反把表设成合并 | scope 状态机（§3.3） |
| `total_loans` 1,493,429 / 1.83 | jpm 表64 r47 `Allowance for loan losses to total retained loans` | 损失准备**率**行（%） | 裸别名 `loans` 命中 | ✅ exclude `allowance for loan losses` |
| `deposits` 12,737 / -560 | baba 表25 r29（负债余额）vs 表30 r28（现金流转出） | 同一科目的"变动行 vs 余额行" | **报表类型不匹配** | 报表类型门（§3.2） |

**对 e2e 记录的两处订正**（都有表为证）：

1. e2e 原文建议"`deposits` 不许匹配 `Merchant deposits`"——**实测是错的**。
   baba 表25 的 `Merchant deposits` 12,737 是资产负债表上的真实科目，
   加了这条 exclude 会把**正确的那条一起杀掉**。两行标签逐字相同，
   能区分它们的只有"数字出自哪张报表"。
2. e2e 原文说 159,545 是"BABA VIE 明细表的 **Parent 列**"——表33 是单列
   VIE 简明表，**没有 Parent 列**（有 Parent/Consolidated Total 列的是
   VIE 之外的凝结合并表，那种走期间列组的 segment 模式只认 Consolidated Total）。
   159,545 是**整张表**的口径问题，不是列选择问题。

## 2. 修了什么

四层防线，全部按"失败样例变用例"配了回归测试（§4）。

### 3.1 第一层：`MetricDef.exclude`（P2-1 原定做法）

`match_metric` 的候选循环改为：候选指标的排除短语命中标签 → 跳过该候选，
继续找更长的其他别名；全部作废 → None（进 `fact_gaps`，不猜）。
排除短语与别名同一套词边界规则（两侧不许紧跟字母/连字符）。
新增排除（每一条的来由都写在 `metric_dict.py` 对应条目的注释里）：

| 指标 | 排除短语 | 治的行 |
|---|---|---|
| `total_liabilities` | `mezzanine equity`、`measured at fair value` | 负债+夹层+权益合计、公允价值层级附注的"总负债" |
| `total_assets` | `acquired`、`measured at fair value` | 企业合并附注的收购日账面、公允价值层级附注的子集 |
| `total_loans` | `allowance for loan losses` | 损失准备/贷款比率行（1.83 / 1.87 / 1.75） |
| `income_tax_expense` | `before` | `Income before provision for income taxes`（税前利润，aapl 三年全中） |
| `net_income` | `attributable`、`per share` | 归属普通股股东变体、每股收益行（值差两个数量级） |
| `cash_and_equivalents` | `equivalents and` | 现金+短期投资合并行 |
| `short_term_investments` | `cash and cash equivalents and` | 同上（合并行在上一条被排除后会落到这里） |

顺带补一条别名：`total_liabilities_and_equity` 加 `total liabilities and
stockholders' equity`（撇号变体）—— msft / amzn / jpm 的该行归一化后带撇号，
原来因此被 `total_liabilities` 前缀抢走，现在归位到正确指标（排除不是终点，
更长的别名仍可接住，已有测试钉住）。

### 3.2 第二层：报表类型门（`extractor.py`）

`metric.statement != table.statement_kind` → gap（`指标与报表类型不符`）。
治"同一指标名下混着不同计算口径"里最大的一类：现金流量表**变动行**以词面
命中资产负债表科目。表见 §1 第四行。现金 flow 表自己的指标（cfo/cfi/cff/
net change）不受影响，已用测试对照钉住（防"门做成一刀切"）。

### 3.3 第三层：实体级表不进合并口径（`resolve_scopes` 状态机重写）

阅读顺序上的小节状态机，优先级：`未定 < consolidated(弱:正文提及) <
parent(强:披露句式) < VIE(引导句)`。三条实测出来的规则：

1. **强标记无条件生效**：`parent company only` / `Parent Company-only` /
   `母公司` / `本部`（正则在 `_SECTION_PARENT_RE`），外加**单体简明报表标题**
   （`Group Inc. - Condensed Balance Sheets` 这类不含 consolidated 的
   condensed 标题 —— gs 表460-464 的母公司简明表靠这条）。
   裸 "parent company" **不作数**：实测它在正文里 95% 是噪声（jpm 解困策略段、
   gs PRA 描述段），基线曾因此把 11 张正常表误标母公司。
2. **弱 consolidated 只在未定时生效**：jd [3604] 一句 "...disclosed in the
   consolidated financial statements"（引用不是口径）实测把已生效的母公司小节
   改回合并，基线的 jd 母公司表因此全丢 scope。
3. **VIE 引导句有界**：`following table/financial information ... VIEs` 触发
   后，该小节内的表连文档级合并回退都禁用（VIE 简明表是另一个报告主体的数字）。
   边界：穿得过页眉家具（页码/目录，判据只有长度 ≤60），遇到换话题的正文即清零
   —— jpm 的 VIE 附注表就夹在主表后面，无边界状态会把后面的主表全标成非合并。
   试过把 "NOTES TO ... FINANCIAL STATEMENTS" 跑页眉也算家具，实测它把 jpm 的
   免责句也算进去、VIE 状态会多活一张主表，已弃用（注释在代码里）。

### 3.4 第四层：裸标签优先（`extract_table`）

匹配顺序从"先试拼小节前缀的长标签"改为"**先裸标签，前缀兜底**"。
前缀的存在意义是救 `Current assets:` 小节里只有一个 `Total` 的行（命中
`current assets total` 别名）；但先试前缀时，**小节名自己的别名**会抢中行：
aapl 利润表 `Operating expenses` 小节下的 `Operating income` 行被抢成
`total_operating_expenses`，`Net income` 行同理。实测过去掉前缀兜底会让
aapl 的 net_sales/cost_of_revenue 真值 MISS（`Products` / `Services` 行
只能靠前缀命中），所以兜底保留、只是排在裸标签之后。

### 3.5 顺带修掉存量：mypy 6 错（上一提交 `07b4ff1` 带进门的）

`commit_facts` 6 个类型错误（`_existing_fact_query` 缺返回注解 + None 流进
`where()`；`source_cell` 可空下标 ×4）。修法：where 条件显式拼接 + None 分支；
`source_cell` 绑局部变量 + fail-loud 断言（`is_complete()` 已拦截，
`# pragma: no cover` 标注为不可达分支）。**这轮之前质量门的 mypy 是红的**，
`07b4ff1` 提交时没有发现。

## 4. 测试与变异测试

| 项 | 数字 | 命令 |
|---|---|---|
| `test_facts_extractor.py` | **50 passed**（原 24，本轮 +26） | `pytest tests/test_facts_extractor.py` |
| 全量单测 | **617 passed**（原 591）/ 34 deselected | `pytest --cov=app --cov-report=term-missing` |
| 覆盖率 | **89.62%**（阈值 fail_under=89） | 同上 TOTAL 行 |
| ruff check / format | 全过（app + tests + ../scripts） | `ruff check app tests ../scripts` |
| mypy | Success（76 文件，含修掉的 6 错） | `mypy app` |

**变异测试**（逐条回退修复，证明断言真的会红，不是恒真空断言）：

| # | 变异 | 结果 |
|---|---|---|
| M1 | 去掉 `mezzanine equity` 排除 | RED ✓ |
| M2 | 去掉 `before` 排除 | RED ✓ |
| M3 | 去掉 `per share` 排除 | RED ✓ |
| M4 | 去掉 `equivalents and` 排除 | RED ✓ |
| M5 | 去掉报表类型门 | RED ✓ |
| M6 | 裸标签优先改回前缀优先 | RED ✓ |
| M7 | 去掉 VIE 引导句 | RED ✓ |
| M8 | 弱 consolidated 改为可覆盖 parent | RED ✓ |
| M9 | 去掉 condensed 单体标题判据 | RED ✓ |
| M10 | 页眉家具判据失效 | RED ✓（首版断言两种变异同结果 → 假绿，加强后转红） |

新增真实样本不变量 `test_named_conflicts_stay_separated`：四个点名实例 +
jd 母公司表，在 10 份真实申报上逐值断言"坏值不再出现、好值仍在"。
`test_every_candidate_has_complete_caliber` 的口径同步放宽为
"只允许缺 `scope`"（VIE / 母公司表的候选故意不给 scope，进 gaps）。

## 5. A/B 实测

### 5.1 主数字（10 份本地样本，探针口径与唯一索引六列一致）

| | 基线 `07b4ff1` | 本提交 | 说明 |
|---|---:|---:|---|
| A 类冲突组 | 308 | **155** | 同申报内、同身份、多个不同值 |
| 通道 A 候选总数 | 1970 | 1531 | 少掉的 439 是坏行（比率行/变动行/VIE 行/合并行） |
| 外部真值 | 13/13 | 13/13 | e2e §1 点名的值逐条在（aapl net_sales×3、cost_of_revenue×3、R&D、total_assets、net_income、msft total_revenue、baba total_assets、jpm total_assets/deposits） |
| scope 分布（合并/母/未解析） | 见下 | 见下 | 每一处变化都能指到具体表 |

> 探针口径说明：`scope=None` 的候选**自成一桶**而非默认算 consolidated ——
> 它们在库里 `is_complete()` 为假、进 `fact_gaps`，不会与合并口径撞索引。
> 探针必须与**落库后**的语义一致，否则把"没写进去的"算成冲突。

### 5.2 scope 解析分布（基线 → 现在）

| 样本 | 合并 | 母公司 | 未解析 | 变化解释 |
|---|---:|---:|---:|---|
| aapl | 50 → 50 | 0 → 0 | 12 → 12 | 无变化 |
| baba | 75 → 74 | 3 → 3 | 6 → 7 | 表33（VIE）正确转入未解析 |
| jpm | 616 → 634 | 57 → 32 | 6 → 13 | 57 张噪声 parent 回归合并；表333/550（VIE 附注）+9 转入未解析；表647-652 真母公司表保住 |
| msft | 76 → 76 | 0 → 0 | 7 → 7 | 无变化 |
| tsla | 76 → 76 | 0 → 0 | 10 → 10 | 无变化 |
| amzn | 79 → 79 | 0 → 0 | 13 → 13 | 无变化 |
| gs | 482 → 459 | 11 → 34 | 0 → 0 | 11 张噪声 parent 回归合并；Group Inc. 单体简明表（459-464 等 23 张）正确标 parent |
| jd | 98 → 92 | 0 → 3 | 4 → 7 | 表460-462（VIE）转未解析；表611/614/617（母公司）从"被 consolidated 引用句冲掉"修复为 parent |
| ko | 107 → 111 | 4 → 0 | 6 → 6 | 4 张噪声 parent 回归合并 |
| nvda | 57 → 57 | 0 → 0 | 7 → 7 | 无变化 |

### 5.3 残留 155 组的构成（按标签聚类的 top）

| 标签形态 | 组数约 | 性质 | 去向 |
|---|---:|---|---|
| `Revenue Provision for credit losses` / `Revenue Noninterest revenue` / `Revenue Net interest income` | 15+15+15 | **小节前缀污染**：jpm 非利息收入小节的节名 "Revenue" 以别名命中行 | 同一机制，见下"待决" |
| `Operating expenses Total operating expenses` / `Noninterest expense ...` | 12+12 | 跨表同指标（主表 + Selected 数据 + 分部表） | B/C 类，P2-3 / P2-4 |
| `Operating expenses Basic` / `Diluted` | 9+9 | 小节前缀污染：EPS 行被节名抢中（值已是每股金额） | 同上 |
| `Total net revenue` / `Net income` | 12+11 | 跨表重复（多数同值 = B 类无害；jpm 表72 有一条期间列误判，见下） | P2-3 + calendar |
| `Cost of sale Products` / `Services` 等分部行 | 11 | **C 类分部行** | P2-4 评测集判据 |

**待决（不凭感觉动）**：小节前缀污染还剩一类治不了的 —— 裸标签匹配不到、
前缀兜底又命中"节名自己的别名"（`Operating expenses` 节下的 `Diluted` 行）。
候选方案是"兜底时排除只由节名贡献的匹配"，但它会同时杀掉 aapl 靠前缀救的
`Products`/`Services` 行（§3.4 已述其承重），而分部行去留正是 P2-4 要评测集
回答的问题 —— 两个决策绑在一起，本记录只钉住现状，不动手。
另记一笔：jpm 表72 `Selected income statement data Net income` 有一条把
2023 年的值填到了 2024 期间列（58,471），是**期间列误判**（calendar 模块），
不是匹配问题，留给检索/日历复查。

## 6. 复跑方法

```bash
cd backend
# 探针级 A/B（只读样本，不碰库）：A 类冲突全量定位 + 四个点名指标候选 + 真值核对
.venv/Scripts/python.exe ../scripts/p2_a_conflict_probe.py        # 或从仓库根跑，见文件头
# scope 分布：每份样本 合并/母公司/未解析 的张数
.venv/Scripts/python.exe ../scripts/p2_scope_probe.py
# 定点看某张表的网格 / 它前后的块（定位用）
.venv/Scripts/python.exe ../scripts/p2_table_dump.py baba-20f 33
.venv/Scripts/python.exe ../scripts/p2_table_context.py baba-20f 33
# 测试与质量门（在 backend/ 下）
.venv/Scripts/python.exe -m pytest tests/test_facts_extractor.py -q
.venv/Scripts/python.exe -m pytest --cov=app --cov-report=term-missing
.venv/Scripts/python.exe -m ruff check app tests ../scripts
.venv/Scripts/python.exe -m mypy app
```

样本不存在时 `samples_html` 夹具返回空列表、不变量测试跳过（不是通过）；
本地样本用 `python scripts/p1_fetch_samples.py` 抓。

## 7. 下次重跑要动的

- **落库级 A/B 未做**（PG 不可达）：库环境恢复后跑 `scripts/p2_facts_e2e.py`，
  对比"写入 / 冲突拒收 / 缺口"三数与 e2e 记录的 426 / 550 / 0。
  本轮只保证了候选层与 scope 层，committer 的拒收数字没有重测。
- 残留 155 组的处置依赖 P2-4 评测集（分部行判据）与小节前缀兜底方案，
  两者建议一起拍板（§5.3）。
- `metric_dict` 表没有 `exclude` 列（ADR-0021 §5：代码是唯一事实来源，
  表只给人看与 SQL join）。若日后要把排除项也暴露给 SQL，需要一次
  schema 拍板 + 迁移。
