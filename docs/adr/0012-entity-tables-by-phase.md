# ADR-0012：实体表按阶段分期建立

- **状态**：已采纳
- **日期**：2026-09-17
- **关联阶段**：P1 / P2 / P4（P0 已完成 `dynamic_config`）

## 背景

`ARCHITECTURE.md §5` 设计了 **22 张实体表**（分 L1 原始层 / L2 检索层 / L3 事实层 /
L4 推理层 / 治理层），但 P0 完成后数据库里只有 **1 张 FinTrace 表**（`dynamic_config`）。

这会造成一个自然的疑问："说好的实体表呢？" —— 这个问题在开发过程中真实出现过两次，
所以把决策与理由固定下来，避免反复讨论。

## 决策

**每张表跟它所属的阶段一起落地**，不在 P0 或 P1 一次性建全：

| 层 | 表 | 张数 | 落地阶段 |
|---|---|:---:|---|
| 基座 | `dynamic_config` | 1 | ✅ P0 已完成 |
| L1 原始层 | `documents` `pages` `blocks` `tables` `table_cells` | 5 | P1 |
| L2 检索层 | `chunks` `chunk_embeddings` `chunk_fts` | 3 | P1 / P3 |
| L3 事实层 | `facts` `metric_dict` `concept_map` `xbrl_facts` | 4 | P2 |
| L4 推理层 | `runs` `run_steps` `hypotheses` `evidence` `findings` `citations` | 6 | P4 / P5 |
| 治理层 | `tool_calls` `approvals` `audit_logs` `prompt_templates` | 4 | P4 / P6 |

## 理由

数据分层的前提是**每层只依赖上一层**（见 ARCHITECTURE §5.2），而"上一层"的设计
在对应阶段开工前并不完全确定。具体到表：

**schema 已经定型、现在建也安全的（约占半数）**

- `metric_dict` / `concept_map` —— 纯参考数据，与解析结果无关
- `audit_logs` / `prompt_templates` —— 治理设计在 ARCHITECTURE §11/§12 已完全确定
- `tool_calls` / `approvals` —— 风险分级（L0~L3）与幂等键设计已确定
- `runs` / `run_steps` / `hypotheses` / `evidence` / `findings` / `citations` —— 由状态机设计决定，已确定

**schema 依赖后续发现、现在建大概率要返工的**

| 表 | 卡在哪 |
|---|---|
| `table_cells` | ~~`header_path` 的具体形态（多级表头嵌套方式）、`spans_pages` / `source_pages` 的还原方式，取决于 **PyMuPDF 实际抽出来的结果** —— 而这一点尚未验证~~ **已于 2026-09-19 验证完毕**（5 份真实年报 × 1530 页），字段调整见下方"2026-09-19 更新" |
| `chunks` | 切分粒度与字段取决于 P1 的 chunker 策略选型（语义 / 段落 / 表格行级） |
| `facts` | 口径三元组（`scope` × `period_type` × `unit`）的建模方式是 **P2 的核心工作**，也是本项目 S 档技术壁垒；现在建等于拍脑袋定 schema |
| `xbrl_facts` | 字段取决于 SEC XBRL concept 映射表（`concept_map`）的实际覆盖情况 |

**代价对比**：分期建 = 零返工，但 P1 完成前数据库里看不到实体表；
一次性建 = 立刻有完整结构，但到 P2 前后约有 2~3 张表需要写迁移改结构。
考虑到"白做的迁移"会污染迁移历史（reviewer 会看到 `add column` / `drop column` 的反复），
选择分期。

## 备选方案

| 方案 | 为什么没选 |
|---|---|
| 一次性建全部 22 张 | 约 2~3 张表会返工；迁移历史里出现"建了又改"的痕迹，反而显得设计不成熟 |
| 折中：先建"schema 已定型"的那 16 张 | 可行，但会在 P1 开工前引入一批**没有代码使用、没有测试覆盖**的空表，属于"为了看起来完整而建"，违反 YAGNI |
| 把所有表放进一个巨大的初始迁移 | 迁移会变成一个不可读的 800 行文件；且后续每次改结构都要动它 |

## 代价

- **P1 完成前，数据库里只有 `dynamic_config`**。向他人说明时需要用本 ADR 解释，
  而不是让人误以为"表没建"是遗漏
