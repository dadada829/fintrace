"""Immutable business content. All worker writes run inside the P4 fenced transaction."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast
from uuid import UUID, uuid5

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.diligence import (
    DiligenceArtifact,
    DiligenceCitation,
    DiligenceEvidence,
    DiligenceEvidenceCitation,
    DiligenceFinding,
    DiligenceFindingCitation,
    DiligenceHypothesis,
    DiligenceInput,
    DiligencePublication,
)
from app.db.models.runs import Run, RunStatus
from app.db.models.workflow import RunWorkflow
from app.diligence.analysis import DiligenceAnalysis
from app.diligence.inputs import DiligenceInputs
from app.errors import NotFoundError, RunStateConflictError
from app.runs.canonical import canonical_args_sha256, canonical_json

if TYPE_CHECKING:
    from app.diligence.cost_sources import CostSourceContext
    from app.diligence.profile_sources import ProfileSourceContext
    from app.diligence.receivables_source import ReceivableSourceContext


def content(payload: dict[str, Any]) -> dict[str, Any]:
    raw = canonical_json(payload).encode()
    if len(raw) > 1048576:
        raise ValueError("P5 content exceeds the frozen storage bound")
    return {"payload": payload, "sha256": canonical_args_sha256(payload), "byte_size": len(raw)}


def checked(row: Any) -> dict[str, Any]:
    if row is None:
        raise RunStateConflictError("缺少已冻结的尽调产物")
    expected = content(row.payload)
    if row.sha256 != expected["sha256"] or row.byte_size != expected["byte_size"]:
        raise RunStateConflictError("尽调产物内容/hash/字节数不一致")
    return cast(dict[str, Any], row.payload)


async def register_inputs(
    session: AsyncSession,
    inputs: DiligenceInputs,
    *,
    prepared_by: str,
    receivable_sources: ReceivableSourceContext | None = None,
    profile_sources: ProfileSourceContext | None = None,
    cost_sources: CostSourceContext | None = None,
) -> str:
    if not prepared_by.strip():
        raise ValueError("准备者身份不能为空")
    if inputs.policy.r04_cost_basis is not None:
        if cost_sources is None:
            raise ValueError("新成本政策登记必须提供实际受限成本来源核验上下文")
        from app.diligence.cost_sources import verify_cost_sources

        await verify_cost_sources(inputs, cost_sources)
    if inputs.schema_version == "p5-diligence-inputs-v3":
        if profile_sources is None:
            raise ValueError("v3登记必须提供实际画像来源核验上下文")
        from app.diligence.profile_sources import verify_profile_sources

        await verify_profile_sources(inputs, profile_sources)
    if inputs.policy.receivable_basis is not None:
        if receivable_sources is None:
            raise ValueError("新客户政策登记必须回查实际受限来源")
        from app.diligence.receivables_source import verify_receivable_sources

        await verify_receivable_sources(inputs, receivable_sources)
    await session.execute(
        insert(DiligenceInput)
        .values(**content(inputs.model_dump(mode="json")), prepared_by=prepared_by)
        .on_conflict_do_nothing(index_elements=[DiligenceInput.sha256])
    )
    loaded = await load_inputs(session, inputs.sha256)
    if loaded != inputs:
        raise RunStateConflictError("冻结输入身份冲突")
    return inputs.sha256


async def load_inputs(session: AsyncSession, sha: str) -> DiligenceInputs:
    row = await session.get(DiligenceInput, sha)
    if row is None:
        raise NotFoundError("未登记的尽调输入包")
    result = DiligenceInputs.model_validate(checked(row))
    if result.sha256 != sha:
        raise RunStateConflictError("输入包内容身份不一致")
    return result


async def artifact(session: AsyncSession, run_id: UUID, key: str) -> DiligenceArtifact:
    row = await session.scalar(
        select(DiligenceArtifact).where(
            DiligenceArtifact.run_id == run_id, DiligenceArtifact.business_key == key
        )
    )
    checked(row)
    if row is None:
        raise RunStateConflictError("缺少已冻结的尽调产物")
    return row


async def save_artifact(
    session: AsyncSession,
    run_id: UUID,
    key: str,
    payload: dict[str, Any],
    *,
    step_id: UUID | None = None,
) -> DiligenceArtifact:
    values = content(payload)
    aid = uuid5(run_id, key)
    row = await session.get(DiligenceArtifact, {"run_id": run_id, "artifact_id": aid})
    if row is not None:
        if checked(row) != payload or row.step_id != step_id:
            raise RunStateConflictError("不可变业务产物重写冲突")
        return row
    row = DiligenceArtifact(
        run_id=run_id,
        artifact_id=aid,
        business_key=key,
        kind=key.split("/")[0],
        step_id=step_id,
        **values,
    )
    session.add(row)
    await session.flush()
    return row


async def seal_evidence(session: AsyncSession, run: Run) -> None:
    rows = list(
        (
            await session.scalars(
                select(DiligenceArtifact)
                .where(
                    DiligenceArtifact.run_id == run.run_id,
                    DiligenceArtifact.business_key.like("evidence/%"),
                )
                .order_by(DiligenceArtifact.business_key)
            )
        ).all()
    )
    if not rows:
        raise RunStateConflictError("最终证据不能为空")
    for row in rows:
        checked(row)
    payload = {
        "input_sha256": run.execution_config["diligence_input_sha256"],
        "revisions": [{"artifact_id": str(r.artifact_id), "sha256": r.sha256} for r in rows],
        "evidence": rows[-1].payload["evidence"],
    }
    await save_artifact(session, run.run_id, "final-evidence", payload)


async def _insert_immutable(
    session: AsyncSession, model: Any, keys: dict[str, Any], payload: dict[str, Any], **extra: Any
) -> None:
    row = await session.get(model, keys)
    if row is None:
        session.add(model(**keys, **extra, **content(payload)))
    elif checked(row) != payload:
        raise RunStateConflictError("不可变领域记录内容冲突")


async def persist_report(session: AsyncSession, run_id: UUID, report: DiligenceAnalysis) -> None:
    # Citation source identity is immutable; claim membership lives in each immutable report.
    for citation in report.citations:
        payload = citation.model_dump(mode="json", exclude={"claim_ids"})
        await _insert_immutable(
            session,
            DiligenceCitation,
            {"run_id": run_id, "citation_id": citation.citation_id},
            payload,
        )
    await session.flush()
    for record in report.hypothesis_history:
        h = record.hypothesis
        await _insert_immutable(
            session,
            DiligenceHypothesis,
            {"run_id": run_id, "hypothesis_id": h.hypothesis_id, "revision": h.revision},
            record.model_dump(mode="json"),
            parent_revision=h.revision - 1 if h.revision > 1 else None,
        )
        await session.flush()
        for evidence in h.evidence:
            await _insert_immutable(
                session,
                DiligenceEvidence,
                {
                    "run_id": run_id,
                    "hypothesis_id": h.hypothesis_id,
                    "revision": h.revision,
                    "evidence_id": evidence.evidence_id,
                },
                evidence.model_dump(mode="json"),
            )
            await session.flush()
            for cid in evidence.citation_ids:
                await session.execute(
                    insert(DiligenceEvidenceCitation)
                    .values(
                        run_id=run_id,
                        hypothesis_id=h.hypothesis_id,
                        revision=h.revision,
                        evidence_id=evidence.evidence_id,
                        citation_id=cid,
                    )
                    .on_conflict_do_nothing()
                )
    for finding in report.findings:
        h = next(h for h in report.hypotheses if h.hypothesis_id == finding.hypothesis_id)
        await _insert_immutable(
            session,
            DiligenceFinding,
            {"run_id": run_id, "finding_id": finding.finding_id},
            finding.model_dump(mode="json"),
            hypothesis_id=h.hypothesis_id,
            hypothesis_revision=h.revision,
        )
        await session.flush()
        for cid in finding.citation_ids:
            await session.execute(
                insert(DiligenceFindingCitation)
                .values(run_id=run_id, finding_id=finding.finding_id, citation_id=cid)
                .on_conflict_do_nothing()
            )


async def publish_locked(session: AsyncSession, run: Run, wf: RunWorkflow) -> dict[str, Any]:
    from app.runs.repository import append_event
    from app.workflow.domain import Phase

    row = await artifact(session, run.run_id, "report/0")
    verification = await artifact(session, run.run_id, "verified-report")
    if verification.payload["artifact_sha256"] != row.sha256:
        raise RunStateConflictError("报告尚未通过冻结版本核验")
    wf.phase, run.status = Phase.DONE, RunStatus.SUCCEEDED
    append_event(
        session,
        run,
        "diligence_report_published",
        {"artifact_id": str(row.artifact_id), "sha256": row.sha256},
    )
    await session.flush()
    publication = DiligencePublication(
        run_id=run.run_id,
        artifact_id=row.artifact_id,
        sha256=row.sha256,
        event_id=run.event_seq,
    )
    session.add(publication)
    # 先落 publication 行，满足 report_authorities 的同事务外键；随后在同一事务
    # 内登记发布身份并授予创建者 read。任一步失败都回滚发布，不留授权缺口。
    await session.flush()
    from app.diligence.report_access import ensure_publication_access

    await ensure_publication_access(
        session,
        run,
        artifact_id=row.artifact_id,
        published_sha256=row.sha256,
    )
    return {
        "completed": True,
        "report_status": row.payload["report"]["status"],
        "artifact_id": str(row.artifact_id),
        "sha256": row.sha256,
        "input_sha256": run.execution_config["diligence_input_sha256"],
    }


async def published_report(session: AsyncSession, run_id: UUID) -> dict[str, Any]:
    # One query observes the publication and terminal status from the same committed version.
    row = (
        await session.execute(
            select(DiligenceArtifact)
            .join(
                DiligencePublication,
                (DiligencePublication.run_id == DiligenceArtifact.run_id)
                & (DiligencePublication.artifact_id == DiligenceArtifact.artifact_id)
                & (DiligencePublication.sha256 == DiligenceArtifact.sha256),
            )
            .join(Run, Run.run_id == DiligenceArtifact.run_id)
            .where(Run.run_id == run_id, Run.status == RunStatus.SUCCEEDED)
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("该 run 尚无已发布的最终报告")
    return {"artifact_id": str(row.artifact_id), "sha256": row.sha256, **checked(row)}
