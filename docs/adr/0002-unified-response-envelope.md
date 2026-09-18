# ADR-0002：统一响应信封 + 自动信封化路由

- **状态**：已采纳
- **日期**：2026-09-17
- **关联阶段**：P0
- **相关代码**：`app/api/envelope.py`、`app/api/schemas/response.py`、`app/api/middleware/errors.py`

## 背景

P0 的退出标准是："新增一个 API 路由时，打日志 / 带 trace / 抛错误码三件事
不需要额外决策 —— 都是默认行为。"

这意味着响应结构必须是**框架保证**的，而不是**开发者纪律**保证的。
如果依赖纪律，随着路由数量增长，一定会出现某些路由返回裸 payload、
某些错误路径漏了 trace_id，前端不得不为每个接口写特例。

## 决策

1. 所有响应体统一为 `{code, message, data, trace_id, details?}`
2. 通过自定义 `APIRoute`（`EnvelopeAPIRoute`）在**框架层**自动套用信封，
   业务 handler 只 `return` 业务对象
3. 所有业务路由必须用 `make_router()` 工厂创建，并用测试固化这条约定
4. 成功用 `code="OK"`，失败用结构化错误码（见 ADR-0006）

### 实现中的三个关键点

这三处都是实际踩过的坑，写在这里避免以后改坏：

**(1) 不能包 `get_route_handler`，必须替换 endpoint。**
`super().get_route_handler()` 已经完成了 response_model 校验与序列化，
此时拿到的已经是 `Response`，再拆包会很脆弱。正确做法是在 `__init__` 阶段
替换 endpoint，让 FastAPI 的校验机制作用在"信封"这一层。

**(2) 必须跳过 async generator 端点。**
FastAPI 用 `is_async_gen_callable(endpoint)` 判断是否走流式分支。
如果把 async generator 包成普通 coroutine，FastAPI 会把它当普通返回值序列化并报错。
SSE 端点本身就是 async generator 且自己构造事件帧，因此原样放行。

**(3) 显式声明 `response_model` 时必须自动包一层。**
若原样透传 `response_model=X`，FastAPI 会拿 `X` 去校验我们包装后的 `ApiResponse`，
运行时抛 `ResponseValidationError` —— 即"一写 response_model 就 500"。
所以要做 `ApiResponse[X]` 转换。

判定"是否已经是信封"不能用 `typing.get_origin`：pydantic v2 的
`__class_getitem__` 生成的是**新的具体模型类**而非 typing 别名，
`get_origin` 返回 `None`。必须读 `__pydantic_generic_metadata__["origin"]`。

## 备选方案

| 方案 | 为什么没选 |
|---|---|
| 每个 handler 手写 `ApiResponse(...)` | 违反 P0 目标：引入"是否记得写信封"这个决策点，必然出现漏写 |
| 用中间件包装 JSON body | 中间件拿不到 handler 的返回值，只能解析/重写字节流，脆弱且无法处理流式响应 |
| 依赖 `response_model=ApiResponse[X]` 声明 + FastAPI 校验 | 每个路由都要写，且无法自动填充 trace_id |
| 不统一信封，用 HTTP 状态码表达错误 | 同一状态码无法区分语义（409 既可能是审批待处理，也可能是状态冲突） |

## 代价

- `EnvelopeAPIRoute` 依赖 FastAPI 内部实现（`DefaultPlaceholder`、`APIRoute.__init__` 的
  `response_model` 语义），**升级 FastAPI 时需要回归验证**。
  缓解：`tests/test_envelope.py` 覆盖了成功 / 异常 / 校验失败 / 显式 response_model / SSE 五类路径
- OpenAPI 里所有响应都多一层信封，前端生成的 SDK 会多一层解包
- 流式端点是例外（不加信封），需要在文档里说明

## 实测验证

`scripts/smoke.py` 第 1、5 节实测信封结构与错误路径信封；
`tests/test_envelope.py` 共 12 个用例覆盖上述三个实现要点。
