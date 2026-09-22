# ADR-0021：事实层的口径模型、表结构与唯一落盘入口

- **状态**：提议（待拍板）
- **日期**：2026-09-22
- **关联阶段**：P2（结构化事实层）
- **前置**：[ADR-0012](./0012-entity-tables-by-phase.md)（L3 事实层分期落地）、
  [ADR-0011](./0011-deterministic-core-llm-shell.md)（确定性核心）、
  本次实测：`app/facts/` 通道 A 在 10 份真实 SEC 申报上抽出 1970 个候选
  （口径齐备 1970/1970、源格回读 1970/1970 一致），提交 `9525cea`。

## 背景

ARCHITECTURE §5.3 给了 `facts` 的字段草图，并写下硬约束：`scope` / `period_type` /
`unit` / `scale` / `period_end` **全部 NOT NULL**，抽不出来就写 `fact_gaps` 而不写
`facts` —— 让"口径缺失不入推理"（I5）在数据库层被强制。ADR-0012 因此把 `facts` 的
建模整个推给 P2，原话是"现在建等于拍脑袋定 schema"。

通道 A 实现后，**拍脑袋的部分已经被实测数据替换**。本 ADR 记录因此确定下来的字段、
以及四条来自实测的新增决定。

## 决策

### 1. 五张表（L3 事实层）

| 表 | 作用 | 关键约束 |
|---|---|---|
| `metric_dict` | 指标字典（参考数据，与解析结果无关） | `code` 主键；`aliases` text[] GIN |
| `facts` | 事实 | 口径五列 NOT NULL；`source_cell_id` NOT NULL；唯一索引见下 |
| `fact_gaps` | 抽不出来的诊断 | `reason` + `missing_fields`，供按缺口类型统计 |
| `xbrl_facts` | SEC 官方事实（第二来源） | `(entity_id, concept, period_end, unit)` 唯一 |
| `concept_map` | XBRL concept ↔ metric_code | 映射表，可扩展配置而非硬编码 |

### 2. `facts` 的字段（在 ARCHITECTURE 草图上**加**四列）

ARCHITECTURE 原有的全部保留，新增：

| 字段 | 类型 | 为什么加 |
|---|---|---|
| `label` | text | 抽中它的那一行原文标签。通道 A 的匹配是别名包含匹配，**没有原文就无法复判**（实测：`Total assets` 与 `Total non-current assets` 的区分就靠这一步排查） |
| `unit_source` | enum `table`/`inherited` | TODO 5.6 的遗留项：表头自带的单位与从段落继承来的单位**置信度不同**。落库时不区分，P2 的冲突消解就无法给继承来源降权 |
| `period_precision` | enum `exact`/`year` | `calendar.py` 的输出。`year` 表示日期里的 12-31 是**补的**不是表里写的 —— **MSFT 财年 6 月底，填 12-31 是错的**，下游必须能识别 |
| `source_row` / `source_col` | smallint ×2 | 冗余但必要：`source_cell_id` 是 UUID，排查时人看不懂。留人类可读坐标 |

其余与 ARCHITECTURE §5.3 一致：`extractor`（rule / llm / xbrl）、`confidence`、
`xbrl_agreement`、`superseded_by`、`chosen_reason`、`source_chunk_id`。

### 3. 唯一索引：`(entity_id, metric_code, period_end, scope, unit, scale)`

同一标的同一指标同一期间同一口径，理论上只应有一个值。**但实测说明这不是硬保证**：

- BABA 的 VIE 明细表里 `Net income` 同时命中两行（合并口径的 125,976 与 129,470），
  它们是"净利润"与"归母净利润"两个不同指标，靠别名切分；
- 分部表的同一期间会出现多个主体口径的值。

所以索引建为**普通唯一索引 + `chosen_reason` 兜冲突**：违例时不静默丢弃，而是交给
Facts Committer 记 `chosen_reason`（冲突消解优先级：XBRL / 官方 > 审计后报表 >
附注明细 > 管理层讨论）。ADR-0011 的"确定性核心"在这里体现为：**冲突由规则裁决并留痕，
不由后写入者覆盖**。

### 4. Facts Committer：唯一落盘入口

借鉴 Luna-AI 的"记忆写入不能由模型想写就写"同构映射为"事实写入必须经 Facts Committer"：

```
commit_facts(session, *, entity_id, document_id, candidates) -> CommitReport
```

它做四件事，缺一件就不叫"统一入口"：

1. **口径拦截**：`candidate.is_complete()` 为假的**不写 facts**，改写 `fact_gaps`
   （记 `missing()` 的结果）。数据库 NOT NULL 是最后一道，应用层先拦一次并留 reason。
2. **溯源解析**：把 `(source_table_ordinal, row, col)` 解析成 `table_cells.cell_id`。
   解析不到 → 不写（**没有 source_cell 的 fact 不可信**，ARCHITECTURE §5.3 把它列为 NOT NULL）。
3. **冲突裁决**：撞唯一索引时按优先级保留、被拒的那条记 `chosen_reason`，
   **不覆盖已存在的事实**（可追溯 > 方便）。
4. **版本链**：更正公告场景走 `supersedes_id`，旧事实不被删除。

事务边界由调用方给（与 `app/ingest/store.py` 的既定约定一致）。

### 5. `metric_dict` 入库还是留在代码里

**两者都有，代码是唯一事实来源**。`metric_dict` 表由 `all_metrics()` 播种，
运行时查询走的是代码里的字典（模块级常量，与 `ANCHORS` 同构）。理由：别名的匹配
逻辑在 Python 里，把字典拆到库里会多一条"库里的和代码里的不一致"的失效路径 ——
而 ADR-0014 的教训正是"凭印象写的词表静默失效"。表存在的意义是**给人看与给 SQL join**。

## 代价

- 通道 A 的别名表会反复长（本轮就从 1069 个真实标签里归类出 ~80 个指标），
  每次增长都要重跑样本验证 → 已用 `tests/test_facts_extractor.py` 的样本不变量守住。
- `facts` 的六列唯一索引会让"分部表 + 合并表"的同一指标撞车，必须靠
  `scope` + `unit` 区分；分不清的进 `fact_gaps`。
- BABA 的 `total_revenue` 目前抽不到（收入行是分部行标签）—— 已知边界，
  **不为它开特例**，等 P2 评测集给出覆盖面判据再决定是加别名还是加通道。

## 备选方案

| 方案 | 为什么没选 |
|---|---|
| `facts` 只存 `metric_code`，口径放在 `periods` / `scopes` 维表 | 规范化更彻底，但每次取事实都要三表 join，而"口径过滤"是 P3 检索的热路径（ARCHITECTURE §935 的 SQL 过滤条件） |
| 允许 `scope` 为空、默认合并 | 猜错的 scope 会让母公司单体数字冒充合并口径。2026-09-20 检索实测里 GS 母公司单体片真的排到过第 27 名 |
| 唯一索引用 `ON CONFLICT DO UPDATE` | 后写入者覆盖会静默改事实。改成"记 chosen_reason + 保留先到者" |
