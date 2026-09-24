# F-01 动态配置刷新失败修复

日期：2026-09-24

## 修改

动态配置存储读取失败现在抛出 `DynamicConfigUnavailableError`，与“数据库正常但没有 active 覆盖”的空字典区分。`ConfigManager.refresh()` 遇到该异常时保留当前 last-known-good 动态覆盖；数据库正常返回空字典时仍会清空覆盖。

## 验证

工作目录：`backend`

命令：

```text
.venv\Scripts\python.exe -m pytest -q tests/test_config.py tests/test_lifecycle.py
.venv\Scripts\python.exe -m ruff check app/config tests/test_config.py tests/test_lifecycle.py
.venv\Scripts\python.exe -m ruff format --check app/config tests/test_config.py tests/test_lifecycle.py
git diff --check
```

结果：

- `46 passed`
- Ruff：`All checks passed!`
- Ruff format：`8 files already formatted`
- `git diff --check`：通过

限制：本阶段没有在线 PostgreSQL；存储层异常路径使用现有不可达数据库配置和单元测试覆盖。
