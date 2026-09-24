# F-03 修复记录：PDF 行级来源映射

## 范围

修复全量审查中的 F-03：`build_table_row()` 原先恒写 `source_pages = NULL`，导致 PDF 表格行无法回指原始页和坐标。

本阶段在 `TableData` 增加 `row_pages` 与 `row_bboxes`，PDF 解析器按逻辑行记录页码和每个 cell 的 bbox；落库时序列化为：

```json
{"rows": {"0": {"pages": [7], "bboxes": [[x0, y0, x1, y1], null]}}}
```

旧调用方只提供 `grid` + `pages` 时，落库层会生成页码映射并用 `null` bbox 补齐，保持兼容。HTML 表没有页码，仍写 `NULL`。

## 边界

当前 PDF 解析仍按页产出 `TableData`，尚未识别相邻页的续表并合并为一张逻辑表。因此本阶段关闭了“来源字段恒为空”的缺陷，但没有宣称跨页续表合并已经完成；这部分保留为 F-03 后续工作。

## 验证

工作目录：`backend`

```text
pytest -q tests/test_ingest_store.py tests/test_ingest_pdf_tables.py
24 passed, 1 warning

ruff check app tests
All checks passed!

ruff format --check app tests
118 files already formatted
```

新增回归覆盖：PDF 行级页码和 cell bbox、跨页行序列化、旧 `TableData` 形状兼容，以及 HTML 来源保持为空。
