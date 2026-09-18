# ADR-0004：三层配置 + 动态覆盖白名单

- **状态**：已采纳
- **日期**：2026-09-17
- **关联阶段**：P0
- **相关代码**：`app/config/settings.py`、`app/config/models.py`、`app/config/manager.py`、`app/config/store.py`

## 背景

配置来源如果没有明确分层，会出现三类事故：

1. **密钥进仓库**：API Key / DSN 被写进 `config.yaml` 提交到 Git，泄露不可撤回
2. **改了配置没生效**：运行时要调的参数需要重启，或改的地方和读的地方不是同一份
3. **配置写错但启动成功**：错误在某个分支被触发时才炸，症状与原因隔得很远

同时还有一个隐性风险：一旦允许"从数据库改任意配置"，等于开了一个
"改数据库即可改变服务行为"的后门 —— 审计与回滚都无从谈起。

## 决策

### 1. 三层，职责互斥

| 层 | 放什么 | 存放位置 | 是否入库 |
|---|---|---|---|
| `dynamic_config` 表 | 运行时可调项（**仅白名单键**） | PostgreSQL | 可审计 |
| `.env` | 密钥与部署差异 | `backend/.env` | ❌ |
| `config.yaml` | 结构性配置与默认行为 | `backend/config.yaml` | ✅ |
| 代码默认值 | 保证没有配置文件也能跑 | — | ✅ |

优先级：`dynamic_config` > `env` > `config.yaml` > 代码默认值。

### 1.5 `.env` 必须用绝对路径锚定（事后补记，2026-09-17）

最初写的是 `env_file=(".env",)` —— pydantic-settings 会把它**相对当前工作目录**解析。
后果：只有在 `backend/` 下启动才读得到 `.env`；从仓库根启动（`uvicorn --app-dir backend`）
或在 IDE 里把工作目录设成项目根时，`.env` 被**静默忽略**，直接回落到代码里的
localhost 占位值。

症状是"连不上数据库，但配置文件明明写对了" —— 排查时没人会怀疑"文件根本没被读到"，
方向会被完全带偏。而且它不报错、不告警，属于典型的静默失效。

修法：把路径锚定到 `backend/` 的绝对路径

```python
BACKEND_DIR = Path(__file__).resolve().parents[2]   # backend/
ENV_FILE = BACKEND_DIR / ".env"
```

配套两件事：

1. **占位值必须可识别**。默认 DSN 指向 `127.0.0.1` 且用不存在的账号，
   并提供 `is_using_default_database()` / `is_using_default_redis()`。
   健康检查据此把"配置没生效"拼进失败原因，与"依赖真的挂了"区分开 ——
   否则两者在日志里长得一样（都是连接失败），但处理方式截然不同
2. **加测试守住**：断言 `env_file` 是绝对路径、断言切换 cwd 后仍能读到、
   断言真实地址与密码不会出现在受 Git 跟踪的 `settings.py` 里

> 这条值得单独记下来的原因：它是我自己在"验证过 /readyz 正常"之后才被用户发现的问题。
> 当时服务确实连上了 —— 因为恰好是在 `backend/` 下启动的。**"当前路径恰好正确"
> 会掩盖路径相关的缺陷**，这类 bug 必须靠测试而不是靠"我试过没问题"来排除。

### 2. 动态覆盖走白名单

`is_overridable()` 只放行显式列出的键（以及 `health.checks.<name>.<field>` 这类结构化路径）。
不在白名单的键会被拒绝并记 warning。

**关键设计**：非法值导致**整批覆盖被拒绝**，回落到静态配置继续服务。
"改动不生效"是可接受的降级；"配置被改坏导致服务起不来"不可接受。

### 3. 启动 fail-fast

`EnvSettings.validate_for_env()` 在进程启动第一秒校验危险组合：

- `database_url` 必须是 `postgresql+asyncpg://` —— 用同步驱动会阻塞整个事件循环，
  这类错误的症状（吞吐上不去）与原因（驱动类型）隔得很远，线上排查成本极高
- `redis_url` 必须是 `redis://` / `rediss://`
- `prod` 环境不允许 `debug=true`，且日志必须是 `json`（否则采集端解析不了）

### 4. 配置错误要给出"人能照着修"的信息

`config.yaml` 解析失败时，抛出的是 `ConfigError`，`details.issues` 包含
**字段路径 + 类型 + 消息**；同时**不回显原始值**（配置里可能有内网地址）。

用 `extra="forbid"`：写错键名要报错而不是静默忽略 —— 静默忽略的后果是
"我明明改了配置却没生效"，排查成本极高。

### 5. 配置必须在 `create_app()` 阶段加载，不能拖到 lifespan

Starlette 在第一次 ASGI 调用时（uvicorn 发 lifespan.startup 的那一刻）
就构建完中间件栈，而中间件需要读配置（trace 头名、跳过路径、CORS 白名单）。
若配置在 lifespan 里才初始化，中间件只能用默认值，表现为
"改了 config.yaml 但中间件行为不变"这种很难查的问题。

## 备选方案

| 方案 | 为什么没选 |
|---|---|
| 全部配置放环境变量 | 长不出结构化配置（如 `health.checks.*`）；且"谁改的、何时改的"无从追溯 |
| 全部放 `config.yaml`（含密钥） | 密钥会被提交到 Git |
| 引入 etcd / Consul 等配置中心 | 单机项目，运维复杂度换不来收益 |
| 动态覆盖不设白名单 | 等于给数据库开了改写服务行为的后门 |
| 配置写错时自动回落到默认值 | 会把"配置没生效"变成静默故障，比启动失败更危险 |

## 代价

- 需要维护白名单（新增可调项要同时改代码）
- 三层合并增加了理解成本，所以 `GET /api/v1/meta/config` 必须能一眼看到"当前生效值 + 覆盖来源"
- `extra="forbid"` 使向前兼容变差：加字段前不能先发配置。对单机项目可接受

## 实测验证

`tests/test_config.py`、`tests/test_settings.py` 覆盖
缺失文件、空文件、语法错误、类型错误、未知键、白名单接受/拒绝、非法值回落、
密钥不回显；`scripts/smoke.py` 第 6 节实测配置快照的脱敏。

> 数字口径修正（2026-09-18 复核）：原文写"23 / 15 用例"，实测为 25 / 28
> （`pytest tests/test_config.py tests/test_settings.py --collect-only -q`）。
> 手写的用例数会随代码漂移，这里只记修正后的实测值 —— 复核时请重新跑命令，不要复述本行。
>
> 本轮修复另加了三处约束，都在同一层：
> 相对 `config_file` / `storage.data_dir` 锚定 `backend/`（`TestBackendPathAnchoring`）、
> `overridable_keys()` 展开结构化路径（`test_overridable_keys_expands_structural_paths`）、
> `http.request_timeout_s` 从死配置变成真正生效的请求级超时
> （见 [ADR-0013](./0013-request-timeout-middleware.md)）。
