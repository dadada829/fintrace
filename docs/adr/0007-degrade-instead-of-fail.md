# ADR-0007：依赖不可用时降级而非失败

- **状态**：已采纳
- **日期**：2026-09-17
- **关联阶段**：P0
- **相关代码**：`app/main.py`（lifespan / `_init_dependencies`）、`app/config/store.py`、`app/cache/redis.py`、`app/db/session.py`

## 背景

"依赖连不上"是最常见的运行时状况（本地没起数据库、Redis 重启、模型服务抖动）。
如果不加区分地让它导致进程启动失败，会得到两个坏结果：

1. **无法区分"配置错"与"依赖挂"**。前者应该让进程起不来（快速失败、立刻修配置），
   后者应该让进程起来但不可接流量（`/readyz` 503，等依赖恢复）。混在一起就失去了这个信号
2. **重启风暴**。依赖抖动 → 进程起不来 → 编排器重启 → 依旧起不来 → 无限循环

## 决策

### 1. 分清两类失败

| 类型 | 表现 | 处理 |
|---|---|---|
| **配置错**（DSN 语法错、必填项缺失、prod 下 debug=true） | 进程**起不来** | fail-fast，第一秒暴露 |
| **依赖挂**（DB 连不上、Redis 挂了、模型不可用） | 进程**起得来**，`/readyz` 返回 503 | 降级，等依赖恢复 |

### 2. 具体降级策略

| 组件 | 初始化失败时的行为 |
|---|---|
| PostgreSQL | 引擎构造失败只记日志；`/readyz` 报 503（critical）。业务写接口自然失败并返回 `INF_2001` |
| Redis | 连接失败只记 warning；`/readyz` 报 degraded（非 critical）；依赖 Redis 的能力降级 |
| LLM | 未配置或探活失败 → degraded；P0 阶段还没有真实推理调用，不影响接流量 |
| `dynamic_config` 读取 | 失败保留最近一次有效数据库覆盖；若配置文件已产生合法新版本，其动态字段仍原子生效 |

### 3. 引擎延迟创建，不在 import 时连库

`app/db/session.py` 的 `init_engine()` 由 lifespan 调用。
模块导入时不建立连接，好处是：任何 `import app.db` 的测试都不需要真实数据库，
且 `create_app()` 能在 DB 不可用时仍然完成装配。

`pool_pre_ping=True`：长连接被中间件/数据库掐断是必然事件，
pre_ping 让"拿到坏连接"变成"自动重连"，而不是偶发的诡异报错。

### 4. 已知例外：`fetch_active_overrides` 必须捕获 `OSError`

`except SQLAlchemyError` 不足以覆盖"数据库没启动"这个最常见场景 ——
此时 asyncpg 抛的是 `ConnectionRefusedError`（`OSError` 子类），
不会被 SQLAlchemy 包装。只捕 `SQLAlchemyError` 会让本地开发每次启动
都冒出一整个 ERROR 堆栈。

**这条本身是一个更重要的教训**：如果"没起数据库"这种常态都会打 ERROR，
久而久之就没人认真看 ERROR 日志了，真正的故障反而被淹没。
所以降级路径应当打 **warning 且信息精简**（类型 + 截断描述 + 影响说明），
而不是把原始堆栈整个倒出来。

### 5. `get_redis()` 在未初始化时返回"禁用"实例而非抛异常

可选依赖的调用方不必到处写 `None` 判断，降低误用概率。

## 备选方案

| 方案 | 为什么没选 |
|---|---|
| 依赖不可用就退出进程 | 无法区分配置错与依赖挂；会导致重启风暴 |
| 依赖不可用时静默继续，不暴露状态 | 变成静默故障，比失败更危险 |
| 启动时重试 N 次再决定 | 拉长启动时间，且仍然要回答"失败后怎么办"，没解决根本问题 |
| 用健康检查替代所有启动校验 | 配置错必须在启动期拦住（fail-fast），不能推迟到探针 |

## 代价

- 服务可能"起来了但基本不可用"，必须依赖 `/readyz` 正确接入编排器才能体现价值
- 需要纪律性地维护"哪些是配置错、哪些是依赖挂"的边界；边界模糊时会退化成"什么都降级"
- 降级路径多，测试需要显式注入桩（好处是这也让单测完全不依赖外部服务）

## 实测验证

- `tests/test_lifecycle.py`：`test_startup_survives_unreachable_dependencies`
  验证 DB / Redis / LLM 全不可达时进程仍能启动且 `/healthz`、`/api/v1/meta/ping` 正常
- `tests/test_lifecycle.py`：`test_dynamic_config_degrades_without_raising`
  验证 `fetch_active_overrides` 在库不可达时返回 `{}` 而不抛异常
- 实测（P0 验收运行时）：依赖全不可用的情况下启动日志中 **ERROR 数量为 0**，
  只有 `redis_connect_failed` 与 `dynamic_config_unavailable` 两条 warning
