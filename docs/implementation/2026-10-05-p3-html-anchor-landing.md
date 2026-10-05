# P3 步骤 7 前置记录（2026-10-05）：HTML 可重放源锚点落地

> 范围：v1.3 方案（[P3 实施方案](./2026-10-04-p3-retrieval-plan.md)，已采纳）步骤 7
> （Hydration）的前置项——ADR-0029 §3 / F-05：HTML narrative gold 冻结前必须有
> “可重放源锚点 → 运行时 block”的可靠映射。可行性实测见
> [锚点探针记录](../reviews/2026-10-05-p3-html-anchor-probe.md)。

## 交付清单

| 产物 | 内容 |
|---|---|
| `scripts/p3_html_anchor_probe.py` | 生产路径回归探针：11 份真实 SEC 样本上断言锚点非空/唯一/可重放/同构 |
| `app/ingest/layout.py` | 生产 `HtmlBlockCollector` 输出锚点：完整元素链 + 链内发射序号（`html[1]>body[1]>div[2]>p[7]#3`）；栈维护无条件、endtag 先走后栈 |
| `app/ingest/models.py` / `db/models/ingest.py` / `ingest/store.py` | `BlockData.source_anchor` 字段 → `blocks.source_anchor` 列 → `build_block_rows` 写入 |
| `migrations/versions/20261005_1200_p3_blocks_source_anchor.py` | 唯一 schema 迁移（可空 Text 列；不回填存量） |
| `tests/test_p3_html_anchor.py` | 6 个单测：真实样本四性质、合成样例**逐字锚点断言**、同链多块消歧、PDF 默认 NULL、`build_block_rows` 透传 |
| `tests/test_p3_blocks_anchor_migration_integration.py` | 隔离 schema 迁移双向执行 + 存量行不受影响 |

## 设计落点（ADR-0029 §3）

- HTML gold 定位符的**运行时侧** = `blocks.source_anchor` + 归一化引文哈希；
  `order_index` 会随 layout 重构漂移，锚点不会，**不得冒充源锚点**；
- PDF 块该列恒 NULL：定位走 document hash + page + bbox + 引文哈希；
- **存量 HTML 不回填**：documents 不存原始 HTML，回填需重跑摄取；存量
  HTML narrative gold 在重建前不冻结（记录在案的缺口，不宣称已满足）。

## 验证结果（真实运行）

- 探针（生产收集器，11/11 样本）：空锚点 0、文档内唯一、两遍逐字一致、
  与文本同序同构——与原型轮数字逐样本一致
- 单测：受影响域 61 passed（含 `test_ingest_layout` / `test_ingest_html_pass` /
  `test_chunking_*` 既有测试不回退）
- 集成测试：**7 passed**（本迁移 + FTS 迁移 + step5 全链路 + vector 通道）
- 质量门：ruff、format、mypy（210 文件）全过；全量单测 **1749 passed**
  （唯一失败为并行会话 P2 v5 对其在途文件的字节绑定，与本步骤无关）

## 过程中定稿并钉死的两条实现纪律

1. **endtag 顺序**：生产逻辑（可能 flush/emit）必须先于出栈——反了会让
   `</p>` 的文本块丢元素、锚到 div 上（合成样例逐字断言拦住）；
2. **栈维护无条件**：starttag 无条件下推，endtag 必须无条件出栈——抑制区
   （script/ix:header）与表格内的标签只进不出会让链失衡。

## 下一步

Hydration 本体（步骤 7）：Fact/Calc 输入/Table/Narrative 统一回原文、
scope 与来源版本复核、quote 保真（section prefix / row_qi 模板不得伪装
原文）、hydration_failed 受控路径——依赖现在已就绪的锚点列与
`table_cells` 的跨页坐标。
