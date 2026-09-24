# F-04 修复记录：事实关联规范 row chunk

## 日期与范围

- 日期：2026-09-24
- 范围：`facts.source_chunk_id` 与表格行 chunk 的稳定关联
- 关联契约：`Chunk.table_id == Table.table_id`、`Chunk.chunk_type == row`、`Chunk.row_idx == TableCell.row_idx`

## 修复内容

- `commit_facts` 在解析 `source_cell_id` 后，按同一文档、表 ordinal 和行号解析规范 row chunk。
- 新写入的 `Fact` 保存 `source_chunk_id`。
- 单元格存在但 row chunk 缺失时，不写入事实，写入 `fact_gaps`，并标记 `missing_fields=["source_chunk"]`。
- 增加成功关联和缺失 chunk 的集成回归测试。

## 可复现验证

工作目录：`backend`

```powershell
.\.venv\Scripts\python.exe -m ruff check app/facts/committer.py tests/test_facts_committer_integration.py
```

输出：`All checks passed!`

```powershell
.\.venv\Scripts\python.exe -m mypy app/facts/committer.py
```

输出：`Success: no issues found in 1 source file`。mypy 同时提示现有 `pyproject.toml` 中 tests override section 未使用；该提示不影响本次文件检查。

```powershell
.\.venv\Scripts\python.exe -m pytest -m integration tests/test_facts_committer_integration.py
```

输出：`17 passed, 1 warning in 5.54s`。

唯一告警来自第三方兼容性提示：Starlette 的 TestClient 当前建议安装 `httpx2`，详见 F-08；本次未把它误判为 F-04 失败。

## 限制

- 本次验证使用项目配置的真实 PostgreSQL 集成环境。
- 只覆盖规范 row chunk 的存在与缺失分支；chunk 重建流程本身不在 F-04 范围内。
- `source_chunk_id` 仍依赖调用方先完成 chunk 构建；缺失时会进入 `fact_gaps`，不会猜测绑定其它行。
