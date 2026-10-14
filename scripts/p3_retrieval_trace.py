"""进程内只观察生产函数，不改变参数/返回值；并发子阶段与整链耗时分开记录。"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import wraps
from typing import Any

from app.api.routers import retrieve as router
from app.rag import fanout, hydration


@dataclass
class RetrievalTrace:
    events: list[dict[str, Any]] = field(default_factory=list)
    retrieval: Any = None

    def durations(self) -> dict[str, float]:
        result: dict[str, float] = {}
        for event in self.events:
            name = event["stage"]
            result[name] = result.get(name, 0) + event["elapsed_ms"]
        return result


CURRENT: ContextVar[RetrievalTrace | None] = ContextVar("p3_public_retrieval_trace", default=None)


@contextmanager
def activate(trace: RetrievalTrace) -> Iterator[None]:
    token = CURRENT.set(trace)
    try:
        yield
    finally:
        CURRENT.reset(token)


def observed(function: Callable, name: str, *, capture: bool = False) -> Callable:
    @wraps(function)
    async def wrapped(*args: Any, **kwargs: Any) -> Any:
        trace = CURRENT.get()
        if trace is None:
            return await function(*args, **kwargs)
        started, error_type, result_status = time.perf_counter(), None, None
        stage = name + ("_" + kwargs["space"].value if "space" in kwargs else "")
        try:
            result = await function(*args, **kwargs)
            # fanout 单路异常转换成 failed 返回值；只看抛异常会漏掉降级。
            result_status = getattr(result, "status", None)
            if capture:
                trace.retrieval = result
            return result
        except BaseException as exc:
            error_type = type(exc).__name__
            raise
        finally:
            trace.events.append(
                {
                    "stage": stage,
                    "elapsed_ms": (time.perf_counter() - started) * 1000,
                    "error_type": error_type,
                    "result_status": result_status,
                }
            )

    return wrapped


@contextmanager
def observe_production(lexical_override: Callable | None = None) -> Iterator[None]:
    """默认仅包观察器；BM25 实验显式替换词法排序，最终还原所有函数。"""
    saved = []
    if lexical_override is not None:
        saved.append((fanout, "retrieve_lexical_channel", fanout.retrieve_lexical_channel))
        fanout.retrieve_lexical_channel = lexical_override
    targets = [
        (router, "_missing_documents", "document_scope", False),
        (router, "_run_structured_probe", "structured_probe", False),
        (router, "_run_retrieval_chain", "retrieval_chain", True),
        (router, "run_four_channels", "fanout_wall", False),
        (router, "_run_rerank", "rerank_wall", False),
        (router, "_hydrate_ranking", "hydrate_ranking_wall", False),
        (router, "_hydrate_structured", "hydrate_structured_wall", False),
        (router, "attach_original_pdf_context", "original_context", False),
        (hydration, "attach_original_pdf_context", "original_context", False),
        (fanout, "_shared_embedding", "embedding_wall", False),
        (fanout, "_run_lexical", "lexical_wall", False),
        (fanout, "_run_vector", "vector_sql_wall", False),
    ]
    try:
        for module, attr, name, capture in targets:
            original = getattr(module, attr)
            saved.append((module, attr, original))
            setattr(module, attr, observed(original, name, capture=capture))
        yield
    finally:
        for module, attr, original in reversed(saved):
            setattr(module, attr, original)
