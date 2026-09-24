# F-02：启动时动态配置刷新顺序修复

## 问题

应用生命周期先构造 LLM、Embedding 等客户端，再从数据库加载动态配置。客户端在构造时固化 `model`、超时等字段，因此启动时数据库中的动态覆盖不会进入实际客户端；配置快照与运行时行为可能不一致。

## 修改

- 将 `ConfigManager.refresh(with_db=True)` 移到 `_init_dependencies()` 之前。
- 动态配置刷新后重新应用日志配置，使 `logging.*` 覆盖在本次启动中生效。
- 增加生命周期回归测试，验证动态 `llm.model` 在 LLM 客户端构造前已生效。
- 扩展测试夹具的 `load_db_overrides` 参数，默认保持单元测试不访问外部数据库，回归测试显式覆盖启动刷新路径。

## 实际验证

执行目录：`backend`

```text
\.venv\Scripts\pytest.exe -q -rA tests/test_lifecycle.py tests/test_config.py
47 passed, 1 warning
```

静态检查：

```text
\.venv\Scripts\ruff.exe check app tests
All checks passed!

\.venv\Scripts\ruff.exe format --check app tests
118 files already formatted

git diff --check
通过（无输出）
```

警告为既有的 Starlette/httpx `TestClient` 弃用警告，本阶段未改变测试客户端依赖。

## 限制与后续

本修复保证启动时构造的依赖读取最新动态配置。运行期间显式调用 `refresh()` 后，已经创建的 LLM/Embedding 客户端是否需要重建或热更新，仍属于后续运行期配置热重载设计；当前提交未改变该行为。
