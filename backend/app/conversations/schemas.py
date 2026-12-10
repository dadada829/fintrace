"""Public conversation requests and the versioned memory contract."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.errors import RunStateConflictError
from app.facts.models import PeriodType, Scope
from app.rag.models import Comparison, ComparisonKind, PeriodWindow

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
DocumentSelection = Annotated[set[UUID], Field(min_length=1, max_length=32)]


class CreateConversation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title = "新会话"
    selected_doc_ids: DocumentSelection


class UpdateConversation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    selected_doc_ids: DocumentSelection | None = None
    reset_context: bool = False
    expected_context_version: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_changes(self) -> UpdateConversation:
        changes_context = self.selected_doc_ids is not None or self.reset_context
        if self.title is None and not changes_context:
            raise ValueError("至少提交一项会话修改")
        if changes_context and self.expected_context_version is None:
            raise ValueError("修改范围或重置上下文需要 expected_context_version")
        return self


class ConversationView(BaseModel):
    session_id: UUID
    title: str
    selected_doc_ids: list[UUID]
    scope_valid: bool
    context_version: int
    scope_revision: int
    active_turn_id: UUID | None
    last_turn_seq: int
    created_at: datetime
    updated_at: datetime
    expires_at: datetime | None


class ConversationPage(BaseModel):
    items: list[ConversationView]
    next_cursor: UUID | None


CONTEXT_SCHEMA_VERSION = 1
FocusField = Literal["entity", "metric", "period", "scope", "currency", "comparison"]
T = TypeVar("T")


def _nonblank_question(value: str) -> str:
    if not value.strip():
        raise ValueError("问题不能为空")
    return value


Question = Annotated[str, AfterValidator(_nonblank_question)]


class ClarificationReply(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    clarification_of_turn_id: UUID
    answer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class SubmitTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_request_id: UUID
    expected_context_version: int = Field(ge=0)
    question: Question
    clarification: ClarificationReply | None = None


class SourceIdentity(BaseModel):
    """Before resolving, the caller verifies these identities against current authorization."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    doc_id: UUID
    document_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_version: int = Field(ge=0)
    parser_version: str = Field(min_length=1)
    locator_version: str = Field(min_length=1)


class ContextValue(BaseModel, Generic[T]):
    model_config = ConfigDict(extra="forbid", frozen=True)

    value: T
    origin: Literal["user_explicit", "evidence_confirmed", "derived"]
    source_turn_id: UUID
    confirmation: Literal["explicit", "verified", "unresolved"]
    dependencies: tuple[SourceIdentity, ...] = ()

    @model_validator(mode="after")
    def verify_provenance(self) -> ContextValue[T]:
        if self.confirmation == "explicit" and self.origin != "user_explicit":
            raise ValueError("显式确认须来自用户输入")
        if self.origin == "evidence_confirmed" and (
            self.confirmation != "verified" or not self.dependencies
        ):
            raise ValueError("证据确认须绑定来源")
        return self

    def usable(self, sources: frozenset[SourceIdentity]) -> bool:
        return self.confirmation != "unresolved" and sources.issuperset(self.dependencies)


class Focus(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    entity: ContextValue[UUID] | None = None
    metric: ContextValue[str] | None = None
    period: ContextValue[PeriodWindow] | None = None
    scope: ContextValue[Scope] | None = None
    currency: ContextValue[str] | None = None
    comparison: ContextValue[Comparison] | None = None
    disclosure_topic: ContextValue[str] | None = None

    @model_validator(mode="after")
    def verify_comparison(self) -> Focus:
        if self.comparison is not None:
            comparison = self.comparison.value
            if (
                comparison.kind not in {ComparisonKind.YOY, ComparisonKind.SEQUENTIAL}
                or comparison.output not in {"rate", "delta"}
                or comparison.base_period is None
            ):
                raise ValueError("会话比较必须有有效算子、输出和基期")
        return self


class Clarification(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    reason: str
    field: FocusField | None = None
    entity_options: tuple[UUID, ...] = ()
    answer_options: tuple[str, ...] = ()


class ClarificationEntityChoice(BaseModel):
    entity_id: UUID
    name: str


class ClarificationView(Clarification):
    entity_choices: tuple[ClarificationEntityChoice, ...] = ()


class HistoryEntityBinding(BaseModel):
    entity_id: UUID
    episode_id: UUID
    revision: int


class PendingClarification(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    turn_id: UUID
    scope_revision: int = Field(ge=0)
    question: Question
    gap: Clarification


class ConversationContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    focus: Focus = Field(default_factory=Focus)
    blocked_reason: str | None = None
    pending: PendingClarification | None = None

    @classmethod
    def from_storage(cls, payload: object, schema_version: int) -> ConversationContext:
        """Read the stored shape before executing a turn."""
        if schema_version != CONTEXT_SCHEMA_VERSION:
            raise RunStateConflictError("会话上下文版本不受支持，请重置上下文")
        # Earlier writers omitted nulls recursively. Point-in-time windows
        # still require a period_start key when the dataclass is validated.
        if isinstance(payload, dict) and isinstance(focus := payload.get("focus"), dict):
            focus = dict(focus)
            for key in ("period", "comparison"):
                field = focus.get(key)
                if not isinstance(field, dict) or not isinstance(value := field.get("value"), dict):
                    continue
                window = value if key == "period" else value.get("base_period")
                if (
                    isinstance(window, dict)
                    and window.get("period_type") == PeriodType.POINT_IN_TIME
                    and "period_start" not in window
                ):
                    window = {**window, "period_start": None}
                    updated = window if key == "period" else {**value, "base_period": window}
                    focus[key] = {**field, "value": updated}
            payload = {**payload, "focus": focus}
        return cls.model_validate(payload)


class TurnView(BaseModel):
    turn_id: UUID
    seq: int
    question: str
    execution_status: Literal["pending", "running", "completed", "failed", "unknown"]
    resolution_status: Literal["resolved", "ambiguous", "unsupported"] | None = None
    sufficiency: Literal["sufficient", "insufficient", "conflicting", "ambiguous"] | None = None
    answer: dict[str, Any] | None = None
    clarification: ClarificationView | None = None
    clarification_turn_id: UUID | None = None
    reason: str | None = None
    context_version: int
    can_continue: bool
    content_hidden: bool = False


class TurnPage(BaseModel):
    items: list[TurnView]
    next_cursor: int | None
    context_version: int
    active_turn_id: UUID | None
    scope_valid: bool
