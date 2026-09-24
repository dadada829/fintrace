# F-08 依赖告警记录：Starlette 与 httpx TestClient

## 日期与范围

- 日期：2026-09-24
- 范围：测试依赖兼容性告警，不改变生产请求链路。

## 实测环境

- fastapi `0.141.1`
- starlette `1.6.0`
- httpx `0.28.1`
- `httpx2`：未安装、环境中不存在

pytest 当前唯一相关告警为：

```text
StarletteDeprecationWarning:
Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
```

项目声明的是 `httpx>=0.27`，并已对 `DeprecationWarning:starlette.*` 做过滤。

## 处理决定

本阶段不盲目安装或升级 `httpx2`：项目没有明确的 FastAPI/Starlette/httpx 兼容矩阵，且当前环境没有该包。告警过滤只保持测试输出稳定，不等于完成迁移。

该项应作为依赖维护任务跟踪，待上游兼容方案和项目支持矩阵明确后，再统一调整依赖与测试基线。
