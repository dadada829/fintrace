"""命题的追加修订、支持/反证与冻结补证历史；缺证据不能充反证。"""

from __future__ import annotations

from typing import Literal
from uuid import uuid5

from app.diligence.contracts import (
    Citation,
    EvidenceLink,
    FrozenContract,
    Hypothesis,
    HypothesisStatus,
    Name,
    Sha256,
)
from app.diligence.inputs import DiligenceInputs, PropositionEvidence
from app.grounding.text import verify_text_numbers
from app.runs.canonical import canonical_args_sha256


class HypothesisRevision(FrozenContract):
    hypothesis: Hypothesis
    actor: Name
    evaluation_version: Literal["p5-proposition-v1"] = "p5-proposition-v1"


def proposition_sha(hypothesis: Hypothesis) -> str:
    return canonical_args_sha256(
        {
            "id": str(hypothesis.hypothesis_id),
            "kind": hypothesis.kind,
            "statement": hypothesis.statement,
        }
    )


def revise_hypothesis(
    previous: Hypothesis,
    evidence: tuple[EvidenceLink, ...],
    *,
    actor: str,
    corrective: bool = False,
) -> HypothesisRevision:
    """终态更正必须明确声明，所有修订保留前序 hash；冲突保持低置信度。"""
    if (
        previous.status in (HypothesisStatus.CONFIRMED, HypothesisStatus.REJECTED)
        and not corrective
    ):
        raise ValueError("终态只能通过显式后继更正修订改变")
    if len({e.evidence_id for e in evidence}) != len(evidence):
        raise ValueError("证据身份重复")
    supports = any(e.polarity == "supports" for e in evidence)
    refutes = any(e.polarity == "refutes" for e in evidence)
    if supports and not refutes:
        status, reason = HypothesisStatus.CONFIRMED, "存在针对本命题的合格支持且无合格反证"
    elif refutes and not supports:
        status, reason = HypothesisStatus.REJECTED, "存在针对本命题的明确反证且无相冲突的支持"
    else:
        status, reason = (
            HypothesisStatus.LOW_CONFIDENCE,
            "支持与反证冲突" if supports else "没有足够合格证据；不是反证",
        )
    data = previous.model_dump(mode="python") | {
        "revision": previous.revision + 1,
        "predecessor_sha256": previous.sha256,
        "status": status,
        "reason": reason,
        "evidence": evidence,
    }
    return HypothesisRevision(hypothesis=Hypothesis.model_validate(data), actor=actor)


def admitted_links(
    hypothesis: Hypothesis,
    candidates: tuple[PropositionEvidence, ...],
    inputs: DiligenceInputs,
) -> tuple[tuple[EvidenceLink, ...], tuple[Citation, ...]]:
    links, citations = [], []
    for evidence in candidates:
        if (
            evidence.hypothesis_id != hypothesis.hypothesis_id
            or evidence.proposition_sha256 != proposition_sha(hypothesis)
            or not inputs.admits(evidence.receipt)
        ):
            continue
        try:
            verify_text_numbers(evidence.source, inputs)
        except ValueError:
            continue  # 不合格来源明确保留在输入包；不会进入支持/反证集合。
        citation_id = uuid5(hypothesis.hypothesis_id, evidence.sha256 + ":citation")
        citations.append(
            Citation(
                citation_id=citation_id,
                source=evidence.source,
                claim_ids=(),
                supports="仅支持核验记录中绑定的命题",
            )
        )
        links.append(
            EvidenceLink(
                evidence_id=uuid5(hypothesis.hypothesis_id, evidence.sha256),
                hypothesis_id=hypothesis.hypothesis_id,
                polarity=evidence.polarity,
                source_id=evidence.source.chunk_id,
                source_sha256=evidence.source.raw_sha256,
                source_kind="narrative",
                citation_ids=(citation_id,),
                judgment="合格核验记录对该命题的支持或反证，详见冻结核验材料",
                judge_id=evidence.receipt.actor,
                qualification_sha256=evidence.receipt.sha256,
            )
        )
    return tuple(links), tuple(citations)


