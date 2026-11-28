"""独立来源比对与差异导出，严格区分期间和币种。"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.facts.models import Agreement, FactCandidate, PeriodPrecision, PeriodType, Scope


@dataclass(frozen=True)
class OfficialObservation:
    metric_code: str
    value: Decimal
    currency: str
    period_end: date
    period_start: date | None
    scope: Scope
    period_type: PeriodType
    entity_key: str
    source_url: str
    concept: str
    accession: str = ""
    filed_at: date | None = None
    scale: int = 1
    # Smallest displayed unit in `value` units; e.g. CNINFO snapshot reports integer 百万元.
    rounding_quantum: Decimal | None = None


@dataclass(frozen=True)
class ValidationResult:
    metric_code: str
    agreement: Agreement
    extracted_value: Decimal | None
    reference_value: Decimal | None
    difference: Decimal | None
    tolerance: Decimal | None
    source_urls: tuple[str, ...]
    reason: str | None = None


def validate_candidate(
    candidate: FactCandidate,
    observations: Sequence[OfficialObservation],
    *,
    entity_key: str,
    accession: str | None = None,
) -> ValidationResult:
    value = (
        candidate.value * candidate.scale
        if candidate.value is not None and candidate.scale is not None
        else None
    )

    def no_data(reason: str) -> ValidationResult:
        return ValidationResult(
            candidate.metric_code, Agreement.NO_DATA, value, None, None, None, (), reason
        )

    if (
        value is None
        or candidate.value is None
        or candidate.scale is None
        or not candidate.is_complete()
        or candidate.currency is None
        or candidate.period_precision != PeriodPrecision.EXACT
    ):
        return no_data("缺少完整口径、币种或精确日期")
    if candidate.period_type == PeriodType.DURATION and candidate.period_start is None:
        return no_data("发生额缺少期间起点，不能与季度/全年数据对齐")
    matches = [
        obs
        for obs in observations
        if (
            obs.metric_code == candidate.metric_code
            and obs.entity_key == entity_key
            and obs.currency == candidate.currency
            and obs.scope == candidate.scope
            and obs.period_type == candidate.period_type
            and obs.period_end == candidate.period_end
            and obs.period_start == candidate.period_start
            and (accession is None or obs.accession == accession)
            and (candidate.source_concept is None or obs.concept == candidate.source_concept)
        )
    ]
    if not matches:
        return no_data("独立来源没有相同口径的数据")
    values = {obs.value * obs.scale for obs in matches}
    if len(values) != 1:
        concepts = {obs.concept for obs in matches}
        urls = tuple(sorted({obs.source_url for obs in matches}))
        if accession and len(concepts) == 1 and "" not in concepts and len(urls) == 1:
            # A bound filing can contain several observations of the same concept.
            # Their disagreement stays visible even when one agrees with the extracted value.
            low, high = min(values), max(values)
            half_units = {
                value: max(
                    abs((obs.rounding_quantum or Decimal(0)) * obs.scale) / 2
                    for obs in matches
                    if obs.value * obs.scale == value
                )
                for value in (low, high)
            }
            tolerance = max(
                Decimal("0.000001") * max(abs(low), abs(high)),
                half_units[low] + half_units[high],
            )
            if high - low > tolerance:
                return ValidationResult(
                    candidate.metric_code,
                    Agreement.MISMATCH,
                    value,
                    None,
                    None,
                    tolerance,
                    urls,
                    "绑定申报内同一原始概念存在超出舍入容差的官方数值",
                )
        return no_data("独立来源同口径异值，需指定原报告 accession 或核对重述")
    reference = next(iter(values))
    delta = value - reference
    tolerance = Decimal("0.000001") * max(abs(value), abs(reference))
    if abs(delta) <= tolerance:
        agreement = Agreement.MATCH
    else:
        exponent = candidate.value.as_tuple().exponent
        if not isinstance(exponent, int):
            return no_data("数值精度无法判定")
        candidate_quantum = Decimal(1).scaleb(exponent)
        candidate_half_unit = abs(candidate_quantum * candidate.scale) / 2
        reference_half_unit = max(
            (
                abs(observation.rounding_quantum * observation.scale) / 2
                for observation in matches
                if observation.rounding_quantum is not None
            ),
            default=Decimal(0),
        )
        displayed_half_unit = max(candidate_half_unit, reference_half_unit)
        if abs(delta) <= displayed_half_unit:
            agreement = Agreement.ROUNDING_DIFF
        else:
            agreement = Agreement.MISMATCH
    return ValidationResult(
        candidate.metric_code,
        agreement,
        value,
        reference,
        delta,
        tolerance,
        tuple(sorted({obs.source_url for obs in matches})),
    )


def export_validation_report(path: Path, results: Sequence[ValidationResult]) -> None:
    """JSON 用字符串保存 Decimal，避免导出时损失精度。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            [asdict(result) for result in results], default=str, ensure_ascii=False, indent=2
        ),
        encoding="utf-8",
    )