- 各阶段的迁移文件会较多（预计 P1~P6 共 6~8 个）。这是可接受的：每个迁移对应一个
  清晰的功能边界，比一个巨型初始迁移更易 review 与回滚

## 触发重新评估的条件

若出现以下情况，应重新审视本决策：

- 需要向外部（评审、面试）展示完整数据模型，而"跑起来看库"是唯一手段
  → 届时更合适的做法是提供**一份 schema 快照文档或 ER 图**，而不是提前建空表
- 某个后续阶段被长期搁置，导致其表迟迟无法落地，影响其他部分的开发
- 出现跨层的强耦合需求（例如 L4 的表必须引用 L3 尚未建的表）—— 那说明分层设计本身有问题

## 相关

- 数据模型设计：[ARCHITECTURE.md §5](../../ARCHITECTURE.md)
- 各层归属阶段：[ROADMAP.md §5](../../ROADMAP.md)
- P0 环境实测记录：[ROADMAP.md §9](../../ROADMAP.md)

## 2026-09-19 更新：`tables` / `table_cells` 字段随验证结论调整

[P1 表格抽取验证](../reviews/2026-09-19-p1-table-extraction-validation.md) 完成后
（正是本文所说的"段前验证"），`table_cells` 的形态已确定，并发现原设计缺三类字段。
**P1 建表时直接按更新后的定义写，不需要写迁移改结构** —— 这正是分期建表要换来的结果。

### 新增字段

**`tables`**

| 字段 | 类型 | 为什么必须有（来自哪条实测） |
|---|---|---|
| `data_col_start` / `data_col_end` | int | 实测 Apple 利润表 **18 列里只有 7 列有内容**，其余是排版占位列。不存有效列范围，下游"取第 2 个数值列"必然落到空列 |
| `statement_kind` | enum | `balance_sheet` / `income_statement` / `cash_flow` / `other`。实测**表头深度无法单靠行结构推断**（封面页、目录页会被算成 4~6 级表头），必须先按语义锚点定位已知报表 |
| `extractor` | text | `html_table` / `pdf_lines` / `pdf_text`。回退路径的质量显著低于主路径，必须能按来源统计与回归（见 ADR-0014） |
| `extract_quality` | jsonb | `{is_rectangular, numeric_ratio, anchor_hits}`。**`find_tables` 的失败是静默的**（总返回"表"，只是切错了），没有质量标志下游会把脏数据当事实 |

**`table_cells`**

| 字段 | 类型 | 说明 |
|---|---|---|
| `norm_text` | text | **归一化文本**（弯引号 → 直引号、`\u00a0` → 空格、去首尾空白）。实测财报里是 `’`（U+2019）而非 ASCII `'`，`stockholders' equity` 直接匹配不上 —— 锚点与金额解析都会踩同一个坑。`raw_text` 保留原文以便追溯 |

### 语义澄清（原设计未写清，实测后确认）

1. **`row_span` / `col_span` 只写在锚点格上**：被合并覆盖的位置单独成行，
   `value_type = covered`、`raw_text = NULL`。即 `table_cells` 存的是
   **展开后的完整矩形矩阵**（`n_rows × n_cols` 行），而不是"仅源单元格"。

   为什么不省这点空间：下游最主要的访问模式是"逻辑坐标 `(row_idx, col_idx)`
   → 取值 / 取 bbox"，展开后是一次索引命中；不展开则每次都要做
   "判断该坐标是否落在某个 span 内"的范围查询。最大观测规模
   （JPMorgan 单份约 12 万单元格）在 PG 里只有几 MB 量级，不值得为此牺牲查询简洁性。

2. **`value_type` 枚举增加 `covered`**，与 `empty` 区分：前者是"被合并覆盖"，
   后者是"源表里这一格确实为空"。混淆两者会让"表格是否缺数据"无法判断。

3. **`header_path` 只在识别出表头时填充**：实测表头深度 1~6 级不等且无法纯结构推断
   （见上），所以 `header_path` 的填充依赖"先 `statement_kind` 定位报表、
   再在表内定 `header_rows`"这条链路。未识别出表头的表，`header_path` 为
   `NULL` 而不是空数组 —— 空数组会被误读成"表头为空"。

4. **`bbox` 是引用高亮的落点**：被覆盖格没有自己的 bbox（它物理上属于锚点格），
   按 `covered` 语义其 `bbox` 取锚点格的 bbox，保证"任意单元格都能反查到一处坐标"。
