# ADR-0003：TraceID 用 contextvar + 纯 ASGI 中间件

- **状态**：已采纳
- **日期**：2026-09-17
- **关联阶段**：P0
- **相关代码**：`app/api/middleware/trace.py`、`app/observability/context.py`、`app/utils/ids.py`

## 背景

P0 要求"任何请求都能携带 trace_id 并在日志中查到完整链路"。
实现方式的选择直接决定了业务代码是否需要关心 trace_id —— 如果需要，
那它就不是"默认行为"，迟早会有人漏掉。

另外，trace_id 是**对外可见**的标识（出现在响应头里），并且会被原样写进日志，
所以它同时是一个安全输入面。

## 决策

### 1. 用 contextvar 而不是全局变量或显式传参

asyncio 下每个请求是一个 Task，contextvar 天然按 Task 隔离，不会串号。
业务代码通过 `get_logger(__name__).info(...)` 打日志时，`ContextFilter`
自动从 contextvar 取出 trace_id 注入 `LogRecord`，**不需要任何显式传参**。

### 2. 用纯 ASGI 中间件而不是 `BaseHTTPMiddleware`

`BaseHTTPMiddleware` 会为每个请求额外起一个 Task，**contextvar 在父子 Task 间
不会自动继承**，导致中间件里 set 的 trace_id 在端点里读不到。
纯 ASGI 中间件与端点在同一个 Task 内执行，contextvar 自然可见。

### 3. 外部传入的 trace_id 必须校验

`sanitize_trace_id()` 只放行长 1~64、字符集 `[A-Za-z0-9._-]` 的值。
非法值一律丢弃，改用新生成的 ID。

**为什么这是必需的**：trace_id 会被原样写进日志与响应头。不校验的话，
攻击者可以传入带 CRLF 的值做**日志注入**（伪造日志行，把真实攻击痕迹埋掉），
或者传入超长值撑爆日志存储。

被拒绝的值**记 warning**（`trace_id_rejected`），因为"有人在探测注入"本身就是
比丢弃更有价值的信号；但日志里只写拒绝原因、长度和一个字符白名单化后的截断预览，
不写原值 —— 否则防注入的校验会自己变成注入口（拒绝的理由恰恰可能是"它带 CRLF"）。
超长值连预览也不给，避免按输入长度放大日志体积。

### 4. 异常处理器自己写 trace 头

Starlette 的 `ServerErrorMiddleware` 位于所有 user middleware **之外**，
未捕获异常产生的 500 响应**不会流经我们的中间件**，于是 trace 头会丢失 ——
而这恰恰是最需要 trace_id 的场景（用户报"500 了"，你却没有线索）。

因此异常处理器也写这个头，取值优先用 contextvar，兜底用 `scope["state"]`
（此时 contextvar 已被 reset）。中间件侧用 **upsert（存在则覆盖）** 而不是
append，保证两条路径同时写也只产生一个头。

### 5. 在响应头发出时记访问日志

不等 body 结束。对 SSE 这类长连接，等 body 结束意味着日志在几分钟后才出现，
观测价值归零。因此 `duration_ms` 的语义是"到首字节"（TTFB），字段注释里已标明。

## 备选方案

| 方案 | 为什么没选 |
|---|---|
| 全局变量存 trace_id | 并发请求会串号 |
| 每个函数显式传 `trace_id` 参数 | 侵入性强，一定有人漏传；且污染业务签名 |
| `BaseHTTPMiddleware` | contextvar 跨 Task 不继承（见上） |
| 日志里不带 trace_id，靠时间戳对齐 | 并发下无法区分请求归属，排障靠猜 |
| 信任外部传入的任意 trace_id | 日志注入 / 日志存储膨胀 |

## 代价

- contextvar 在"中间件之外"（如 ServerErrorMiddleware 处理的路径）不可靠，
  需要 `scope["state"]` 兜底 —— 两处取值逻辑，是复杂度成本
- 访问日志的 `duration_ms` 对 SSE 语义是 TTFB 而非总时长，需要读注释才不会误判
- `get_logger()` 必须被使用（禁止裸 `print`），由 Ruff 的 `T20` 规则强制

## 实测验证

`scripts/smoke.py` 第 3、4 节：透传、非法值拒绝、CRLF 注入防护
（用裸 socket 发送，因为 `urllib` 会在客户端就拒发含 CRLF 的头，
无法验证服务端防护）、500 路径的 trace 头回写。
`tests/test_trace.py` 共 14 个用例，含 SSE 放行与上下文隔离。
`tests/test_ids.py`（10 用例）直接覆盖校验与日志：合法值静默、拒绝必有日志、
日志里不出现原值、格式化后（JSON 与 console）仍是单行、超长值只记长度。
