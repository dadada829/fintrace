"""准备入口契约；身份、权限、输入摘要和来源资格均不由客户端指定。"""

from datetime import UTC, datetime
from typing import Any, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.runs.budget import parse_limits


class PreparationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    request_id: UUID
    issuer: str = Field(
        pattern=r"^(sec-cik:[1-9][0-9]{0,9}|lei:[A-Z0-9]{18}[0-9]{2}|cn-(sse|szse|bse):[0-9]{6})$"
    )
    fiscal_year: int = Field(ge=1900, le=2200)
    mode: Literal["financial-six-checks-v1"] = "financial-six-checks-v1"
    as_of: AwareDatetime | None = None

    def user_intent(self) -> dict[str, Any]:
        value = self.model_dump(mode="json", exclude={"request_id"})
        if self.as_of is not None:
            value["as_of"] = self.as_of.astimezone(UTC).isoformat()
        return value


class ConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    revision: int = Field(ge=1)
    item_id: Literal[
        "document_selection", "authorization", "evidence_revision", "acquisition_candidate"
    ]
    evidence_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    candidate_id: str | None = Field(default=None, max_length=200)
    evidence_revision: int | None = Field(default=None, ge=1, le=2)

    @model_validator(mode="after")
    def revision_only_for_evidence(self) -> Self:
        if (self.item_id == "evidence_revision") != (self.evidence_revision is not None):
            raise ValueError("补证修订编号只适用于 evidence_revision 确认")
        return self


class StartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    revision: int = Field(ge=1)
    budget_limits: dict[str, Any]

    @field_validator("budget_limits")
    @classmethod
    def validate_budget(cls, value: dict[str, Any]) -> dict[str, Any]:
        # 与旧创建共用预算规范化；默认零模型预算由页面明确提交。
        return {k.value: str(v) for k, v in parse_limits(value).items()}


def timestamp(value: datetime) -> str:
    return value.isoformat()
