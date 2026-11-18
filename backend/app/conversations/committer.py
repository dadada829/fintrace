"""Compute the next memory from a completed turn and its verified answer identity."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypeVar
from uuid import UUID

from app.conversations.resolver import AmbiguousQuestion, Resolution, UnsupportedQuestion
from app.conversations.schemas import (
    ContextValue,
    ConversationContext,
    Focus,
    PendingClarification,
    SourceIdentity,
)
from app.facts.models import Scope
from app.rag.models import PeriodWindow

T = TypeVar("T")


@dataclass(frozen=True)
class VerifiedAnswerIdentity:
    """Identity of the checked current-period answer, without any financial values."""

    entity: UUID
    metric: str
    period: PeriodWindow
    scope: Scope
    currency: str | None
    dependencies: tuple[SourceIdentity, ...]

    def supports(self, focus: Focus, sources: frozenset[SourceIdentity]) -> bool:
        return (
            bool(self.dependencies)
            and sources.issuperset(self.dependencies)
            and (focus.entity is None or self.entity == focus.entity.value)
            and (focus.metric is None or self.metric == focus.metric.value)
            and (
                focus.period is None
                or (
                    self.period.period_type,
                    self.period.period_start,
                    self.period.period_end,
                )
                == (
                    focus.period.value.period_type,
                    focus.period.value.period_start,
                    focus.period.value.period_end,
                )
            )
            and (focus.scope is None or self.scope == focus.scope.value)
            and (focus.currency is None or self.currency == focus.currency.value)
        )


def _retain(
    candidate: ContextValue[T] | None, sources: frozenset[SourceIdentity]
) -> ContextValue[T] | None:
    return candidate if candidate is not None and candidate.usable(sources) else None


def _verified(
    existing: ContextValue[T] | None,
    value: T | None,
    turn_id: UUID,
    dependencies: tuple[SourceIdentity, ...],
) -> ContextValue[T] | None:
    if existing is not None or value is None:
        return existing
    return ContextValue(
        value=value,
        origin="evidence_confirmed",
        source_turn_id=turn_id,
        confirmation="verified",
        dependencies=dependencies,
    )


def commit_memory(
    previous: ConversationContext,
    *,
    turn_id: UUID,
    scope_revision: int,
    current_sources: frozenset[SourceIdentity],
    execution_status: Literal["completed", "failed", "unknown", "revoked"],
    resolution: Resolution | None = None,
    sufficiency: Literal["sufficient", "insufficient", "conflicting", "ambiguous"] | None = None,
    verified_identity: VerifiedAnswerIdentity | None = None,
) -> ConversationContext:
    """Produce a value for atomic persistence by the turn owner after publication checks."""
    if execution_status != "completed":
        return ConversationContext(focus=previous.focus, blocked_reason=execution_status)
    if isinstance(resolution, AmbiguousQuestion):
        return ConversationContext(
            focus=previous.focus,
            pending=PendingClarification(
                turn_id=turn_id,
                scope_revision=scope_revision,
                question=resolution.question,
                gap=resolution.gap,
            ),
        )
    if isinstance(resolution, UnsupportedQuestion):
        return ConversationContext(focus=previous.focus, blocked_reason=resolution.reason)
    if resolution is None or sufficiency is None:
        raise ValueError("完成的已解析轮次需要证据裁决")
    if sufficiency == "ambiguous":
        return ConversationContext(focus=previous.focus, blocked_reason="ambiguous_evidence")

    candidate = resolution.focus
    if any(
        slot is not None and not current_sources.issuperset(slot.dependencies)
        for slot in (
            candidate.entity,
            candidate.metric,
            candidate.period,
            candidate.scope,
            candidate.currency,
            candidate.comparison,
            candidate.disclosure_topic,
        )
    ):
        return ConversationContext(focus=previous.focus, blocked_reason="revoked")
    focus = Focus(
        entity=_retain(candidate.entity, current_sources),
        metric=_retain(candidate.metric, current_sources),
        period=_retain(candidate.period, current_sources),
        scope=_retain(candidate.scope, current_sources),
        currency=_retain(candidate.currency, current_sources),
        comparison=_retain(candidate.comparison, current_sources),
        disclosure_topic=_retain(candidate.disclosure_topic, current_sources),
    )
    if sufficiency == "sufficient" and verified_identity is not None:
        proof = verified_identity
        if not proof.supports(candidate, current_sources):
            return ConversationContext(
                focus=previous.focus, blocked_reason="evidence_identity_mismatch"
            )
        focus = Focus(
            entity=_verified(focus.entity, proof.entity, turn_id, proof.dependencies),
            metric=_verified(focus.metric, proof.metric, turn_id, proof.dependencies),
            period=_verified(focus.period, proof.period, turn_id, proof.dependencies),
            scope=_verified(focus.scope, proof.scope, turn_id, proof.dependencies),
            currency=_verified(focus.currency, proof.currency, turn_id, proof.dependencies),
            comparison=focus.comparison,
            disclosure_topic=focus.disclosure_topic,
        )
    return ConversationContext(
        focus=focus, blocked_reason="unconfirmed_entity" if focus.entity is None else None
    )
