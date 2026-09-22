# P2-3 B 类同值去重：Committer 分账（2026-09-22 深夜）

> 对象：`backend/app/facts/committer.py`（`CommitReport` + 规则 3）+
> `tests/test_facts_committer_integration.py`（真库 5 条）+
> `scripts/p2_facts_e2e.py`（合计行加 duplicates）。
> 关联：[TODO P2-3](../TODO.md)、[P2-2 记录](2026-09-22-p2-2-query-facts.md)。

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-09-22 夜 | `f0dc361`（P2-2 后） | 探针统计 10 份样本的候选身份组 | 468 条富余候选里 **105 条（22%）同值重复**、363 条异值 —— "冲突"指标被无害重复稀释 |
| 2026-09-22 夜 | 本提交（分账） | 落库级 e2e（6 份已入库申报，单事务 + rollback） | **冲突拒收 158 → 71，同值重复 87**；jd 的 65 条"冲突"全是同值 |

## 1. 为什么值得做（"不急"但不做会失真）

TODO 原文判它"不急（不误导）"——数据上确实无害（同身份同值，先到者留下
就是正确答案），但它让 **`rejected_conflicts` 这个指标失去意义**：158 条
"冲突拒收"里 87 条只是同一事实在主表与 Selected 数据小节各出现一次。
P2-1 以来的所有判断都建立在"冲突 = 同名不同数 = 危险"这个读法上，
指标虚高会让下次有人看到 158 又紧张一遍（或者狼来了把 71 条真冲突也忽略）。

## 2. 改了什么（一处规则，两个入口）

`commit_facts` 规则 3 原来不看值：撞身份一律 `rejected_conflicts += 1`。
现在按值分账：

- **本批路径**（`seen` 字典，P2-1 为防同 executemany 撞唯一索引而建）：
  原来只存身份，现在存身份 → **先到者的值**；同身份候选进来先比值，
  一致 → `duplicates`，不一致 → `rejected_conflicts`（detail 里带上两个值）。
- **库内路径**（`_existing_fact_query` 查到已有事实）：同样先比值，
  一致 → `duplicates`（detail "库内已有同值事实，保留先到者"），
  不一致才走原来的来源优先级裁决 + 冲突。

`CommitReport` 增加 `duplicates` 与 `duplicate_details`，`summary()` 输出
五段（写入 / 冲突拒收 / 同值重复 / 缺口 / 溯源失败）。落库结果不变
（先到者仍留下），变的只是**记账口径**与可观测性。

## 3. 实测

落库级（6 份已入库申报，rollback）：

| 样本 | 候选 | 写入 | 冲突拒收 | 同值重复 | 缺口 |
|---|---:|---:|---:|---:|---:|
| aapl-10k | 59 | 57 | 2 | 0 | 0 |
| amzn-10k | 94 | 88 | 0 | 6 | 0 |
| gs-10k | 77 | 57 | 16 | 4 | 0 |
| jd-20f | 184 | 103 | 0 | 65 | 16 |
| ko-10k | 96 | 67 | 29 | 0 | 0 |
| nvda-10k | 122 | 86 | 24 | 12 | 0 |
| **合计** | **632** | **458** | **71** | **87** | **16** |

对比 P2-2 记录时的 158：**87 条是同值重复，71 条是真冲突**（-55%）。
jd 的 65 条全部同值（VIE 简明表与主表的同一事实在多张表重复出现；
值一致所以无害）。候选层同口径统计（10 份样本）：468 条富余候选里
105 同值 / 363 异值 —— 落库数更小是因为 6 份样本的子集与跨批去重。

## 4. 测试与变异

`tests/test_facts_committer_integration.py`（真库，单事务 + rollback，5 条）：

1. 同身份同值 → `duplicates=1` / `conflicts=0` / 库里一行；
2. 同身份异值 → `conflicts=1` / 先到者的值留下（不翻）；
3. 跨批次：库里已有同值事实再提交 → `duplicates`，不冲突；
4. 溯源失败 → `fact_gaps`（坐标不存在时）；
5. 口径不全（无 scope）→ `fact_gaps`（I5）。

踩到的环境坑：项目 session 是 `autoflush=False`（`app/db/session.py`），
测试里 `commit_facts` 之后**必须显式 `await session.flush()`** 才能 SELECT
到刚插入的行 —— 与集成测试的"断言自己桩"假安全感同一类教训。

变异测试（3 条全红）：

| # | 变异 | 结果 |
|---|---|---|
| M23 | 本批同值不再判重（一律算冲突） | RED ✓ |
| M24 | 库内同值不再判重 | RED ✓ |
| M25 | `seen` 不记值（退化成集合） | RED ✓ |

## 5. 复跑方法

```bash
cd backend
.venv/Scripts/python.exe -m pytest -m integration tests/test_facts_committer_integration.py -q
.venv/Scripts/python.exe ../scripts/p2_facts_e2e.py          # 合计行含同值重复
.venv/Scripts/python.exe ../scripts/run_integration.py       # 全量集成
```

## 6. 对 P2 剩余项的意义

`rejected_conflicts` 现在回到"同名不同数"的本义（71 条）。剩余 71 条的
构成与去向见 [P2-4 记录 §4](2026-09-22-p2-4-total-row-priority.md)的 §B 分析：
jpm 的 4 例跨表 + 其余为主表/Selected/分部附注的跨表撞序，都需要表级权威度
（ADR-0021 §3）。**下一项按 TODO 顺序是 P2-5（A 股复测，随 metric_dict）。**
