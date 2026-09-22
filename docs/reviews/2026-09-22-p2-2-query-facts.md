# P2-2 `query_facts` 落地记录（2026-09-22 深夜）

> 对象：`backend/app/facts/query.py`（新）+ `tests/test_facts_query.py`（单测）+
> `tests/test_facts_query_integration.py`（真库）+ `scripts/p2_facts_e2e.py`（改造）。
> 关联：[TODO P2-2](../TODO.md)、[ADR-0021](0021-facts-layer-schema.md) §3/§4、
> [P2-1 记录](2026-09-22-p2-1-a-class-conflicts.md)、
> [P2-4 记录](2026-09-22-p2-4-total-row-priority.md)。

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-09-22 夜 | `95b73ab`（P2-4 后） | 落库级 e2e（6 份已入库申报，单事务 + rollback） | **候选 976→632 / 冲突拒收 550→158 / 写入 458 / 缺口 0→16**；jd 的 16 条缺口是 VIE 表候选正确地拒绝猜 scope |
| 2026-09-22 夜 | 本提交（query_facts） | 单测 12 + 集成 5（真库）+ 变异 5 | 查询契约落地：scope 可过滤、排序确定、superseded 默认隐藏；质量门 639/39 passed / 覆盖率 90.14% |

## 1. 契约：这个函数替调用方守三件事

P2-1 的原话是"A 类修完之前 facts 表不要对外提供查询"。现在前置清零，
但查询层仍然要守三件 P2-1/P2-4 用实测换来的教训：

1. **`scope` 必须可过滤**。不带 `scope` = 两个口径都返回（各带 scope 字段），
   **不默认合并** —— jpm 的 4,224,900（合并）与 710,044（母公司）差 6 倍，
   "公司对、报表错"的数据源头就是口径不分。
2. **排序确定性**。同一身份在库里只有一行（唯一索引六列保证），多条只出现在
   多期间/多 scope 时；顺序写死：来源优先级（xbrl > rule > llm，与 Committer
   的 `_EXTRACTOR_RANK` 同源，测试钉死两边一致）→ confidence → period_end 倒序
   → fact_id 正序。"拿到哪个取决于插入顺序"正是 P2-1 要消灭的东西。
3. **被更正的事实默认不可见**。`superseded_by IS NOT NULL` 是旧事实
   （更正公告版本链，ADR-0021 §4），默认过滤，显式 `include_superseded=True`
   才返回。

返回 `FactView`：口径五件套（scope / period_type / period_end / unit / scale）
一个不少，另带 `scaled_value`（按 scale 还原的十进制值）、`is_inherited_unit`
（单位是否继承而来，TODO 5.6 遗留项）与 `FactSource` 溯源坐标。

## 2. 测试怎么分层（没有库也能守住的与必须真库的）

| 层 | 手段 | 守什么 |
|---|---|---|
| 语句形态 | 编译到 PG dialect 后断言 SQL 文本 | 过滤器在不在、superseded 默认过滤、ORDER BY 四段在不在（mock 只能验"调用了哪个函数"，编译校验至少验"语句长这样"） |
| 纯映射 | 内存构造 `Fact` ORM 对象 | `to_view` 逐字段、`scaled_value`、`is_inherited_unit`、视图 frozen |
| 排行表一致 | 断言 `query._EXTRACTOR_RANK == committer._EXTRACTOR_RANK` | 读侧排序与写侧裁决不分叉（两边各存一份是故意的，防"改了一边忘了另一边"静默分叉） |
| 真库行为 | 集成测试 5 条（单事务 + rollback） | scope 分开两个口径、多期间倒序 + period 精确过滤、superseded 隐藏/显式返回、坐标回读 `table_cells`、`resolve_entity_id` |

## 3. 落库级 e2e（欠了两轮，这次跑成了）

`scripts/p2_facts_e2e.py` 对库内 6 份申报重新解析 → 抽候选 → Committer 落库
（单事务 + rollback）：

| 样本 | 候选 | 写入 | 冲突拒收 | 缺口 |
|---|---:|---:|---:|---:|
| aapl-10k | 59 | 57 | 2 | 0 |
| amzn-10k | 94 | 88 | 6 | 0 |
| gs-10k | 77 | 57 | 20 | 0 |
| jd-20f | 184 | 103 | 65 | **16** |
| ko-10k | 96 | 67 | 29 | 0 |
| nvda-10k | 122 | 86 | 36 | 0 |
| **合计** | **632** | **458** | **158** | **16** |

对比 e2e 原记录（`07b4ff1` 时）：候选 976 → 632、冲突拒收 **550 → 158**、
写入 426 → 458、缺口 0 → 16。两处变化都有归属：

- **候选减少 344**：P2-1 的排除短语 + 报表类型门 + VIE 隔离，P2-4 的
  合计行优先（丢的 161 行主力）。
- **缺口 0 → 16（全在 jd）**：VIE / 母公司简明表的候选现在**不给 scope**
  （不猜合并），16 条全部进 `fact_gaps`。这正是 P2-1 之前被写成"合并口径
  错误事实"的那批 —— 缺口是设计行为，不是失败。

抽样核对（前 8 条 + 外部真值）：aapl `net_sales` 三个财年 **416,161 /
391,035 / 383,285**（合计行，坐标 (22,6,*)），`cost_of_revenue` 220,960 /
210,352 / 214,137（合计行），R&D 与总资产不变；外部真值 aapl total_assets
359,241 ✓ / net_income 112,010 ✓（msft / baba 未入库，明记 SKIP 不假装通过）。

顺带修了 e2e 脚本两个问题：真值复核段对未入库样本崩 None（改为 SKIP）；
复核改走 `query_facts`（P2-2 的端到端验证，输出带坐标与 chunk_id 状态）。

## 4. 已知欠账（写进 TODO，不静默）

1. **`source_chunk_id` 仍全 NULL**：TODO P2-2 原文要求的回填需要
   `table_cells → chunks` 的映射（facts 的行片来源）。查询层透出该字段，
   NULL = 未回填（不会让调用方误读成 0）。回填要有schema/迁移决策，
   留到有专门会话做。
2. **§B 残留的 4 例 jpm 跨表**（P2-4 记录）：MD&A 表抢先于主表的问题仍在，
   需要表级权威度（ADR-0021 §3）。查询只按 rank/confidence 排序，
   不替冲突消解层做主。

## 5. 复跑方法

```bash
cd backend
# 单测（不需要库）
.venv/Scripts/python.exe -m pytest tests/test_facts_query.py tests/test_facts_extractor.py -q
# 集成（真库，单事务 + rollback；库不可达时用 run_integration.py 会 SKIP）
.venv/Scripts/python.exe -m pytest -m integration tests/test_facts_query_integration.py -q
.venv/Scripts/python.exe ../scripts/run_integration.py
# 落库级 e2e（同样 rollback，不给开发库留数据）
.venv/Scripts/python.exe ../scripts/p2_facts_e2e.py
# 质量门
.venv/Scripts/python.exe -m pytest --cov=app --cov-report=term-missing
.venv/Scripts/python.exe -m ruff check app tests ../scripts
.venv/Scripts/python.exe -m mypy app
```

## 6. 变异测试

| # | 变异 | 结果 |
|---|---|---|
| M18 | 去掉 superseded 默认过滤 | RED ✓ |
| M19 | 不砌 scope 过滤 | RED ✓ |
| M20 | 去掉 fact_id 兜底排序 | RED ✓ |
| M21 | 排行表与 committer 分叉（加一个 manual=9） | RED ✓ |
| M22 | `scaled_value` 忘记乘 scale | RED ✓ |
