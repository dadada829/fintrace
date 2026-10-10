"""自动信封化的 APIRoute。

这是 P0 "零决策新增路由" 的核心机制：业务路由只管 return 业务对象，
信封（code/message/data/trace_id）由本模块自动补齐。

实现要点（踩过的坑记录在这里，避免以后改坏）：
1. 不能在 get_route_handler 里包一层再调用 super() —— 因为 super() 已经完成了
   response_model 校验与序列化，此时拿到的已经是 Response，再拆包会很脆弱。
   正确做法是在 __init__ 阶段替换 endpoint，让 FastAPI 的校验机制作用在
   "信封"这一层。
2. 必须跳过 async generator 端点。FastAPI 内部会用
   is_async_gen_callable(endpoint) 判断是否走流式分支；如果把 async generator
   包成一个普通 coroutine，FastAPI 会把它当普通返回值去序列化并报错。
   SSE 端点本身就是 async generator，且自己构造事件帧，因此原样放行。
3. response_model 用 fastapi.datastructures.DefaultPlaceholder 判断"用户是否显式
   指定"，而不是用 None 判断 —— 显式传 None 的语义是"不要 schema"，必须尊重。
   注意 Default 是工厂函数而非类，isinstance 必须针对 DefaultPlaceholder。
4. 用 functools.wraps 保留签名，FastAPI 才能继续正确解析依赖注入。
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any, get_origin, get_type_hints

from fastapi import APIRouter
from fastapi.datastructures import Default, DefaultPlaceholder
from fastapi.routing import APIRoute
from pydantic.errors import PydanticSchemaGenerationError
from starlette.responses import Response

from app.api.schemas.response import ApiResponse, ok

_STREAM_ORIGINS = {
    AsyncIterator,
    Iterator,
    # typing.AsyncGenerator / Generator 的未下标 origin 也是这两个
}


def _is_stream_annotation(annotation: Any) -> bool:
    origin = get_origin(annotation)
    if origin is None:
        return False
    if origin in _STREAM_ORIGINS:
        return True
    # collections.abc 下的 AsyncGenerator / AsyncIterable 等
    return getattr(origin, "__name__", "").startswith(("AsyncGen", "Gen", "AsyncIter", "Iter"))


def _is_response_annotation(annotation: Any) -> bool:
    return isinstance(annotation, type) and issubclass(annotation, Response)


def _is_envelope_model(model: Any) -> bool:
    """判断是否已经是 ApiResponse[...] / ApiResponse。

    注意不能用 typing.get_origin：pydantic v2 的 __class_getitem__ 生成的是
    一个**新的具体模型类**，不是 typing 别名，get_origin 会返回 None。
    必须读 pydantic 自己的 __pydantic_generic_metadata__ → origin。
    （这个区别决定了 response_model=ApiResponse[X] 会被识别为信封，
    还是被误当成业务 payload 再套一层 → ApiResponse[ApiResponse[X]] 校验失败。）
    """
    if model is ApiResponse:
        return True
    if get_origin(model) is ApiResponse:
        return True
    metadata = getattr(model, "__pydantic_generic_metadata__", None)
    if not isinstance(metadata, dict):
        return False
    return metadata.get("origin") is ApiResponse


def envelope_model_for(endpoint: Callable[..., Any]) -> Any | None:
    """从端点返回注解推断信封模型；无法推断时返回 None。"""
    try:
        hints = get_type_hints(endpoint)
    except Exception:  # noqa: BLE001 -- 任意第三方注解对象都可能在解析时抛出自定义异常
        # 注解里有无法解析的前向引用时不要崩，退化为"无 schema"
        return None

    annotation = hints.get("return")
    if annotation is None or annotation is type(None):
        return None
    if _is_response_annotation(annotation):
        return None
    if _is_stream_annotation(annotation):
        return None
    try:
        # annotation 是运行期取到的类型对象，mypy 无法把它当类型参数用
        return ApiResponse[annotation]  # type: ignore[valid-type]
    except (TypeError, PydanticSchemaGenerationError):
        # 捕 TypeError 不够：注解里含非 pydantic 类型（如 `Response | dict`）时
        # pydantic 抛的是 `PydanticSchemaGenerationError`，它**不是** TypeError
        # 的子类（实测确认）。只捕 TypeError 会让它逃出本函数 → EnvelopeAPIRoute
        # 构造 → create_app() 直接崩，而注释承诺的是"推断不出就退化为无 schema"。
        # 端点起不来比没有 OpenAPI 文档严重得多。
        return None


def _wrap(result: Any) -> Any:
    """把端点返回值包成信封；已经是 Response / ApiResponse 的原样放行。"""
    if isinstance(result, (Response, ApiResponse)):
        return result
    return ok(result)


def _wrap_endpoint(endpoint: Callable[..., Any]) -> Callable[..., Any]:
    # 流式端点原样放行（见模块 docstring 第 2 点）
    if inspect.isasyncgenfunction(endpoint) or inspect.isgeneratorfunction(endpoint):
        return endpoint

    if inspect.iscoroutinefunction(endpoint):

        @functools.wraps(endpoint)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            return _wrap(await endpoint(*args, **kwargs))

        return async_wrapper

    @functools.wraps(endpoint)
    def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
        return _wrap(endpoint(*args, **kwargs))

    return sync_wrapper


class EnvelopeAPIRoute(APIRoute):
    """自动把返回值包装为 ApiResponse 的路由类。"""

    def __init__(
        self,
        path: str,
        endpoint: Callable[..., Any],
        *,
        response_model: Any = Default(None),
        **kwargs: Any,
    ) -> None:
        if isinstance(response_model, DefaultPlaceholder):
            # 未显式声明：优先从返回注解推断出 ApiResponse[X]，
            # 推断不出就传 None —— 显式传 None 会关闭 FastAPI 自身的推断，
            # 避免它把裸 X 当成响应模型而与信封冲突。
            response_model = envelope_model_for(endpoint)
        elif response_model is not None and not _is_envelope_model(response_model):
            # 显式声明的是"业务 payload 模型"，信封由本类负责套上。
            # 这一步很关键：如果原样透传 response_model=X，FastAPI 会拿 X 去校验
            # 我们包装后的 ApiResponse，运行时必然报 ResponseValidationError。
            # 也就是说"声明 response_model 就炸"——这种坑必须在框架层堵掉，
            # 而不是靠文档提醒每个人别写。
            response_model = ApiResponse[response_model]
        super().__init__(path, _wrap_endpoint(endpoint), response_model=response_model, **kwargs)


def make_router(**kwargs: Any) -> APIRouter:
    """创建使用信封路由的 APIRouter。

    所有业务路由都必须用这个工厂创建，不要在别处直接 APIRouter()，
    否则会漏掉信封化 —— 契约由
    tests/test_envelope.py::test_all_business_routes_use_envelope_route 守住。
    """
    return APIRouter(route_class=EnvelopeAPIRoute, **kwargs)


__all__ = ["EnvelopeAPIRoute", "envelope_model_for", "make_router"]