class EvidenceBundleRevision(FrozenContract):
    input_sha256: Sha256
    revision: int
    parent_sha256: Sha256 | None
    history: tuple[HypothesisRevision, ...]
    citations: tuple[Citation, ...]
    gaps: tuple[Name, ...]
    failures: tuple[Name, ...]


def repair_available(inputs: DiligenceInputs, current: EvidenceBundleRevision) -> bool:
    """A suffix repair needs new admitted proposition evidence; repeated gaps are not progress."""
    revision = current.revision + 1
    if not current.gaps or revision >= len(inputs.evidence_revisions):
        return False
    if inputs.evidence_revisions[revision].retrieval_requests:
        return True  # Novel frozen queries only; identical requests are rejected at preparation.
    latest = {r.hypothesis.hypothesis_id: r.hypothesis for r in current.history}
    for hypothesis in latest.values():
        links, _ = admitted_links(hypothesis, inputs.evidence_revisions[revision].evidence, inputs)
        existing = {e.evidence_id for e in hypothesis.evidence}
        terminal = hypothesis.status in (HypothesisStatus.CONFIRMED, HypothesisStatus.REJECTED)
        corrective = bool(
            admitted_links(
                hypothesis,
                tuple(e for e in inputs.evidence_revisions[revision].evidence if e.corrective),
                inputs,
            )[0]
        )
        if (not terminal or corrective) and any(e.evidence_id not in existing for e in links):
            return True
    return False


def apply_evidence_revision(
    inputs: DiligenceInputs,
    hypotheses: tuple[Hypothesis, ...],
    revision: int,
    previous: EvidenceBundleRevision | None = None,
) -> EvidenceBundleRevision:
    if not 0 <= revision < len(inputs.evidence_revisions):
        raise ValueError("请求了未冻结的证据修订")
    if (previous is None) != (revision == 0) or (
        previous is not None and previous.revision + 1 != revision
    ):
        raise ValueError("证据修订链不连续")
    history = (
        list(previous.history)
        if previous
        else [HypothesisRevision(hypothesis=h, actor="p5-rule-screen-v2") for h in hypotheses]
    )
    citations = list(previous.citations) if previous else []
    latest = {r.hypothesis.hypothesis_id: r.hypothesis for r in history}
    gaps = []
    for original in hypotheses:
        current = latest.get(original.hypothesis_id, original)
        corrective = bool(
            admitted_links(
                current,
                tuple(e for e in inputs.evidence_revisions[revision].evidence if e.corrective),
                inputs,
            )[0]
        )
        if (
            current.status in (HypothesisStatus.CONFIRMED, HypothesisStatus.REJECTED)
            and not corrective
        ):
            continue
        links, added = admitted_links(current, inputs.evidence_revisions[revision].evidence, inputs)
        all_links = {e.evidence_id: e for e in (*current.evidence, *links)}
        updated = revise_hypothesis(
            current,
            tuple(sorted(all_links.values(), key=lambda e: str(e.evidence_id))),
            actor="p5-evidence-evaluator-v1",
            corrective=corrective,
        )
        history.append(updated)
        citations.extend(added)
        if updated.hypothesis.status == HypothesisStatus.LOW_CONFIDENCE:
            gaps.append(f"hypothesis:{original.hypothesis_id}:qualified_support_or_refutation")
    unique_citations = {c.citation_id: c for c in citations}
    return EvidenceBundleRevision(
        input_sha256=inputs.sha256,
        revision=revision,
        parent_sha256=previous.sha256 if previous else None,
        history=tuple(history),
        citations=tuple(sorted(unique_citations.values(), key=lambda c: str(c.citation_id))),
        gaps=tuple(sorted(gaps)),
        failures=(*previous.failures, *inputs.evidence_revisions[revision].failures)
        if previous
        else inputs.evidence_revisions[revision].failures,
    )
