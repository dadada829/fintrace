"""冻结段落中的金额；不伪造表格来源，也不进入表格指标选择。"""

import re
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.diligence.contracts import (
    AnalysisPeriod,
    FinancialDecimal,
    FrozenContract,
    Name,
    NarrativeSource,
)
from app.facts.models import Scope
from app.ingest.normalize import parse_number

NUMBER = re.compile(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?")
MAGNITUDES = {None: 1, "thousand": 1000, "million": 10**6, "billion": 10**9}
SUFFIX = re.compile(
    r"(?:\s+(?P<magnitude>thousand|million|billion)\b)?"
    r"(?:\s+per\s+(?P<basis>basic|diluted)\s+share\b)?"
)


class NarrativeAmount(FrozenContract):
    fact_id: UUID
    entity_id: UUID
    metric_code: Name
    scope: Scope
    period: AnalysisPeriod
    value: FinancialDecimal
    # 首批来源仅覆盖美元金额及基本/稀释每股美元；其他币种/百分数须另行扩展。
    currency: Literal["USD"] = "USD"
    unit: Literal["USD", "thousand USD", "million USD", "billion USD", "USD/share"]
    scale: int = Field(gt=0, strict=True)
    per_share_basis: Literal["basic", "diluted"] | None = None
    source: NarrativeSource
    start: int = Field(ge=0, strict=True)
    end: int = Field(gt=0, strict=True)
    annotation_actor: Name
    annotation_version: Name
    impact_measurement: Literal["realized", "forecast"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def exact_amount(self) -> Self:
        text = self.source.raw_text
        if (self.start, self.end) not in {(m.start(), m.end()) for m in NUMBER.finditer(text)}:
            raise ValueError("段落金额不是完整原文数字区间")
        if text[self.start : self.end].endswith("%"):
            raise ValueError("段落美元金额不能使用百分数")
        if parse_number(text[self.start : self.end]) != self.value:
            raise ValueError("段落金额与原文数字不一致")
        if not re.search(r"\$\s*$", text[: self.start]):
            raise ValueError("段落金额缺少明确美元符号")
        suffix = SUFFIX.match(text, self.end)
        if suffix is None or self.scale != MAGNITUDES[suffix["magnitude"]]:
            raise ValueError("段落金额倍率与原文单位不一致")
        basis = suffix["basis"]
        magnitude = suffix["magnitude"]
        expected_unit = "USD/share" if basis else f"{magnitude} USD" if magnitude else "USD"
        if (
            self.per_share_basis != basis
            or self.unit != expected_unit
            or (basis and magnitude)
            or re.match(
                r"\s*(?:thousand|million|billion|trillion|percent|cents|per)\b",
                text[suffix.end() :],
            )
        ):
            raise ValueError("段落金额的每股口径或单位与原文不一致")
        return self
