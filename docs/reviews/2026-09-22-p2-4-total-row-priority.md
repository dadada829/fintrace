# P2-4 判定与修复：表内合计行优先（2026-09-22 深夜）

> 对象：`backend/app/facts/`（`extractor` / `metric_dict`）+ 新评测集
> `scripts/p2_eval_set.py`。关联：[TODO P2-4](../TODO.md)、
> [P2-1 修复记录](2026-09-22-p2-1-a-class-conflicts.md)（残留 155 组的处置）、
> [e2e 记录](2026-09-22-p2-facts-e2e.md) §2（A/B/C 三分类）。
> 探针：`scripts/p2_eval_set.py` / `scripts/p2_a_conflict_probe.py`（均已入库）。

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-09-22 夜 | `12152b1`（P2-1 后） | 评测集 §A 表内判据 × 10 样本 | 合进行优先前：适用组 291，**38 组选错**（分部行/节名污染行抢先），候选 1531，A 类 155 组 |
| 2026-09-22 夜 | 本提交（表内合计行优先） | 同上 + §B 全流残留报告 | §A **38 → 0 失败**（规则丢弃 161 行）；A 类 **155 → 122 组**；§B 残留 4 例全在跨表（jpm），需表级排序 |

> 复跑命令见 §6。A/B 只读样本、不碰库；PG 当晚仍不可达，落库级数字未重测。

## 1. 问题：C 类分部行不是"要不要细分"，是"合计行被骗位置"

TODO P2-4 原文把 `Cost of sale Products`(194,116) 与 `Services`(26,844) 都匹配
`cost_of_revenue` 表述成"要不要拆成独立指标，需要评测集回答"。
评测集建成后发现这个问题问小了：**不管拆不拆，现状是合计行自己输了** ——
同一张表里分部行排在合计行前面，Committer 的 first-writer-wins 让
`query_facts(cost_of_revenue, aapl)` 返回 194,116（Products），而合计行
`Total cost of sales` 是 220,960。这是行选错误，与"要不要有分部指标"无关。

## 2. 评测集设计（怎么做到不循环论证）

`scripts/p2_eval_set.py`，两个判据分工明确：

**§A 表内判据（门）**：对每张表、每个 (指标, 期间)，若表内同时存在
①该指标**自己的合计行**（原始标签以 `total <别名>` 开头，两种形态都认：
`Total assets` 别名自带 total；`Total net sales` total 是行类型。允许复数 s
与脚注 `Total assets(a)`）与②其他行，则抽取后**组内每个存活候选的值都必须
等于合计行的值**。"是不是合计行"只看标签原文（从源格回读网格，**不能用
带小节前缀的全标签**——`Net sales Total net sales` 不以 total 开头，
v0 第一版就这样把 aapl 的真合计行全漏判了），与"匹配到哪个指标"解耦。

**§B 全流判据（残留报告，不设门）**：整条候选流按 Committer 的
first-wins 选值，与权威合计行比对。失败只分类报告，不当门——
跨表冲突（主表 vs MD&A vs 分部附表）是表级排序问题（ADR-0021 §3 的
"审计后报表 > 管理层讨论"），行级规则没有信号可判。

**不判定的两类**（单独计数）：合计行自相矛盾（分部附注表的 Total 行混入
同一身份，10 份样本 631 个身份）；该身份一个合计行都没有。

## 3. 修了什么

### 3.1 表内合计行优先（`extractor._prefer_own_total_rows`）

同表同指标同期间多行时，该指标自己的合计行胜出；被丢的行进 `fact_gaps`
（reason 记明"合计行优先"，防静默）。没有自有合计行时全部保留（宁缺勿滥）。
只治表内：跨表留给冲突消解层。

### 3.2 顺带修掉的三同类（都在真实样本上量到）

| 修 | 实测来源 | 说明 |
|---|---|---|
| `cash_and_equivalents` / `short_term_investments` 互排合并行（含逗号形态） | msft 表25、ko 表25、baba | `Total cash, cash equivalents, and short-term investments` 既不是纯现金也不是纯短投，**两个指标都不接**（此前它进 short_term_investments，值含现金） |
| `total_equity` 补撇号变体别名 | jpm 表648 | 缺 `total stockholders' equity` 时裸标签匹配落空，被小节前缀兜底抢成 short_term_borrowings（值还是母公司权益合计 362,438）——与 P2-1 给 `total_liabilities_and_equity` 补撇号变体是同一次坑 |
| `total_liabilities` 补 `assumed` 排除 | jpm 表653 | `Total liabilities assumed`（收购日账面），与已排除的 `Total assets acquired` 同类 |

## 4. A/B 实测

