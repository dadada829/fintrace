"""同一报告范围内的确定性数值与独立披露子需求。"""

from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from app.api.schemas.retrieve import EvidenceBundleModel, EvidenceItemModel, RequirementModel
from app.facts.metric_dict import ANNUAL_COMPARISON_CODES, by_code
from app.rag.calibration import COMPOSITE_COVERAGE_POLICY
from app.rag.models import ANNUAL_YOY_FORMULA

_RULES = {
    "current - base": "structured-period-delta-v1",
    "current / base - 1": "structured-growth-rate-v1",
    ANNUAL_YOY_FORMULA: "structured-annual-yoy-same-report-v1",
}
_IDENTITY = ("entity_id", "scope", "period_type", "unit", "scale", "currency")
_FALLBACK = "本次未能完整交付数值与披露的联合分析，请核对证据明细。"


@dataclass(frozen=True)
class CompositeNumber:
    facts: tuple[EvidenceItemModel, ...]
    formula: str | None

    @property
    def current(self) -> EvidenceItemModel:
        return self.facts[0]

    @property
    def derivation_version(self) -> str:
        if self.formula is None:
            raise ValueError("a fact has no derivation")
        return _RULES[self.formula]

    def claim(self, presentation: dict[str, Any]) -> dict[str, Any]:
        segment = presentation["segments"][0]
        current = self.current
        numeric = {
            **segment["numeric"],
            **{
                key: getattr(current, key)
                for key in (
                    "entity_id",
                    "metric_code",
                    "scope",
                    "period_type",
                    "period_start",
                    "period_end",
                )
            },
        }
        text = segment["text"]
        if self.formula:
            prior = self.facts[1]
            metric = by_code(current.metric_code) if current.metric_code else None
            label = metric.name_cn if metric else current.label or current.metric_code
            windows = " → ".join(
                " 至 ".join(date for date in (fact.period_start, fact.period_end) if date)
                for fact in (prior, current)
            )
            text = f"{label}（{current.scope}；{windows}）：{text}"
        return {
            **segment,
            "claim_id": "C00",
            "type": "derived_analysis" if self.formula else "disclosed_fact",
            "text": text,
            "numeric": numeric,
            "numeric_refs": ["N01"],
            "requirement_refs": ["V01", "V02"] if self.formula else ["V01"],
            "source_refs": [f"N-{ref}" for ref in segment["source_refs"]],
            "derivation_ref": "D01" if self.formula else None,
        }

    def derivations(self, claim: dict[str, Any]) -> list[dict[str, Any]]:
        if self.formula is None:
            return []
        return [
            {
                "derivation_ref": "D01",
                "rule_version": self.derivation_version,
                "formula": self.formula,
                "numeric_ref": "N01",
                "input_fact_ids": [fact.fact_id for fact in self.facts],
                "source_refs": claim["source_refs"],
            }
        ]


def bind_composite_number(
    bundle: EvidenceBundleModel, *, annual_metric: str | None = None
) -> CompositeNumber | None:
    if (
        bundle.route not in {"facts", "calculation"}
        or bundle.sufficiency != "sufficient"
        or bundle.retrieval_health not in {"normal", "degraded"}
        or len(bundle.answer_slots) != 1
        or any(not requirement.satisfied for requirement in bundle.requirements)
    ):
        return None
    required = ["numeric_value"] if bundle.route == "facts" else ["calc_inputs", "numeric_value"]
    if [requirement.kind for requirement in bundle.requirements] != required:
        return None
    slot = bundle.answer_slots[0]
    by_evidence = {item.evidence_id: item for item in bundle.items}
    item = by_evidence.get(slot.evidence_id)
    if item is None or len(by_evidence) != len(bundle.items):
        return None
    facts: tuple[EvidenceItemModel, ...]
    if bundle.route == "facts":
        facts = (item,)
        formula = None
    else:
        formula = item.calc_formula
        by_fact = {source.fact_id: source for source in bundle.items if source.fact_id}
        if (
            formula not in _RULES
            or len(set(item.input_fact_ids)) != 2
            or len(item.input_fact_ids) != 2
            or not set(item.input_fact_ids) <= by_fact.keys()
            or len(by_fact) != sum(bool(source.fact_id) for source in bundle.items)
        ):
            return None
        facts = tuple(by_fact[fact_id] for fact_id in item.input_fact_ids)
        current, prior = facts
        if annual_metric is not None:
            metrics_match = formula in {ANNUAL_YOY_FORMULA, "current - base"} and (
                current.metric_code,
                prior.metric_code,
            ) == ANNUAL_COMPARISON_CODES.get(annual_metric)
        else:
            metrics_match = (
                formula != ANNUAL_YOY_FORMULA and current.metric_code == prior.metric_code
            )
        if (
            not current.period_end
            or not prior.period_end
            or current.period_end <= prior.period_end
            or not metrics_match
            or any(getattr(current, key) != getattr(prior, key) for key in _IDENTITY)
            or {fragment.model_dump_json() for fragment in item.source_fragments}
            != {fragment.model_dump_json() for fact in facts for fragment in fact.source_fragments}
        ):
            return None
    if any(
        fact.source_type != "fact"
        or fact.value_source_tier != "committed_fact"
        or fact.xbrl_agreement == "mismatch"
        or not all(
            (
                fact.fact_id,
                fact.entity_id,
                fact.metric_code,
                fact.scope,
                fact.period_type,
                fact.period_end,
                fact.source_fragments,
            )
        )
        or (fact.period_type != "point_in_time" and not fact.period_start)
        for fact in facts
    ):
        return None
    return CompositeNumber(facts, formula)


