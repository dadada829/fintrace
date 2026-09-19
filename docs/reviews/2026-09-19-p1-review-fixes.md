# P1 审查遗留问题修复记录（2026-09-19）

- **输入**：P1 代码精读审查（会话内进行，发现编号 F-01 ~ F-08），上一轮修复为
  [F-01：`header_path` 的 colspan 横向继承](../../../backend/app/ingest/header.py)
- **范围**：`backend/app/ingest/`（parser / models / quality / html_tables / pdf_tables / store）、
  `backend/tests/`、`TODO.md`
- **结论**：**F-02 / F-04 / F-05 / F-06 / F-07 / F-08 修复，F-03 按审查建议"测试钉住 + 文档"处理**；
  新增 15 条回归用例（337 → 352），覆盖率维持 90%
- **文档纪律**：本文只记"改了什么、为什么这么改、拿什么守住"（与
  [P0 修复记录](./2026-09-18-p0-review-fixes.md)同一纪律）

## 1. 逐项结果

| # | 结论 | 关键改动 | 回归测试 |
|---|---|---|---|
| F-02 | ✅ 修 | `padded` 从死标志变为真信号：`_RawTable.padded` → `TableData.padded` → `ExtractQuality.padded` → `extract_quality` jsonb。**刻意不参与 `is_low_quality` 判定**（见 §2.1） | `TestPaddingSignal`（html_tables）、`TestPaddingFlowsToQuality`（quality） |
| F-03 | ✅ 钉住（按审查建议不急于改状态机） | 模块 docstring"已知限制"补第 2 条；测试钉住当前行为；TODO 5.8 记修复方向与触发条件 | `test_nested_table_drops_host_row_and_pending` |
| F-04 | ✅ 修 | `parse_html_filing` 弃用 `decode("utf-8", errors="ignore")`，新增 `_decode_html`：BOM → 声明的编码（meta charset / XML encoding）→ UTF-8 严格 → UTF-8(replace) + warning 留痕 | `TestHtmlDecoding`（5 条，含 GBK 声明/无声明/声明错误/BOM） |
| F-05 | ✅ 修 | `_strip_tags` 补两步：注释先删（含内部 `>` 的注释）、标签删除后 `html.unescape()` 解码实体——`AT&amp;T` 不再原样进检索文本 | `TestStripTags`（4 条） |
| F-06 | ✅ 修 | `extract_pages` 每页 `get_text()` 只调一次（文本与 `text_layer_ok` 共用） | 行为不变，无新测试（纯性能） |
| F-07 | ✅ 修 | `store_document` 的 documents 插入包进 SAVEPOINT；并发竞态下 IntegrityError → 重查改判为幂等命中（`document_deduplicated_race` 留痕）；查不到则原样上抛 | 并发窗口无法确定性复现（见 §2.2），由代码注释 + 集成测试的幂等路径共同覆盖 |
| F-08 | ✅ 修 | ① `parser.__all__` 移除 `table_text`（连同未使用的 import——它属于 quality 层）；② UNKNOWN 分支 `ParseResult.extractor` 置 `None`（类型改为 `Extractor \| None`），不再对未知来源谎报 `html_table` | `test_unknown_source_has_no_extractor` |

## 2. 需要记录理由的取舍

### 2.1 F-02：`padded` 只标记、不参与 `is_low_quality`

审查发现 `_RawTable.padded` 是死标志（"交给质量闸门标记它"的承诺从未兑现），
且补齐恰好把 `is_rectangular` 抹成 True——这是"源结构参差"的唯一证据。

修复选择了**最小语义**：让标记可见（进 `extract_quality` jsonb），但**不**改变
`is_low_quality` 公式。理由：补齐的成因里既有"源表真的参差"（值得警惕）也有
"轻微缺尾格"（无伤大雅），一刀切进 `is_low_quality` 会把后者也拦在指标抽取之外；
是否降级应由下游按 `extractor` + `padded` 组合复核（P2 口径校验的输入）。
这条取舍已钉进 `test_padded_does_not_flip_low_quality_by_itself`。

### 2.2 F-07：竞态分支没有专属测试

触发路径要求"查重 SELECT 与插入之间有另一个事务提交了同一 `file_hash`"，
单测无法确定性地制造（READ COMMITTED 下两条语句的间隙在微秒级）；
集成测试能验证幂等主路径，竞态分支由 SAVEPOINT 回退 + 重查代码与注释保证。
若未来引入并发上传，用两个真实会话 + 事务交错补一条集成用例。

### 2.3 F-05：`unescape` 放在最后一步

`&lt;script&gt;` 解码后变成文本形式的 `<script>`——**不再做二次解析**，
留在纯文本里是安全的（测试 `test_entity_escaped_markup_stays_text` 钉住）。
反过来先解码会让注释/标签的边界判定被实体污染。

## 3. 修复后实证

| 项 | 结果 |
|---|---|
| ruff（app + tests + migrations + scripts） | 通过 |
| mypy（app + tests，78 文件） | 0 错误 |
| 单元测试 | **352 passed**（337 → 352，+15） |
| 覆盖率 | **90%**（2397 stmts / 233 missed） |
| 手工探针（修复前复现过全部缺陷） | GBK 无声明 → warning 留痕；`&amp;` 解码；`padded` 出现在 extract_quality |

## 4. 仍未做

- F-03 的完整修复（栈上保存外层行状态）——TODO 5.8，触发条件：外层布局表
  本身要产出 blocks / 参与检索时
- TODO 5.1 ~ 5.7（A股复测 / 跨页合并 / 单位继承 / 闸门文字截断盲区等）不变
