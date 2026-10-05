# P3 步骤 7 记录（2026-10-05）：Evidence Hydration 本体

> 范围：v1.3 方案（[P3 实施方案](./2026-10-04-p3-retrieval-plan.md)，已采纳）实施顺序
> **步骤 7**——ADR-0029 §3 / 方案 §十四 / F-01 / F-05：四类来源统一回原文、
> 原文 quote 与多 locator 保真、source scope 复核、`hydration_failed` 受控
> 路径；这是 `/retrieve` 正式开放的前提。
>
> 前置项（HTML 可重放源锚点）已于同日先行落地并记录：
> [2026-10-05 HTML 源锚点](./2026-10-05-p3-html-anchor-landing.md)，
> `blocks.source_anchor` 列 + 真实样本回归 11/11 通过。

## 交付清单

| 产物 | 内容 |
|---|---|
| `app/rag/hydration.py` | Hydration 本体：`load_hydration_snapshot`（批量装载，每类来源一轮查询）+ 纯函数判定层（不连库可全测） |
| `tests/test_rag_hydration.py` | 36 个单测（不连库，直接喂快照）：四类来源 happy path + 六类受控失败 + 保真校验 + 沿排名补足 |
| `tests/test_p3_hydration_integration.py` | 1 个隔离 schema 集成测试：**生产 builder authored 行**（`build_*_rows` / `chunk_table` / `text_chunks`）灌临时 schema，装载 + 四类来源全链路水合 |

## 契约落点（ADR-0029 §3 / §十四 / F-01 / F-05）

```text
Narrative chunk: chunk → min/max_block_order → blocks → page / bbox / HTML 源锚点
Table row chunk: chunk → table_id + row_idx → table_cells → 行标签 / 数值格 / bbox / 页码
Table intro:     chunk → table_id → 表头格（期间列头原文；无答案数值槽）
Fact / Calc 输入: fact → source_cell → table_cells → 表/行/列坐标 + 文档 hash
```

- **quote 只能来自原 block/cell**：text 片 quote = 块文本拼接（**不含** section
  prefix，后缀校验钉死）；row 片 quote = 行内原文 `raw_text` 拼接（**不含**
  row_qi 模板，`常见问法` 断言拦住）；intro 片 quote = 表头格原文。检索文本
  只作溯源对照保留在 item 上（`text` 字段，注释标明不得当引文）。
- **多 locator（ADR-0029 §3）**：narrative 逐覆盖块一个 locator（PDF =
  page+bbox；HTML = source_anchor，page/bbox 恒 NULL 不编页码）；table 逐
  数值格/标签格一个 locator（表序号 + 原始行列，跨重建稳定）；运行时
  `block_order` 只作 hydration 辅助，不作跨重建身份。
- **table 行证据三件套（§十四）**：行标签、期间列头（含年份的 header_path
  层级，去重保序）、所引用数值 cell 的定位符；跨页用 `tables.source_pages`
  的原始页码/bbox/origin 还原（cell 级 `page_no` 只是第一落页）。
- **scope 与 hash 最后一道复核（F-01）**：每个 item 的 doc 必须属于
  `allowed_doc_ids`；fact 的文档 hash 必须与探针读到的一致；chunk 与 table
  分属不同文档 = 范围违规；fact 源格坐标/表序号与事实记录不一致 = 引文
  保真失败（引文将与事实不是同一格）。
- **受控失败，不静默**：六类原因码 `locator_missing / hash_mismatch /
  source_deleted / scope_violation / quote_mismatch / duplicate_quote_ambiguous`，
  统一记 `hydration_failed`（ADR-0029 §6 词汇），逐条带缺口描述；
  **重复引文消歧**：同一引文多处出现时每处都必须有稳定锚点（PDF 页码 /
  HTML 源锚点），缺一处即失败——存量 HTML 未回填锚点的重复块不可交付，
  不任选第一处。
- **沿同次 Top-10 补足（ADR-0029 §4）**：对全部 reranked 条目（≤10）水合
  并逐条留痕（评测要看到完整 Top-10 水合状态）；交付取有效前 8；失败
  条目剔除后只沿原排名向后补足、保持原始名次，`refilled` 记录是否发生
  补足；补不足不填充。

## 实现纪律（过程中定稿）

1. **装载/判定分层**：`load_hydration_snapshot` 只做批量读（chunks /
   documents / tables / cells / blocks 各一轮；cells 三路 or_ 合一轮；
   row_idx 跨表碰撞在装载后按 `(table_id, row_idx)` 精确配对），判定层
   是纯函数——测试不连库覆盖全部分支，集成测试只验证装载与真实数据形态。
2. **`is_header` 进快照**：intro 的表头格判据用装载时带出的
   `table_cells.is_header`，不用文本猜（数据行的无值格也有 header_path，
   猜会把数据格当表头）。
3. **保真校验选"后缀/包含"而不是重放切片器**：text 片 = section prefix +
   块拼接，因此块拼接必须是 chunk 文本的规范化后缀；row 片行标签必须
   原样出现在 chunk 文本里。不复制 `_fmt`/模板逻辑——漂移即失败，而不是
   两处规则各说各话。
4. **`HydrationContext.parser_version` 必填**：`documents` 表不存解析器
   版本，未钉版本的身份不可复核（F-05）；留空直接 `ValueError`。

## 验证结果（真实运行）

- 单测：**36 passed**（`tests/test_rag_hydration.py`；含 normalize_quote
  golden：负号/小数点/百分号/括号/比较符不被归一化抹掉）
- 集成测试：**1 passed**（隔离 schema + 生产 builder 真实行；验证跨页
  `source_pages` 原始坐标、row/intro/narrative/fact 四类 quote 与 locator）
- 质量门：`ruff check` / `ruff format --check` 全过；`mypy` 213 文件无问题；
  受影响 rag 域 **152 passed**；全量单测 **1785 passed**
- 唯一失败 `test_p2_core_gold_v5.py::test_v5_snapshot_hashes_and_input_byte_bindings_are_complete`
  为并行会话 P2 v5 对其在途文件的字节绑定（确认其自身在途文件被改动导致，
  与本步骤无关，未代修）

## 边界与下一步

- 本步**不**产出 EvidenceBundle 组装与充分性判定（步骤 8）：hydrated
  item 已带 quote/locators/排名三层信息，bundle 的 typed item 包装、
  `answer_slots` 与四态充分性在步骤 8 落地；`/retrieve` API 属其后。
- 评分充分性校准（`score_uncalibrated`、按 RRF/rerank/lexical-only 分别
  校准）与 200 条 gold 冻结属步骤 9 的关键路径。
- HTML 存量块未回填 `source_anchor`：其重复引文水合会显式失败
  （已有受控路径），不是静默降级；重建前对应的 HTML narrative gold 不冻结
  （既定缺口，见锚点落地记录）。