def disclosure_sources_match(text: EvidenceBundleModel, number: CompositeNumber) -> bool:
    anchor = number.current.source_fragments[0]
    return all(
        (
            fragment.doc_id,
            fragment.document_hash,
            fragment.source_version,
            fragment.parser_version,
            fragment.locator_version,
        )
        == (
            anchor.doc_id,
            anchor.document_hash,
            anchor.source_version,
            anchor.parser_version,
            anchor.locator_version,
        )
        for item in text.items
        for fragment in item.source_fragments
    )


def disclosure_eligible(text: EvidenceBundleModel, number: CompositeNumber) -> bool:
    return (
        text.route == "text_retrieval"
        and text.intent == "text_evidence"
        and text.sufficiency == "sufficient"
        and text.retrieval_health in {"normal", "degraded"}
        and not text.answer_slots
        and bool(text.items)
        and len(text.requirements) == 1
        and text.requirements[0].kind == "text_support"
        and text.requirements[0].satisfied
        and text.ranking is not None
        and bool(text.ranking.calibration_ref)
        and text.ranking.scoring_path == "rerank"
        and text.ranking.config_ref.get("coverage_policy") == COMPOSITE_COVERAGE_POLICY
        and text.constraints.get("entity_id") == number.current.entity_id
        and text.constraints.get("scope") in {None, number.current.scope}
        and text.constraints.get("period_end") in {None, number.current.period_end}
        and text.constraints.get("period_start") in {None, number.current.period_start}
        and text.constraints.get("period_type") in {None, number.current.period_type}
        and disclosure_sources_match(text, number)
    )


