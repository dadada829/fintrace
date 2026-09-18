"""元信息路由：给前端/运维看"当前服务到底按什么配置在跑"。

这个路由同时是两个机制的活样例：
1. 自动信封化 —— 函数只 return 业务对象，没有手写 code/message/trace_id
2. 配置脱敏 —— 密钥只暴露"是否已配置"，DSN 的密码段被盖掉

新增业务路由时照抄这个文件的写法即可（这是 P0 退出标准里"零决策"的示范）。
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app import __version__
from app.api.envelope import make_router
from app.config.manager import get_config
from app.observability.context import get_trace_id
from app.observability.redaction import redact_mapping
from app.utils.clock import iso_now

router = make_router(tags=["meta"])


class PingInfo(BaseModel):
    service: str
    version: str
    env: str
    server_time: str = Field(description="ISO-8601 UTC")
    echo: dict[str, Any] | None = Field(
        default=None, description="回显调用方传入的 trace 上下文，用于验证链路"
    )


class ConfigSnapshot(BaseModel):
    env: str
    debug: bool
    config_file: str
    sections: dict[str, Any] = Field(description="生效的 config.yaml（已应用动态覆盖）")
    dynamic_overrides: dict[str, Any] = Field(description="来自 dynamic_config 表的覆盖")
    overridable_keys: list[str] = Field(description="允许被动态覆盖的键白名单")
    integrations: dict[str, Any] = Field(
        description="外部依赖的配置状态；密钥只报 configured/missing，不回显值"
    )


@router.get("/meta/ping", summary="连通性与链路验证", response_model=PingInfo)
async def ping() -> PingInfo:
    """返回服务信息与当前 trace_id。

    调用方可以用它验证：响应头 X-Trace-Id、响应体 trace_id、后端日志里的
    trace_id 三者一致 —— 这就是 P0 "全链路可追踪"的最小验收动作。
    """
    config = get_config()
    return PingInfo(
        service=config.file.app.name,
        version=__version__,
        env=config.env.env,
        server_time=iso_now(),
        echo=redact_mapping({"trace_id": get_trace_id()}),
    )


@router.get("/meta/config", summary="生效配置快照", response_model=ConfigSnapshot)
async def config_snapshot() -> ConfigSnapshot:
    config = get_config()
    # 过一遍脱敏：即使当前实现里 secrets 只放状态字符串，
    # 也要防止以后有人往 sections 里塞了带密码的值而忘记处理
    payload = redact_mapping(config.effective_dict())
    return ConfigSnapshot.model_validate(payload)


__all__ = ["router"]
