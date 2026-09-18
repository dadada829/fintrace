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
| `table_cells` | `header_path` 的具体形态（多级表头嵌套方式）、`spans_pages` / `source_pages` 的还原方式，取决于 **PyMuPDF 实际抽出来的结果** —— 而这一点尚未验证 |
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
- 各层归属阶段：[ROADMAP.md §5](../ROADMAP.md)
- P0 环境实测记录：[ROADMAP.md §9](../ROADMAP.md)
