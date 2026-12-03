"""Apply an explicitly confirmed scope to one eligible answer without learning it."""

from __future__ import annotations

from dataclasses import replace
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.product_budget import DispatchGuard
from app.conversations.preferences import PreferenceStore, ScopePreference
from app.conversations.resolver import Resolution, ResolvedQuestion, resolve_question
from app.conversations.schemas import SubmitTurn, TurnView
from app.conversations.turns import Admission, ConversationTurns, Executor
from app.rag.facts_scope import query_facts_scoped
from app.rag.models import Intent


class PreferredScopeTurn:
    """Optional entry point for the later release slice. Use one instance per request."""

    def __init__(self, flow: ConversationTurns, session_id: UUID, body: SubmitTurn) -> None:
        self.flow = flow
        self.session_id = session_id
        self.body = body
        self._used: tuple[UUID, ScopePreference] | None = None

    async def submit(self, *, execute: Executor, budget_seconds: float) -> TurnView:
        async def guarded_execute(
            resolution: ResolvedQuestion, question_id: UUID, deadline: float, guard: DispatchGuard
        ) -> dict[str, Any]:
            if self._used is None:
                return await execute(resolution, question_id, deadline, guard)
            _, used = self._used

            async def guarded(db: AsyncSession, step: str) -> tuple[UUID, str] | None:
                receipt = await guard(db, step)
                await PreferenceStore(db, self.flow.principal).require_scope(used)
                return receipt

            async with self.flow.factory.begin() as db:
                await guarded(db, "temporary_preference")
            return await execute(resolution, question_id, deadline, guarded)

        return await self.flow.submit(
            self.session_id,
            self.body,
            budget_seconds=budget_seconds,
            execute=guarded_execute,
            prepare=self._prepare,
            publication_check=self._check_publication,
        )

    async def _prepare(
        self, admitted: Admission, deadline: float, guard: DispatchGuard
    ) -> Resolution:
        result = resolve_question(
            self.body.question,
            turn_id=admitted.turn_id,
            scope_revision=admitted.scope_revision,
            context=admitted.context,
            documents=admitted.documents,
            reply=self.body.clarification,
        )
        if not isinstance(result, ResolvedQuestion) or self.body.clarification is not None:
            return result
        parsed = result.parsed
        constraints = parsed.constraints
        period = constraints.period
        if (
            parsed.intent != Intent.FACT_QUERY
            or result.r06
            or result.growth_requirement is not None
            or constraints.scope is not None
            or constraints.entity_id is None
            or constraints.metric_code is None
            or period is None
            or period.period_type is None
        ):
            return result
        async with self.flow.factory.begin() as db:
            await guard(db, "preference_read")
            used = await PreferenceStore(db, self.flow.principal).active_scope()
            if used is None:
                return result
            facts = await query_facts_scoped(
                db,
                allowed_doc_ids=constraints.allowed_doc_ids,
                entity_id=constraints.entity_id,
                metric_code=constraints.metric_code,
                period_end=period.period_end,
                period_start=period.period_start,
                period_type=period.period_type.value,
                scope=used.value.value,
                currency=constraints.currency,
                limit=1,
                deadline_monotonic=deadline,
            )
        if not facts:
            return result
        self._used = (admitted.turn_id, used)
        return replace(
            result,
            parsed=replace(parsed, constraints=replace(constraints, scope=used.value)),
            transient_preference=True,
        )

    async def _check_publication(self, db: AsyncSession, turn_id: UUID) -> None:
        if self._used is not None and self._used[0] == turn_id:
            await PreferenceStore(db, self.flow.principal).require_scope(self._used[1], lock=True)