| | 基线 `12152b1` | 本提交 |
|---|---:|---:|
| §A 适用组 / 失败 | 291 / **38** | 304 / **0** |
| §A 规则丢弃行数 | 0 | 161 |
| §B 判定 / 失败 | —（未建判据） | 178 / 4（全 jpm 跨表） |
| A 类冲突组 | 155 | **122** |
| 通道 A 候选总数 | 1531 | 1381 |
| 外部真值 | 13/13 | **13/13**（清单口径订正，见下） |

**真值口径订正（重要）**：e2e 当年抽查的 aapl `net_sales` 307,003/294,866/
298,085 与 `cost_of_revenue` 194,116/185,233/189,282 **是 Products 分部行的值**
—— 值与源格逐一相符，但行选的是分部行。合计行优先后事实层拿的是合计值
416,161/391,035/383,285 与 220,960/210,352/214,137。探针真值清单已同步改
为合计行值（`scripts/p2_a_conflict_probe.py` 里有注释说明这次订正）。
即：**e2e 的"抽样核对正确"在行选择上有一半是错的**，这正是 P2-4 要治的东西。

§B 残留 4 例（全部 jpm，全部需要表级权威度，行级规则无信号）：

| 指标 | 合计行值 | 实选 | 性质 |
|---|---:|---|---|
| `noninterest_revenue` | 89,713（表97 调节表） | 84,973（表72 MD&A Selected 数据） | 跨表撞序：MD&A 表排在前 |
| `net_income` ×3 | 4,520 / 10,601 / 2,821 | 57,048 / 58,471（表72/97 主表） | 分部汇总表（表156，按业务分部年度汇总）的 `Total net income` 行与主表 `Net income` 撞身份。**实选值本身是 JPM 真实净利润**——判据误报，不是抽取错误 |

第 4 列第二类说明：行级规则分辨不了"哪张表的 Total 行更权威"。
建议下一步做**表级权威度**（信号候选：F 页位置 / 引导句 "audited" /
"by business segments" / "Parent Company-only"），与 ADR-0021 §3 的冲突
消解优先级一起拍板 —— 不凭感觉加。

## 5. 测试与变异测试

| 项 | 数字 |
|---|---|
| `test_facts_extractor.py` | **59 passed**（P2-4 起 +11） |
| 全量单测 | **627 passed**（原 617）/ 覆盖率 **89.75%**（阈值 89） |
| ruff / mypy | 全过 |

新增测试：合计行赢分部行（aapl 形态）、合计行赢节名污染行（aapl 实测）、
合并行不接管纯科目（msft/ko 实测）、无合计行全保留、**合并行排在纯合计行
之前仍必须纯合计赢**（边界判定的判别用例）、节名前缀不许抢别人的 total 行
（jpm 表648 实测）、真实样本 §A 不变量（`test_total_row_wins_within_table`）。

变异测试（逐条回退，证明断言真的会红）：

| # | 变异 | 结果 |
|---|---|---|
| M11 | 去掉合计行优先调用 | RED ✓ |
| M13 | 合计行优先改成保留全部 | RED ✓ |
| M14 | 去掉 `assumed` 排除 | RED ✓ |
| M15 | 两个指标的合并行逗号排除一起去掉 | RED ✓ |
| M16 | 合计行边界判定退回纯前缀 | RED ✓（补了"合并行在前"的判别用例后才转红） |
| M17 | 删掉 `total stockholders' equity` 撇号别名 | RED ✓ |

## 6. 复跑方法

```bash
cd backend
# 评测集：§A 是门（退出码非 0 = 合计行优先被破坏），§B 是残留报告
.venv/Scripts/python.exe ../scripts/p2_eval_set.py
# A 类冲突全量 + 外部真值（真值清单已按合计行口径订正）
.venv/Scripts/python.exe ../scripts/p2_a_conflict_probe.py
# 测试与质量门
.venv/Scripts/python.exe -m pytest tests/test_facts_extractor.py -q
.venv/Scripts/python.exe -m pytest --cov=app --cov-report=term-missing
.venv/Scripts/python.exe -m ruff check app tests ../scripts
.venv/Scripts/python.exe -m mypy app
```

## 7. 对 P2-2 `query_facts` 的意义

A 类冲突从 308（P2-1 前）降到 122，其中"同名不同数"最危险的形态
（分部行冒充合计）在**表内**已清零。剩余的 122 组构成见
`scripts/p2_a_conflict_probe.py` 输出：以跨表重复（主表 vs Selected 数据 vs
分部附表）与分部表 Total 行混入为主，都需要表级权威度。
**`query_facts` 可以开始写，但必须带 `scope` 过滤参数，且上线前应把
§B 的 4 例 jpm 跨表先处置**（或至少在文档里写明"MD&A 来源的值可能抢先"）。
