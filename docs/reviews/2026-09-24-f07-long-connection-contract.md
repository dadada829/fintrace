# F-07 审查记录：长连接超时契约

## 日期与范围

- 日期：2026-09-24
- 范围：请求超时中间件、豁免路径配置及未来 SSE/长连接约定。

## 当前实现

项目当前没有 SSE endpoint，因此本次没有虚构路由或新增长连接实现。现有 `http.request_timeout_skip_paths` 通过路径前缀跳过请求超时，中间件也保留了响应已发送后的保护逻辑。

## 可复现验证

工作目录：`backend`

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_timeout.py -q
```

输出：`10 passed, 1 warning`。

覆盖内容包括豁免路径、前缀匹配、普通请求 504，以及响应已发送后不重复写响应。

## 后续契约

新增 SSE 或其它长连接 endpoint 时，必须同时：

1. 将稳定的路由前缀加入 `http.request_timeout_skip_paths`。
2. 为心跳、客户端断开和服务端取消增加测试。
3. 验证普通请求仍受超时保护，避免把全局超时关闭。

当前无需改动中间件；风险在于未来新增长连接时若漏配路径，连接会被普通请求超时提前终止。
