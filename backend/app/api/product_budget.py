"""逐次发送前预留共同预算；失败、超时、取消、结果未落库均保留未知费用。"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Awaitable, Callable, Mapping
from decimal import Decimal
from typing import Any, Literal

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.models import IngestSection
from app.db.models.index_jobs import IndexBatch, ProductModelCall, ProductQuestion
from app.embed.jobs import Factory, digest
from app.errors import RunStateConflictError

LLM_MAX_MESSAGE_BYTES = 64000
DispatchGuard = Callable[[AsyncSession, str], Awaitable[tuple[uuid.UUID, str] | None]]
_ANSWER_MODEL_ROLES = frozenset(
    {"embedding", "rerank", "llm", "answer_generation", "answer_verification"}
)


class RequestModelBudget:
    """One admitted answer's model ceiling, with one attempt per registered role."""

    def __init__(
        self, deadline: float, limit_cny: Decimal | None, *, intent_parsing: bool = False
    ) -> None:
        self.deadline = deadline
        self.limit_cny = limit_cny
        self._reservations: dict[str, Decimal] = {}
        self._overrun = False
        self._disclosure_supplements = 0
        self.denial_reason: str | None = None
        self.roles = (
            _ANSWER_MODEL_ROLES | {"intent_parsing"} if intent_parsing else _ANSWER_MODEL_ROLES
        )

    def check_dispatch(self) -> None:
        if time.monotonic() >= self.deadline:
            raise TimeoutError("模型调用已超过问答截止时间")
        if self._overrun:
            raise RunStateConflictError("本次问答的模型实际用量已超过登记上界")

    def reserve(self, role: str, amount: Decimal) -> None:
        self.check_dispatch()
        if role not in self.roles or role in self._reservations:
            self.denial_reason = "request_model_calls"
            raise RunStateConflictError(
                "本次问答的模型步骤未登记或已经预留", details={"reason": self.denial_reason}
            )
        used = sum(self._reservations.values(), Decimal(0))
        if self.limit_cny is not None and used + amount > self.limit_cny:
            self.denial_reason = "request_budget"
            raise RunStateConflictError(
                "本次问答的全链费用上限已达到", details={"reason": self.denial_reason}
            )
        self._reservations[role] = amount

    def record_overrun(self, role: str, actual: Decimal) -> None:
        self._reservations[role] = actual
        self._overrun = True
        self.denial_reason = "billing_bound_exceeded"

    def reserved_for(self, *roles: str) -> Decimal:
        return sum((self._reservations.get(role, Decimal(0)) for role in roles), Decimal(0))

    def reserve_disclosure_supplement(
        self,
    ) -> Literal["request_deadline", "request_budget", "attempt_limit"] | None:
        if time.monotonic() >= self.deadline:
            return "request_deadline"
        if self._overrun or (
            self.limit_cny is not None
            and sum(self._reservations.values(), Decimal(0)) >= self.limit_cny
        ):
            return "request_budget"
        if self._disclosure_supplements:
            return "attempt_limit"
        self._disclosure_supplements += 1
        return None

    def receipt(self) -> dict[str, Any]:
        return {
            "limit_cny": str(self.limit_cny) if self.limit_cny is not None else None,
            "reserved_or_known_cny": str(sum(self._reservations.values(), Decimal(0))),
            "max_model_calls": len(self.roles),
            "reserved_roles": list(self._reservations),
            "denial_reason": self.denial_reason,
            **(
                {"disclosure_supplements": self._disclosure_supplements}
                if self._disclosure_supplements
                else {}
            ),
        }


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
        request_budget: RequestModelBudget | None = None,
    ):
        self.factory, self.config, self.principal, self.role = factory, config, principal, role
        self.call_ids: list[str] = []
        self.guard = guard
        self.step = step or role
        self.request_budget = request_budget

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
                or (self.request_budget is not None and len(inputs) != 1)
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
        budget = self.request_budget

        async def dispatch(client: httpx.AsyncClient, headers: Mapping[str, str]) -> httpx.Response:
            reserved, price, out_price = self.bound(body)
            call_id = uuid.uuid4()
            async with self.factory() as session:
                await session.execute(text("SELECT pg_advisory_xact_lock(730271001)"))
                identity = await self.guard(session, self.step) if self.guard is not None else None
                turn_id, step = identity if identity is not None else (None, None)
                if await spent(session) + reserved > self.config.indexing_total_budget:
                    raise RunStateConflictError("共同费用上限已达到，模型调用暂停")
                if budget is not None:
                    budget.reserve(self.role, reserved)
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
            if budget is not None:
                budget.check_dispatch()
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
            exceeded = actual is not None and actual > reserved
            if exceeded and budget is not None and actual is not None:
                budget.record_overrun(self.role, actual)
            async with self.factory() as session:
                call = await session.get(ProductModelCall, call_id, with_for_update=True)
                if call is None:
                    raise RuntimeError("模型费用登记丢失")
                call.actual, call.usage = actual, usage if isinstance(usage, dict) else None
                call.state = (
                    "provider_succeeded" if response.status_code == 200 else "provider_failed"
                )
                if exceeded:
                    call.state = "billing_bound_exceeded"
                await session.commit()
            if exceeded:
                raise RunStateConflictError("模型实际用量超过登记上界，需核对供应商计费契约")
            return response

        async def send(client: httpx.AsyncClient, *, headers: Mapping[str, str]) -> httpx.Response:
            async with asyncio.timeout_at(budget.deadline if budget is not None else None):
                return await dispatch(client, headers)

        return send
