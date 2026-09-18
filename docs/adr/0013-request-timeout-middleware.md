# ADR-0013：请求级超时用纯 ASGI 中间件落地（不摘白名单）

- **状态**：已采纳
- **日期**：2026-09-18
- **关联阶段**：P0 收尾（P4/P7 受益）
- **触发**：[docs/reviews/2026-09-18-p0-code-review.md](../reviews/2026-09-18-p0-code-review.md) 的 R-04

## 背景

`http.request_timeout_s` 是一个**死配置**：`HttpSection` 里有定义、`config.yaml` 里有值、
动态覆盖白名单 `_OVERRIDABLE_EXACT` 里有条目，但全仓没有任何消费者（`main.py` 只装了
CORS 与 Trace 两个中间件）。

危险的不是"少一个功能"，而是**假安全感**：运维通过 `dynamic_config` 表把它改成 5，
日志会打印 `overrides_applied: ["http.request_timeout_s"]`（看起来改动生效了），
而真实行为毫无变化。白名单机制存在的意义是"可调与不可调有明确边界"，
一个边界内的空壳键会让这条边界整体失信。

`P4` 会放大它：接上模型长调用后，没有上限意味着慢请求持续占用连接直至连接池耗尽，
表现为"整体服务变慢"而不是"某个请求失败"，排查成本极高。

## 决策

**二选一中选"落地"**：实现 `RequestTimeoutMiddleware`（纯 ASGI），让配置真的生效，
而不是把它从白名单摘掉。

落地要点（四个坑写在实现文件里）：

1. 用 `asyncio.timeout_at` 在当前 Task 上就地生效，**不新建 Task** ——
   否则会破坏 `TraceIdMiddleware` 建立的 contextvar 传播（与 ADR-0003 同一类坑）。
2. 超时响应走**统一信封**（`SYS_1010` / HTTP 504），不是裸 504；且中间件装在
   **最内层**，让这个 504 流经 CORS 与 Trace（跨域浏览器能读到真实错误、响应带 trace 头）。
3. **SSE / 长连接必须豁免**（`http.request_timeout_skip_paths`，前缀匹配）——
   它们的"慢"是正常的（一条流可能开几分钟），一刀切会让 P4 的节点状态推送
   表现成"前端偶尔收不到后续事件"。
4. **超时时长每条请求现读配置**，不在构造中间件时缓存。中间件在 `create_app()`
   阶段装配，而 `dynamic_config` 的覆盖在 lifespan 里才应用 —— 缓存在构造期
   会让"运维改配置 / 日志显示覆盖生效 / 行为不变"这个假安全感以另一种形式重现，
   而那正是本条 ADR 要消灭的东西。读 pydantic 字段属性的开销可忽略，
   也就不需要为"配置变更后失效缓存"再引入一套机制。

同时新增错误码 `SYS_1010`（504），并补上 `_STATUS_TO_CODE[504]`。

## 备选方案

| 方案 | 为什么没选 |
|---|---|
| 从 `_OVERRIDABLE_EXACT` 摘掉、标注"P4 落地" | 能消除假安全感，但问题本身还在：P4 一上长调用就要重新做一遍，且期间没有任何超时保护。落地版本约 90 行 + 7 条测试，成本低于"留一个已知缺口等下一阶段" |
| 用 `BaseHTTPMiddleware` 包装 | 每个请求额外起 Task，contextvar 不回流（ADR-0003 已记录该坑）；且无法干净地在中途注入信封响应 |
| 用 `create_task` + `asyncio.wait_for` | 同上：新建 Task 破坏上下文传播；取消时机也更难控制 |
| 只靠反向代理（nginx / 网关）超时 | 应用层仍会被慢请求占住连接池；而且"超时发生在哪一层"变得不可观测（拿不到 trace_id 与信封） |
| 超时返回裸 504 | 破坏"所有出口都是信封"的约定，前端要多写一套解析分支（ADR-0002） |

## 代价

- 中间件栈顺序变得**有意义**：`add_middleware` 是 `insert(0, ...)`，最后 add 的在最外层。
  实现里把这条语义写进了 `_register_middleware` 的注释，并用
  `test_timeout_returns_envelope_504`（断言 504 带 trace 头）守住 —— 顺序装错会立刻失败
- 默认 300s 对 SSE 是"兜底而非保护"：新增长连接端点必须记得加进
  `request_timeout_skip_paths`（`config.yaml` 与该键的 description 都写了这句）
- 超时发生在响应已开始之后（流式响应中途卡住）时无法补信封，只能记录
  `request_timeout_after_response_start` 并交由上层关闭连接；这是 ASGI 的结构性限制

## 实测验证

`tests/test_timeout.py`（2026-09-18，10 项）：

- 超时返回信封 504（`SYS_1010`）且**带 trace 头**（守住中间件顺序）
- 正常请求不受影响
- 应用自己抛的 `TimeoutError` 不被改写成 504（走 500 / `SYS_1000`），
  靠 `loop.time() < deadline` 区分"我们的超时"与"业务异常"
- 豁免路径（前缀匹配）不被掐断；未豁免路径照常超时
- `timeout_s <= 0` 防御性放行；`HttpSection` 用 `gt=0` 在配置层拦住 0
- **动态覆盖立即生效**（`apply_overrides({"http.request_timeout_s": 0.05})` 后
  同一个 app 的下一个请求即 504），这条是"白名单不是空壳"的直接证明

### 已知的同类问题（留给 P7）

白名单的部分键只在**构造期**被消费，因此 `dynamic_config` 的覆盖对它们在
"不重启"的前提下无效：`logging.level` / `logging.format`（`setup_logging` 在
`create_app` 里）、`llm.model` / `llm.timeout_s`（`_init_dependencies` 在 lifespan
里、但早于 `manager.refresh()`）。`health.*` / `storage.min_free_mb` 没有这个问题
（注册表在 refresh 之后才建）。

这不是 R-04 特有，而是"白名单承诺"与"消费时机"的通用错配。P7 做自动热重载时
需要为每个可覆盖键明确一种策略：**每请求现读**（如本条）或**订阅 reload hook**，
并顺手把启动顺序改成"先 refresh 再初始化依赖"。在没有决定热重载语义之前
不动 lifespan 顺序，避免做两遍。
