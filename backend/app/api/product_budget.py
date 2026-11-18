"""逐次发送前预留共同预算；失败、超时、取消、结果未落库均保留未知费用。"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable, Mapping
from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.models import IngestSection
from app.db.models.index_jobs import IndexBatch, ProductModelCall, ProductQuestion
from app.embed.jobs import Factory, digest
from app.errors import RunStateConflictError

LLM_MAX_MESSAGE_BYTES = 64000
DispatchGuard = Callable[[AsyncSession, str], Awaitable[tuple[uuid.UUID, str]]]


async def register_product_question(
    session: AsyncSession,
    *,
    question_id: uuid.UUID,
    principal: str,
    digest: str,
    limit: int,
) -> None:
    await session.execute(text("SELECT pg_advisory_xact_lock(730271002)"))
    count = await session.scalar(select(func.count()).select_from(ProductQuestion)) or 0
    if count >= limit:
        raise RunStateConflictError("本批问答次数上限已达到")
    session.add(
        ProductQuestion(question_id=question_id, principal=principal, request_sha256=digest)
    )


async def spent(session: Any) -> Decimal:
    total = Decimal(0)
    for model in (IndexBatch, ProductModelCall):
        amount = await session.scalar(
            select(
                func.coalesce(
                    func.sum(
                        func.greatest(model.reserved, func.coalesce(model.actual, model.reserved))
                    ),
                    0,
                )
            )
        )
        total += amount or Decimal(0)
    return total


class BudgetSender:
    def __init__(
        self,
        factory: Factory,
        config: IngestSection,
        principal: str,
        role: str,
        *,
        guard: DispatchGuard | None = None,
        step: str | None = None,
    ):
        self.factory, self.config, self.principal, self.role = factory, config, principal, role
        self.call_ids: list[str] = []
        self.guard = guard
        self.step = step or role

    def bound(self, body: Mapping[str, Any]) -> tuple[Decimal, Decimal, Decimal]:
        c = self.config
        out_price: Decimal | None
        if not c.product_models_enabled or not c.product_billing_reference:
            raise RunStateConflictError("问答模型调用未登记费用政策")
        if self.role == "embedding":
            price = c.indexing_price_per_million
            inputs = body.get("input", [])
            if isinstance(inputs, str):
                inputs = [inputs]
            if (
                not isinstance(inputs, list)
                or not inputs
                or any(not isinstance(t, str) or len(t.encode()) > 8192 for t in inputs)
            ):
                raise RunStateConflictError("查询向量输入超过容量上界")
            tokens, output, out_price = len(inputs) * c.indexing_provider_token_limit, 0, Decimal(0)
        elif self.role == "rerank":
            price = c.product_rerank_price_per_million
            documents = body.get("documents", [])
            query = body.get("query", "")
            if (
                not documents
                or len(documents) > 100
                or any(
                    not isinstance(t, str) or len((query + t).encode()) > 32768 for t in documents
                )
            ):
                raise RunStateConflictError("重排输入超过容量上界")
            tokens = len(documents) * 32768
            if body.get("model") == "Qwen/Qwen3-Reranker-8B":
                # 当前文本模型：UTF-8 字节数覆盖正文 token，再为每对输入预留
                # 1024 tokens 的指令/分隔模板；仍受供应商单对 32768 上限约束。
                # 其他模型沿用原上限，旧调用的预留记录不重新计价。
                tokens = sum(min(32768, len((query + t).encode()) + 1024) for t in documents)
            output, out_price = 0, Decimal(0)
        else:
            price = c.product_llm_input_price_per_million
            out_price = c.product_llm_output_price_per_million
            # UTF-8 字节数 + 模板预留，作为文本 tokenizer 的保守上界；禁用图片/工具。
            message_bytes = len(str(body.get("messages", [])).encode())
            if message_bytes > LLM_MAX_MESSAGE_BYTES:
                raise RunStateConflictError("回答证据超过输入上界")
            tokens, output = 65536, body.get("max_tokens", 1024)
            if body.get("model") == "deepseek-flash":
                # 原 65536 上界 = 64000 输入字节 + 1536 模板余量。
                # 精简原文后只对新调用按实际字节数预留，旧调用不重新计价。
                tokens = message_bytes + (65536 - LLM_MAX_MESSAGE_BYTES)
            if output != 1024:
                raise RunStateConflictError("回答输出上界改变")
        if price is None or out_price is None:
            raise RunStateConflictError("未登记实际模型单价")
        return (
            (Decimal(tokens) * price + Decimal(output) * out_price) / Decimal(1000000),
            price,
            out_price,
        )

    def bind(self, url: str, body: Mapping[str, Any]) -> Any:
        async def send(client: httpx.AsyncClient, *, headers: Mapping[str, str]) -> httpx.Response:
            reserved, price, out_price = self.bound(body)
            call_id = uuid.uuid4()
            async with self.factory() as session:
                await session.execute(text("SELECT pg_advisory_xact_lock(730271001)"))
                turn_id = step = None
                if self.guard is not None:
                    turn_id, step = await self.guard(session, self.step)
                if await spent(session) + reserved > self.config.indexing_total_budget:
                    raise RunStateConflictError("共同费用上限已达到，模型调用暂停")
                session.add(
                    ProductModelCall(
                        call_id=call_id,
                        principal=self.principal,
                        role=self.role,
                        model=body["model"],
                        request_sha256=digest(dict(body)),
                        reserved=reserved,
                        state="reserved_unknown",
                        conversation_turn_id=turn_id,
                        conversation_step=step,
                    )
                )
                await session.commit()
            self.call_ids.append(str(call_id))
            response = await client.post(url, headers=headers, json=dict(body))
            try:
                payload = response.json()
                usage = payload.get("usage") if isinstance(payload, dict) else None
            except ValueError:
                usage = None
            actual = None
            if isinstance(usage, dict):
                prompt = usage.get("prompt_tokens", usage.get("total_tokens"))
                completion = usage.get("completion_tokens", 0)
                if (
                    isinstance(prompt, int)
                    and isinstance(completion, int)
                    and prompt >= 0
                    and completion >= 0
                ):
                    # 缓存全部按未命中、高峰单价保守计量；不伪称账单精确扣费。
                    actual = (Decimal(prompt) * price + Decimal(completion) * out_price) / Decimal(
                        1000000
                    )
            async with self.factory() as session:
                call = await session.get(ProductModelCall, call_id, with_for_update=True)
                if call is None:
                    raise RuntimeError("模型费用登记丢失")
                call.actual, call.usage = actual, usage if isinstance(usage, dict) else None
                call.state = (
                    "provider_succeeded" if response.status_code == 200 else "provider_failed"
                )
                if actual is not None and actual > reserved:
                    call.state = "billing_bound_exceeded"
                await session.commit()
            if actual is not None and actual > reserved:
                raise RunStateConflictError("模型实际用量超过登记上界，需核对供应商计费契约")
            return response

        return send
