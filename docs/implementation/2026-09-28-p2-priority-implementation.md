# 2026-09-28 P2 优先事项实现与验证

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 结论 |
|---|---|---|---|
| 2026-09-28 | 基线 HEAD 5b8426a + 既有工作树 | backend 默认单元门、Ruff、Mypy | 保留既有 P2 修复；格式门发现一处测试格式差异，已按 Ruff 格式化 |

## 基线命令与真实输出

工作目录：`backend`。以下为本轮命令输出，非历史数字。

### p2-baseline-pytest.log

```text
........................................................................ [ 10%]
........................................................................ [ 21%]
........................................................................ [ 32%]
........................................................................ [ 43%]
........................................................................ [ 54%]
........................................................................ [ 65%]
........................................................................ [ 76%]
........................................................................ [ 87%]
........................................................................ [ 98%]
............                                                             [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
660 passed, 58 deselected, 1 warning in 73.40s (0:01:13)

```

### p2-baseline-ruff.log

```text
All checks passed!

```

### p2-baseline-format.log

```text
unformatted: File would be reformatted
   --> tests\test_facts_committer_integration.py:214:35
    |
213 |         chunk = (
    -             await session.execute(
    -                 select(Chunk).where(Chunk.chunk_id == fact.source_chunk_id)
    -             )
214 +             await session.execute(select(Chunk).where(Chunk.chunk_id == fact.source_chunk_id))
215 |         ).scalar_one()
    |

1 file would be reformatted, 144 files already formatted

```

### p2-baseline-format-fixed.log

```text
145 files already formatted

```

### p2-baseline-mypy.log

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:245: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:453: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:483: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:541: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1094: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1102: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1137: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:121: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:173: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:216: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:176: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 118 source files

```

复跑：`python -m pytest --tb=short -ra`、`python -m ruff check app tests migrations ../scripts`、`python -m ruff format --check app tests migrations ../scripts`、`python -m mypy`。统一使用 backend/.venv/Scripts/python.exe。

## 阶段一：PDF 事实防线与迁移在线验证

新增 `facts/pdf_guard.py`，按完整别名检查 PDF 标签、相邻列文字及负数括号；不改变抽取质量分定义。无法确认完整的候选写入缺口，HTML 匹配继续使用既有路径。

在线集成首先发现版本链唯一约束失败。升级部分唯一索引后原用例仍失败，定位为用例在标旧前插入第二个当前行；现改为事务内“插非当前新行 → 标旧 → 激活新行”。临时 schema 的升级/降级验证全程 rollback，未降级开发库。

运行记录追加：2026-09-28 / 基线 6aae795 + 阶段一工作树 / 默认单元门与真实 PostgreSQL / 见各命令输出。

迁移前、迁移后旧用例失败快照：

### p2-db-check.log（末尾）

```text
=========================== short test summary info ===========================
FAILED tests/test_facts_query_integration.py::TestQueryFactsOnRealDb::test_same_identity_supersede_is_writable
1 failed, 23 passed, 1 warning in 9.59s
```

### p2-db-after-migrate.log（末尾）

```text
=========================== short test summary info ===========================
FAILED tests/test_facts_query_integration.py::TestQueryFactsOnRealDb::test_same_identity_supersede_is_writable
1 failed, 23 passed, 1 warning in 6.12s
```

### python -m pytest tests/test_facts_pdf_guard.py tests/test_facts_extractor.py --tb=short -ra

```text
........................................................................ [ 90%]
........                                                                 [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
80 passed, 1 warning in 58.19s

```

### python -m alembic current

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
feb081462c5b

```

### python -m alembic upgrade head

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade feb081462c5b -> a3f1c0de5b27, p2_f03_facts_partial_unique

```

### python -m alembic check

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.schemas
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.tables
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.types
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.constraints
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.defaults
INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.comments
No new upgrade operations detected.

```

### python -m pytest -m integration tests/test_facts_migration_integration.py tests/test_facts_committer_integration.py tests/test_facts_query_integration.py -ra

```text
.........................                                                [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
25 passed, 1 warning in 7.78s

```

### python -m ruff check app tests migrations ../scripts

```text
All checks passed!

```

### python -m ruff format --check app tests migrations ../scripts

```text
148 files already formatted

```

### python -m mypy

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:245: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:453: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:483: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:541: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1094: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1102: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1137: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:176: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:121: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:173: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:216: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 121 source files

```
