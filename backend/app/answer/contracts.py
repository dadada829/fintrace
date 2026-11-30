"""请求内冻结的生成上下文，以及 M2 的严格草稿/核验协议。"""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


@dataclass(frozen=True)
class GroundingQuote:
    quote_ref: str
    evidence_id: str
    quote: str
    witnesses: tuple[str, ...]
    source_ref: str
    fragment_json: str


@dataclass(frozen=True)
class GroundingContext:
    bundle_id: str
    question: str
    constraints_json: str
    requirements: tuple[tuple[str, str], ...]
    quotes: tuple[GroundingQuote, ...]
    limitations: tuple[tuple[str, str], ...]
    aspect_witnesses: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = ()


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Claim(_StrictModel):
    id: str = Field(pattern=r"^C[0-9]{2}$")
    type: Literal["disclosed_fact", "limitation"]
    text_template: str = Field(min_length=1, max_length=800)
    quote_refs: list[str] = Field(max_length=10)
    numeric_refs: list[str] = Field(max_length=0)
    requirement_refs: list[str] = Field(max_length=32)
    derivation_ref: None = None
    limitation_ref: str | None = None


class ClaimDraft(_StrictModel):
    claims: list[Claim] = Field(min_length=1, max_length=8)


class ClaimVerdict(_StrictModel):
    claim_id: str = Field(pattern=r"^C[0-9]{2}$")
    status: Literal["supported", "unsupported", "unknown"]


class RequirementVerdict(_StrictModel):
    requirement_ref: str
    claim_ids: list[str] = Field(max_length=8)
    status: Literal["complete", "incomplete", "unknown"]


class Verification(_StrictModel):
    claims: list[ClaimVerdict] = Field(min_length=1, max_length=8)
    requirements: list[RequirementVerdict] = Field(min_length=1, max_length=32)
    limitations_preserved: bool