def compose_analysis(
    numeric: EvidenceBundleModel,
    disclosure_query: str,
    *,
    text: EvidenceBundleModel | None = None,
    presentation: dict[str, Any] | None = None,
    claim: dict[str, Any] | None = None,
    disclosure: dict[str, Any] | None = None,
    derivations: list[dict[str, Any]] | None = None,
    reason: str,
) -> dict[str, Any]:
    numeric_ok = claim is not None
    text_ok = (
        text is not None and text.sufficiency == "sufficient" and text.text_coverage == "complete"
    )
    completion = (
        (claim, presentation, disclosure)
        if claim is not None
        and presentation is not None
        and text_ok
        and disclosure is not None
        and disclosure["synthesis_status"] == "succeeded"
        else None
    )
    delivered = completion is not None
    numeric_requirements = [
        requirement.model_copy(
            update={"satisfied": False, "gap": requirement.gap or "缺少可绑定的数值"}
        )
        if not numeric_ok
        else requirement
        for requirement in numeric.requirements
        if requirement.kind in {"calc_inputs", "numeric_value"}
    ] or [
        RequirementModel(
            kind="numeric_value",
            detail="合法数值或跨期计算",
            satisfied=False,
            gap="缺少可绑定的数值",
        )
    ]
    text_requirement = RequirementModel(
        kind="text_support",
        detail=disclosure_query,
        satisfied=text_ok,
        gap=None if text_ok else "披露子问题未通过适用校准和完整覆盖检查",
    )
    requirements = [*numeric_requirements, text_requirement]
    numeric_health = numeric.retrieval_health
    text_health = text.retrieval_health if text else "normal"
    health = max((numeric_health, text_health), key=("normal", "degraded", "failed").index)
    states = {numeric.sufficiency, text.sufficiency if text else "insufficient"}
    if health == "failed":
        sufficiency = "insufficient"
    elif "conflicting" in states:
        sufficiency = "conflicting"
    elif "ambiguous" in states:
        sufficiency = "ambiguous"
    else:
        sufficiency = "sufficient" if numeric_ok and text_ok else "insufficient"
    joined = numeric.model_copy(
        update={
            "bundle_id": str(uuid4()),
            "route": "composite",
            "intent": "diagnostic",
            "probe_reason": "diagnostic",
            "query": f"{numeric.query}\n{disclosure_query}",
            "requirements": requirements,
            "items": [*numeric.items, *(text.items if text else [])],
            "answer_slots": numeric.answer_slots if delivered else [],
            "sufficiency": sufficiency,
            "retrieval_health": health,
            "text_coverage": text.text_coverage if text else "unavailable",
            "ranking": text.ranking if text else None,
            "channel_diagnostics": text.channel_diagnostics
            if text
            else numeric.channel_diagnostics,
            "gaps": list(
                dict.fromkeys(
                    [
                        *numeric.gaps,
                        *(text.gaps if text else []),
                        *(req.gap for req in requirements if req.gap),
                    ]
                )
            ),
            "warnings": list(dict.fromkeys([*numeric.warnings, *(text.warnings if text else [])])),
            "reason_codes": list(
                dict.fromkeys(
                    [
                        *numeric.reason_codes,
                        *(text.reason_codes if text else []),
                        *([] if numeric_ok and text_ok else [reason]),
                    ]
                )
            ),
        }
    )
    segments: list[dict[str, Any]] = [{"text": _FALLBACK, "source_refs": []}]
    sources: list[dict[str, Any]] = []
    citations: list[dict[str, Any]] = []
    mapping = []
    for index, requirement in enumerate(requirements):
        ref = "R01" if requirement is text_requirement else f"V{index + 1:02}"
        mapping.append(
            {"requirement_ref": ref, **requirement.model_dump(mode="json"), "claim_ids": []}
        )
    if completion is not None:
        final_claim, final_number, final_disclosure = completion
        segments = final_disclosure["segments"]
        sources = [
            *(
                {**source, "source_ref": f"N-{source['source_ref']}"}
                for source in final_number["sources"]
            ),
            *final_disclosure["sources"],
        ]
        citations = [*final_number["citations"], *final_disclosure["citations"]]
        for entry in mapping:
            ref = entry["requirement_ref"]
            entry["claim_ids"] = (
                [final_claim["claim_id"]]
                if ref in final_claim["requirement_refs"]
                else final_disclosure["verified_disclosure_requirements"][ref]
            )
    result = {
        "version": "upload-answer-v1",
        "presentation_version": "answer-presentation-v1",
        "answer": "\n".join(segment["text"] for segment in segments),
        "answer_mode": "grounded_generation"
        if delivered
        else "clarification"
        if sufficiency == "ambiguous"
        else "fallback",
        "synthesis_status": disclosure["synthesis_status"] if disclosure else "skipped_evidence",
        "segments": segments,
        "sources": sources,
        "citations": citations,
        "sufficiency": sufficiency,
        "health": health,
        "gaps": joined.gaps,
        "warnings": joined.warnings,
        "evidence": joined.model_dump(mode="json"),
        "analysis": {
            "version": "answer-composite-v1",
            "complete": delivered,
            "numeric_bundle_id": numeric.bundle_id,
            "disclosure_bundle_id": text.bundle_id if text else None,
            "requirements": mapping,
            "derivations": (derivations or []) if delivered else [],
            "reason_code": disclosure["synthesis"]["reason_code"] if disclosure else reason,
        },
    }
    if disclosure:
        result["synthesis"] = {
            **disclosure["synthesis"],
            "disclosure_bundle_id": disclosure["synthesis"]["bundle_id"],
            "bundle_id": joined.bundle_id,
        }
    return result
