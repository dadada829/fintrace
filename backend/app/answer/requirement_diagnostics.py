"""Read-only ADR-0080 observations from the same synchronous disclosure execution."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Any, Literal

from app.api.product_quotes import _matches_witness
from app.observability.logging import get_logger

if TYPE_CHECKING:
    from app.answer.contracts import ClaimDraft, Verification
    from app.answer.disclosure_supplement import DisclosureSupplement
    from app.answer.planner import DisclosurePlan, DisclosureQuestion
    from app.api.product_budget import RequestModelBudget
    from app.api.product_quotes import QuoteDecision
    from app.api.schemas.retrieve import EvidenceBundleModel
    from app.rag.fanout import ChannelRun
    from app.rag.hydration import RankingHydration
    from app.rag.rerank_stage import RankingChain

logger = get_logger(__name__)

Stage = Literal[
    "numeric_admission",
    "numeric_source",
    "disclosure_setup",
    "disclosure_parse",
    "disclosure_retrieval",
    "disclosure_admission",
    "disclosure_supplement",
    "quote_selection",
    "disclosure_source",
    "grounding",
    "generation",
    "draft_validation",
    "semantic_verification",
    "joint_validation",
]


@dataclass(frozen=True, slots=True)
class RequirementResult:
    requirement_ref: str
    status: Literal["verified", "incomplete", "unassessed"]
    witness_refs: tuple[str, ...] = ()
    unassessed_aspects: tuple[str, ...] = ()
    reason: str | None = None
    attempt_ref: str | None = None


class DisclosureDiagnostics:
    """Collect identifiers and decisions from existing gates without interpreting evidence."""

    def __init__(self, numeric: EvidenceBundleModel, question: DisclosureQuestion) -> None:
        self.started = time.monotonic()
        self.stage: Stage = "numeric_admission"
        self.receipt: dict[str, Any] = {
            "version": "adr0080-disclosure-diagnostics-v1",
            "numeric_bundle_id": numeric.bundle_id,
            "numeric_sufficiency": numeric.sufficiency,
            "numeric_health": numeric.retrieval_health,
            "numeric_reason_codes": numeric.reason_codes,
        }
        self.requirements: list[dict[str, Any]] = []
        self.disclosure_aspects = question.aspects
        self.numeric_witnesses: tuple[str, ...] = ()
        self.selection_status: str | None = None
        self.unassessed_aspects: tuple[str, ...] = self.disclosure_aspects
        self.admission_gap: Literal["source_identity_mismatch", "source_unavailable"] | None = None
        self.grounding_refs: tuple[str, ...] = ()
        self.attempt_ref: str | None = None

    def advance(self, stage: Stage) -> None:
        self.stage = stage

    def bind(self, plan: DisclosurePlan) -> None:
        receipt = plan.receipt()
        self.requirements = receipt["requirements"]
        self.receipt["plan_sha256"] = receipt["plan_sha256"]
        self.numeric_witnesses = plan.input_fact_ids

    def observe_retrieval(
        self,
        chain: RankingChain | None,
        channels: dict[str, ChannelRun],
        hydration: RankingHydration | None,
    ) -> None:
        if (
            hydration
            and not hydration.items
            and any(
                drop.failure.value in {"hash_mismatch", "source_deleted", "locator_missing"}
                for drop in hydration.dropped
            )
        ):
            self.admission_gap = "source_unavailable"
        self.receipt["retrieval"] = {
            "channels": {
                name: {
                    "status": run.status,
                    "reason": run.reason_code,
                    "chunk_ids": [str(candidate.chunk_id) for candidate in run.candidates],
                }
                for name, run in channels.items()
            },
            "fused_chunk_ids": [str(item.chunk_id) for item in chain.items] if chain else [],
            "reranked_chunk_ids": [str(key) for key in chain.reranked_ids] if chain else [],
            "rerank_reason": chain.reason_code if chain else None,
            "hydrated_chunk_ids": [str(item.chunk_id) for item in hydration.items]
            if hydration
            else [],
            "hydration_drops": {drop.key: drop.failure.value for drop in hydration.dropped}
            if hydration
            else {},
        }

    def observe_bundle(self, bundle: EvidenceBundleModel) -> None:
        self.attempt_ref = bundle.bundle_id
        self.receipt["attempt"] = {
            "ref": bundle.bundle_id,
            "sufficiency": bundle.sufficiency,
            "health": bundle.retrieval_health,
            "reason_codes": bundle.reason_codes,
            "calibration_ref": bundle.ranking.calibration_ref if bundle.ranking else None,
            "evidence": [
                {"ref": item.evidence_id, "fused_rank": item.pre_rerank_rank}
                for item in bundle.items
            ],
        }

    def observe_selection(
        self, decision: QuoteDecision, *, baseline_quotes: tuple[str, ...] = ()
    ) -> None:
        self.selection_status = decision.coverage
        self.receipt["selection"] = {
            "status": decision.coverage,
            "sent": {option.option_id: option.evidence_id for option in decision.sent_options},
            "witness_refs": sorted({ref for ref, _ in decision.witnesses}),
        }
        if decision.aspects:
            self.unassessed_aspects = tuple(
                aspect.ref.split(".", 1)[1]
                for aspect in decision.aspects
                if aspect.status == "unknown"
            )
            self.receipt["selection"]["aspects"] = [
                {
                    "ref": aspect.ref,
                    "status": aspect.status,
                    "reason": aspect.reason,
                    "witness_refs": sorted({ref for ref, _ in aspect.witnesses}),
                    **(
                        {
                            "novel_witness_refs": sorted(
                                {
                                    ref
                                    for ref, span in aspect.witnesses
                                    if not any(
                                        _matches_witness(span, quote) for quote in baseline_quotes
                                    )
                                }
                            ),
                        }
                        if baseline_quotes
                        else {}
                    ),
                }
                for aspect in decision.aspects
            ]

    def observe_supplement(self, supplement: DisclosureSupplement) -> None:
        self.receipt["supplement"] = {
            "reason": supplement.reason,
            "aspect_refs": supplement.aspect_refs,
            "anchor_page": supplement.anchor_page,
            "candidate_refs": [item.evidence_id for item in supplement.items],
        }

    def observe_verification(self, verification: Verification, draft: ClaimDraft) -> None:
        claims = {claim.id: claim.quote_refs for claim in draft.claims}
        self.receipt["output_coverage"] = [
            {
                "ref": verdict.requirement_ref,
                "status": verdict.status,
                "claim_ids": verdict.claim_ids,
                "quote_refs": sorted(
                    {quote for claim in verdict.claim_ids for quote in claims.get(claim, ())}
                ),
            }
            for verdict in verification.requirements
        ]

    def finish(self, *, reason: str, complete: bool, budget: RequestModelBudget | None) -> None:
        if (supplement := self.receipt.get("supplement")) and supplement["candidate_refs"]:
            selection = self.receipt.get("selection", {})
            added = {
                ref
                for ref, evidence_id in selection.get("sent", {}).items()
                if evidence_id in supplement["candidate_refs"]
            }
            final_quotes = {
                entry["ref"]: set(entry["quote_refs"])
                for entry in self.receipt.get("output_coverage", ())
                if entry["status"] == "complete"
            }
            verified = [
                aspect["ref"]
                for aspect in selection.get("aspects", ())
                if complete
                and aspect["ref"] in supplement["aspect_refs"]
                and added.intersection(
                    aspect.get("novel_witness_refs", ()), final_quotes.get(aspect["ref"], ())
                )
            ]
            supplement["verified_aspects"] = verified
            supplement["reason"] = "verified_progress" if verified else "no_verified_progress"
        results = [
            RequirementResult(req["requirement_ref"], "verified", self.numeric_witnesses)
            for req in self.requirements[:-1]
        ]
        if self.requirements:
            status: Literal["verified", "incomplete", "unassessed"] = "unassessed"
            if complete:
                status = "verified"
            elif self.selection_status == "incomplete" or (
                self.stage == "semantic_verification"
                and reason == "composite_disclosure_unavailable"
            ):
                status = "incomplete"
            results.append(
                RequirementResult(
                    "R01",
                    status,
                    self.grounding_refs,
                    self.unassessed_aspects,
                    None if complete else self.admission_gap or reason,
                    self.attempt_ref,
                )
            )
        elif not complete:
            results.append(RequirementResult("V01", "unassessed", reason=reason))
            results.append(
                RequirementResult(
                    "R01",
                    "unassessed",
                    unassessed_aspects=self.disclosure_aspects,
                    reason="numeric_dependency_unavailable",
                )
            )
        logger.info(
            "answer_requirement_diagnostics",
            extra={
                "requirement_diagnostics": {
                    **self.receipt,
                    "requirements": self.requirements,
                    "results": [asdict(result) for result in results],
                    "stage": self.stage,
                    "reason": reason,
                    "joint_complete": complete,
                    "elapsed_ms": round((time.monotonic() - self.started) * 1000, 3),
                    "request_budget": budget.receipt() if budget is not None else None,
                }
            },
        )
