"""Full-denominator P5 quality gates. Missing independent evidence never becomes PASS."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.diligence.contracts import FinancialDecimal, FrozenContract, Name, Sha256
from app.diligence.datasets import DatasetManifest

RULES = tuple(f"R{i:02}" for i in range(1, 13))


class RuleGold(FrozenContract):
    case_id: Name
    doc_id: UUID
    rule_code: Literal[
        "R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08", "R09", "R10", "R11", "R12"
    ]
    triggered: bool = Field(strict=True)
    source_sha256: Sha256
    annotation_actor: Name
    review_actor: Name
    review_receipt_sha256: Sha256
    kind: Literal["real_financial", "engineering_fixture"]

    @model_validator(mode="after")
    def independent_review(self) -> RuleGold:
        if self.annotation_actor == self.review_actor:
            raise ValueError("财务真值需要独立复核者")
        return self


class FrozenGold(FrozenContract):
    dataset: DatasetManifest
    rules: tuple[RuleGold, ...]
    policy_sha256: Sha256
    protocol_version: Literal["p5-full-gates-v1"] = "p5-full-gates-v1"

    @model_validator(mode="after")
    def valid_cases(self) -> FrozenGold:
        if len({c.case_id for c in self.rules}) != len(self.rules):
            raise ValueError("重复 gold case")
        docs = {d.doc_id: d for d in self.dataset.documents}
        for case in self.rules:
            doc = docs.get(case.doc_id)
            if doc is None or doc.file_sha256 != case.source_sha256 or "rule_test" not in doc.roles:
                raise ValueError("规则真值不属于冻结规则数据集")
        return self


class RulePrediction(FrozenContract):
    case_id: Name
    outcome: Literal["triggered", "clear", "unassessed", "technical_failure"]
    result_sha256: Sha256


class RuleScore(FrozenContract):
    rule_code: Name
    positive_gold: int
    negative_gold: int
    tp: int
    fp: int
    fn: int
    tn: int
    unassessed: int
    missing: int
    precision: FinancialDecimal
    recall: FinancialDecimal
    f1: FinancialDecimal
    ready: bool


class GateEvidence(FrozenContract):
    """Hashes refer to an external raw proof manifest, not an asserted PASS bit."""

    gate: Literal[
        "determinism",
        "grounding",
        "citations",
        "hypotheses",
        "repairs",
        "persistence",
        "performance",
        "online_development",
    ]
    candidate_sha256: Sha256
    raw_manifest_sha256: Sha256
    status: Literal["pass", "fail", "not_run", "blocked"]
    detail: Name
    metrics: dict[str, Annotated[int, Field(strict=True, ge=0)]] = Field(default_factory=dict)
    checks: tuple[Name, ...] = ()


class EvaluationInput(FrozenContract):
    candidate_sha256: Sha256
    gold_sha256_before_prediction: Sha256
    gold: FrozenGold
    predictions: tuple[RulePrediction, ...]
    # Exact published output identities from independent full-report holdout runs.
    holdout_reports: tuple[tuple[UUID, Sha256], ...] = ()
    evidence: tuple[GateEvidence, ...] = ()

    @model_validator(mode="after")
    def frozen_candidate(self) -> EvaluationInput:
        if self.gold_sha256_before_prediction != self.gold.sha256:
            raise ValueError("评测 gold 与预测前冻结摘要不一致")
        ids = {c.case_id for c in self.gold.rules}
        if len({p.case_id for p in self.predictions}) != len(self.predictions) or any(
            p.case_id not in ids for p in self.predictions
        ):
            raise ValueError("预测重复或存在未冻结 case")
        if len({e.gate for e in self.evidence}) != len(self.evidence) or any(
            e.candidate_sha256 != self.candidate_sha256 for e in self.evidence
        ):
            raise ValueError("门证据重复或混合不同候选")
        docs = {
            d.doc_id
            for d in self.gold.dataset.documents
            if d.split == "holdout" and "report_holdout" in d.roles
        }
        if len({d for d, _ in self.holdout_reports}) != len(self.holdout_reports) or any(
            d not in docs for d, _ in self.holdout_reports
        ):
            raise ValueError("完整报告重复或不属于未见留出集")
        return self


class EvaluationResult(FrozenContract):
    candidate_sha256: Sha256
    input_sha256: Sha256
    status: Literal["pass", "fail", "blocked"]
    rules: tuple[RuleScore, ...]
    macro_precision: FinancialDecimal
    macro_recall: FinancialDecimal
    macro_f1: FinancialDecimal
    blockers: tuple[Name, ...]
    failures: tuple[Name, ...]


def ratio(numerator: int, denominator: int) -> Decimal:
    return Decimal(numerator) / denominator if denominator else Decimal(0)


def evaluate_quality(inputs: EvaluationInput) -> EvaluationResult:
    predictions = {p.case_id: p for p in inputs.predictions}
    scores = []
    blockers = list(inputs.gold.dataset.readiness_gaps())
    failures = []
    for code in RULES:
        gold = [c for c in inputs.gold.rules if c.rule_code == code and c.kind == "real_financial"]
        tp = fp = fn = tn = unassessed = missing = 0
        positive = sum(c.triggered for c in gold)
        negative = len(gold) - positive
        for case in gold:
            prediction = predictions.get(case.case_id)
            outcome = prediction.outcome if prediction else "missing"
            missing += outcome == "missing"
            unassessed += outcome in ("unassessed", "technical_failure")
            tp += case.triggered and outcome == "triggered"
            fn += case.triggered and outcome != "triggered"
            fp += not case.triggered and outcome == "triggered"
            tn += not case.triggered and outcome == "clear"
        p, r = ratio(tp, tp + fp), ratio(tp, tp + fn)
        f1 = 2 * p * r / (p + r) if p + r else Decimal(0)
        ready = positive >= 5 and negative >= 5 and not missing and not unassessed
        if not ready:
            blockers.append(
                f"{code}: gold +{positive}/5 -{negative}/5; "
                f"missing={missing}; unassessed={unassessed}"
            )
        elif f1 < Decimal("0.65"):
            failures.append(f"{code}: F1 below 0.65")
        scores.append(
            RuleScore(
                rule_code=code,
                positive_gold=positive,
                negative_gold=negative,
                tp=tp,
                fp=fp,
                fn=fn,
                tn=tn,
                unassessed=unassessed,
                missing=missing,
                precision=p,
                recall=r,
                f1=f1,
                ready=ready,
            )
        )
    mp = sum((s.precision for s in scores), Decimal(0)) / 12
    mr = sum((s.recall for s in scores), Decimal(0)) / 12
    mf = sum((s.f1 for s in scores), Decimal(0)) / 12
    if all(s.ready for s in scores) and (
        mp < Decimal("0.85") or mr < Decimal("0.75") or mf < Decimal("0.80")
    ):
        failures.append("macro precision/recall/F1 below frozen thresholds")
    if len(inputs.holdout_reports) < 10:
        blockers.append(f"published unseen reports {len(inputs.holdout_reports)}/10")
    proofs = {e.gate: e for e in inputs.evidence}
    for gate in (
        "determinism",
        "grounding",
        "citations",
        "hypotheses",
        "repairs",
        "persistence",
        "performance",
        "online_development",
    ):
        proof = proofs.get(gate)
        if proof is None or proof.status in ("not_run", "blocked"):
            blockers.append(f"{gate}: no passing raw evidence for this candidate")
        elif proof.status == "fail":
            failures.append(f"{gate}: {proof.detail}")
        elif not sufficient_proof(proof):
            blockers.append(f"{gate}: raw proof summary lacks required denominators/checks")
    return EvaluationResult(
        candidate_sha256=inputs.candidate_sha256,
        input_sha256=inputs.sha256,
        status="fail" if failures else "blocked" if blockers else "pass",
        rules=tuple(scores),
        macro_precision=mp,
        macro_recall=mr,
        macro_f1=mf,
        blockers=tuple(blockers),
        failures=tuple(failures),
    )


def sufficient_proof(proof: GateEvidence) -> bool:
    m = proof.metrics
    if any(type(v) is not int or v < 0 for v in m.values()):
        return False

    def at_least(key: str, minimum: int) -> bool:
        return key in m and m[key] >= minimum

    def zero(*keys: str) -> bool:
        return all(k in m and m[k] == 0 for k in keys)

    if proof.gate == "determinism":
        return (
            at_least("cases", 120)
            and m.get("exact") == m["cases"]
            and m.get("identical_replays") == m["cases"]
        )
    if proof.gate == "grounding":
        return (
            at_least("financial_occurrences", 1)
            and m.get("bound_occurrences") == m["financial_occurrences"]
            and zero("unverified_major_assertions")
        )
    if proof.gate == "citations":
        return (
            at_least("unique_conclusion_source_pairs", 100)
            and at_least("holdout_reports_covered", 10)
            and m.get("correct", 0) <= m["unique_conclusion_source_pairs"]
            and m.get("correct", 0) * 100 >= 95 * m["unique_conclusion_source_pairs"]
            and m.get("major_findings_covered") == m.get("major_findings")
            and "major_findings" in m
            and {"location_review", "semantic_support_review", "all_actual_source_strata"}
            <= set(proof.checks)
        )
    if proof.gate == "hypotheses":
        return (
            at_least("confirmed_gold", 10)
            and at_least("rejected_gold", 10)
            and zero("incorrect", "missing_revision_evidence")
        )
    if proof.gate == "repairs":
        return (
            at_least("injected_cases", 10)
            and m.get("within_budget") == m["injected_cases"]
            and zero("completed_action_reruns", "goal_drift")
        )
    if proof.gate == "persistence":
        return {
            "before_commit",
            "after_commit_response_loss",
            "s7_binding",
            "publication",
            "cancel",
            "stale_owner",
            "create_race",
            "unknown_no_resend",
            "independent_process",
            "cleanup",
        } <= set(proof.checks) and zero(
            "duplicate_results", "orphan_references", "stale_writes", "unknown_resends"
        )
    if proof.gate == "performance":
        return (
            at_least("samples", 10)
            and {
                "p50",
                "p95",
                "peak_memory",
                "actual_tokens",
                "actual_sends",
                "actual_cost",
                "fixed_environment",
            }
            <= set(proof.checks)
            and m.get("unexplained_regression_basis_points", 2001) <= 2000
        )
    return (
        at_least("completed_development_reports", 3)
        and zero("unaccounted_sends", "unresolved_unknown")
        and {
            "supplier_bound",
            "actual_receipts",
            "price_basis",
            "independent_support_qualification",
        }
        <= set(proof.checks)
    )
