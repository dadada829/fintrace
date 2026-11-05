"""P5 local actions use the P4 executor/lease/commit boundary, without supplier receipts."""

from __future__ import annotations

import asyncio
import hashlib
from decimal import Decimal, localcontext
from typing import Any
from uuid import uuid5

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.diligence import DiligenceBinding
from app.db.models.runs import BudgetDimension, Run, RunStep, StepStatus
from app.db.models.workflow import RunWorkflow
from app.diligence import store
from app.diligence.analysis import (
    BusinessDraft,
    DiligenceAnalysis,
    assemble_report,
    prepare_draft,
    render_diligence,
    verify_diligence,
)
from app.diligence.evidence import EvidenceBundleRevision, apply_evidence_revision, repair_available
from app.diligence.inputs import DiligenceInputs
from app.diligence.peers import PeerComparison, compare_peers
from app.diligence.plan import OPERATION, STAGES, VERSION
from app.diligence.report_writing import ReportWriterSettings, write_reader
from app.rules.engine import RuleResult, evaluate_rules
from app.rules.equations import decimal_context
from app.runs import repository
from app.runs.actions import ActionOutcome
from app.runs.canonical import verify_canonical_args
from app.runs.crash_hook import crash
from app.runs.fake_provider import FakeProvider
from app.runs.usage import receipt_json


def compute(
    inputs: DiligenceInputs, stage: str, revision: int, prior: dict[str, Any], cancelled: Any
) -> dict[str, Any]:
    if cancelled():
        raise asyncio.CancelledError()
    if stage == "sources":
        return {
            "input_sha256": inputs.sha256,
            "documents": [
                d.model_dump(mode="json")
                for s in (inputs.target, *(p.snapshot for p in inputs.peers))
                for d in s.snapshot.analysis.documents
            ],
        }
    if stage == "facts":
        return {
            "snapshot_sha256": inputs.target.snapshot_sha256,
            "fact_ids": [str(f) for f in sorted(inputs.facts(), key=str)],
            "gaps": [g.model_dump(mode="json") for g in inputs.target.snapshot.gaps],
        }
    if stage == "equations":
        return {
            "rules": [
                r.model_dump(mode="json")
                for r in evaluate_rules(
                    inputs, cancelled=cancelled, codes=tuple(f"R{i:02}" for i in range(1, 6))
                )
            ]
        }
    if stage == "peers":
        with localcontext(decimal_context(inputs.policy.equations.decimal)):
            return {
                "comparisons": [
                    compare_peers(inputs, p).model_dump(mode="json")
                    for p in inputs.target.snapshot.analysis.periods
                    if p.kind == "duration"
                ]
            }
    if stage == "screen":
        rules = tuple(RuleResult.model_validate(r) for r in prior["equations"]["rules"])
        rules += evaluate_rules(
            inputs,
            cancelled=cancelled,
            codes=tuple(f"R{i:02}" for i in range(6, 14 if inputs.interest_expense_review else 13)),
            peer_cache={
                p.period.sha256: p
                for p in (PeerComparison.model_validate(v) for v in prior["peers"]["comparisons"])
            },
        )
        return {"draft": prepare_draft(inputs, rules).model_dump(mode="json")}
    if stage == "evidence":
        draft = BusinessDraft.model_validate(prior["screen"]["draft"])
        previous = (
            EvidenceBundleRevision.model_validate(prior["previous"]["evidence"])
            if revision
            else None
        )
        evidence = apply_evidence_revision(inputs, draft.hypotheses, revision, previous)
        return {
            "evidence": evidence.model_dump(mode="json"),
            "repair_needed": repair_available(inputs, evidence),
        }
    if stage == "rank":
        draft = BusinessDraft.model_validate(prior["screen"]["draft"])
        evidence = EvidenceBundleRevision.model_validate(prior["seal"]["evidence"])
        return {
            "report": assemble_report(inputs, draft, evidence).model_dump(mode="json"),
            "seal_sha256": prior["seal_sha256"],
        }
    if stage == "report":
        report = DiligenceAnalysis.model_validate(prior["rank"]["report"])
        verify_diligence(report, inputs)
        rendered = render_diligence(report)
        return {
            "report": report.model_dump(mode="json"),
            "markdown": rendered.markdown,
            "grounding": rendered.model_dump(mode="json", exclude={"markdown"}),
            "seal_sha256": prior["rank"]["seal_sha256"],
        }
    raise ValueError("未注册的 P5 阶段")


class DiligenceAction:
    operation = OPERATION
    execution_fingerprint = VERSION
    safe_replay = True
    risk_level = "L1"

    def __init__(
        self,
        api_key: str | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._transport = transport

    def estimate_worst_case(self, canonical_args: dict[str, Any]) -> dict[BudgetDimension, Decimal]:
        return {}  # No supplier call or receipt; local-replan ledger is handled by P4.

    async def execute(
        self,
        *,
        canonical_args: dict[str, Any],
        fingerprint: str,
        provider: FakeProvider,
        inject: dict[str, Any] | None = None,
    ) -> ActionOutcome:
        raise RuntimeError("P5 requires the fenced local execution path")

    async def execute_step(
        self,
        factory: repository.Factory,
        run: Run,
        step: RunStep,
        *,
        worker_instance: str,
        fencing_token: int,
        lease_uncertain: asyncio.Event,
    ) -> None:
        args = step.canonical_args
        verify_canonical_args(
            args, step.canonical_args_sha256, canonicalization_version=step.canonicalization_version
        )
        if (
            set(args) != {"version", "input_sha256", "stage", "revision"}
            or args["version"] != VERSION
            or args["stage"] not in STAGES
            or type(args["revision"]) is not int
            or not 0 <= args["revision"] <= 2
            or (args["stage"] != "evidence" and args["revision"] != 0)
            or run.execution_config.get("diligence_input_sha256") != args["input_sha256"]
        ):
            raise ValueError("尽调动作不符合冻结范围或版本")
        stage, revision = args["stage"], args["revision"]
        owner: repository.LeaseOwner = {
            "worker_instance": worker_instance,
            "fencing_token": fencing_token,
        }
        prior: dict[str, Any] = {}
        async with factory() as session:
            locked = await repository.lock_run(session, run.run_id, **owner)
            repository._reject_cancel_and_failure(locked)
            inputs = await store.load_inputs(session, args["input_sha256"])
            await session.execute(
                text("SELECT set_config('statement_timeout', :ms, true)"),
                {"ms": str(inputs.resources.sql_timeout_ms)},
            )
            wf = await session.get(RunWorkflow, run.run_id, with_for_update=True)
            if wf is None:
                raise ValueError("缺少工作流进度")
            version = wf.version
            required = {
                "screen": ("equations", "peers"),
                "evidence": ("screen",),
                "rank": ("screen",),
                "report": ("rank",),
            }.get(stage, ())
            for key in required:
                prior[key] = (await store.artifact(session, run.run_id, key + "/0")).payload
            if revision:
                prior["previous"] = (
                    await store.artifact(session, run.run_id, f"evidence/{revision - 1}")
                ).payload
            if stage == "evidence":
                draft = BusinessDraft.model_validate(prior["screen"]["draft"])
                hypothesis_ids = {h.hypothesis_id for h in draft.hypotheses}
                retrieved = []
                size = 0
                for index, query in enumerate(
                    inputs.evidence_revisions[revision].retrieval_requests
                ):
                    if query.hypothesis_id not in hypothesis_ids:
                        raise ValueError("检索要求未绑定当前已登记命题")
                    sid = uuid5(uuid5(run.run_id, f"p5/evidence/{revision}"), f"retrieve/{index}")
                    result = await session.get(RunStep, sid)
                    if (
                        result is None
                        or result.run_id != run.run_id
                        or result.status != StepStatus.SUCCEEDED
                        or result.result is None
                    ):
                        raise ValueError("缺少已确认的前置检索结果")
                    raw = receipt_json(result.result).encode()
                    size += len(raw)
                    retrieved.append(
                        {
                            "step_id": str(sid),
                            "sha256": hashlib.sha256(raw).hexdigest(),
                            "requirement_sha256": query.sha256,
                            "qualification": "candidate_only",
                        }
                    )
                inputs.resources.check("text_bytes", size)
                prior["retrieval_results"] = retrieved
            if stage == "rank":
                seal = await store.artifact(session, run.run_id, "final-evidence")
                binding = await session.get(DiligenceBinding, (run.run_id, step.step_id))
                if binding is None:
                    session.add(
                        DiligenceBinding(
                            run_id=run.run_id,
                            step_id=step.step_id,
                            artifact_id=seal.artifact_id,
                            sha256=seal.sha256,
                        )
                    )
                elif (binding.artifact_id, binding.sha256) != (seal.artifact_id, seal.sha256):
                    raise ValueError("S7 已固定不同的证据版本")
                prior["seal"], prior["seal_sha256"] = seal.payload, seal.sha256
            await session.commit()
        if stage == "rank":
            crash("P5_business_binding_committed", run_id=str(run.run_id), stage=stage)
        if step.status == StepStatus.PENDING:
            await repository.start_step(factory, run.run_id, step.step_id, **owner)
        stop = asyncio.Event()
        try:
            async with asyncio.timeout(inputs.resources.compute_timeout_ms / 1000):
                payload = await asyncio.to_thread(
                    compute,
                    inputs,
                    stage,
                    revision,
                    prior,
                    lambda: stop.is_set() or lease_uncertain.is_set(),
                )
                if stage == "evidence":
                    payload["retrieval_results"] = prior["retrieval_results"]
            if stage == "report":
                writer = run.execution_config.get("p7_report_writer")
                if writer:
                    if not self._api_key:
                        raise ValueError("报告成文已配置模型，但服务端缺少模型密钥")
                    settings = ReportWriterSettings.model_validate(writer)
                    report = DiligenceAnalysis.model_validate(payload["report"])
                    reader = await write_reader(
                        factory=factory,
                        run=run,
                        step=step,
                        inputs=inputs,
                        report=report,
                        settings=settings,
                        api_key=self._api_key,
                        worker_instance=worker_instance,
                        fencing_token=fencing_token,
                        lease_uncertain=lease_uncertain,
                        transport=self._transport,
                    )
                    payload["reader"] = reader.model_dump(mode="json")
        except BaseException:
            stop.set()
            raise

        async def write(session: AsyncSession, locked: Run, current: RunStep) -> dict[str, Any]:
            await session.execute(
                text("SELECT set_config('statement_timeout', :ms, true)"),
                {"ms": str(inputs.resources.sql_timeout_ms)},
            )
            wf = await session.get(RunWorkflow, run.run_id, with_for_update=True)
            if (
                wf is None
                or wf.version != version
                or current.canonical_args != args
                or locked.execution_config.get("diligence_input_sha256") != inputs.sha256
            ):
                raise ValueError("提交时尽调输入或工作流版本已改变")
            if stage == "report":
                await store.persist_report(
                    session, run.run_id, DiligenceAnalysis.model_validate(payload["report"])
                )
            row = await store.save_artifact(
                session, run.run_id, f"{stage}/{revision}", payload, step_id=step.step_id
            )
            if stage == "evidence":
                draft = BusinessDraft.model_validate(prior["screen"]["draft"])
                evidence = EvidenceBundleRevision.model_validate(payload["evidence"])
                await store.persist_report(
                    session, run.run_id, assemble_report(inputs, draft, evidence)
                )
            if stage == "report":
                verification: dict[str, Any] = {"artifact_sha256": row.sha256}
                if locked.execution_config.get("p7_report_writer"):
                    verification["reader_required"] = True
                await store.save_artifact(
                    session,
                    run.run_id,
                    "verified-report",
                    verification,
                    step_id=step.step_id,
                )
            repository.append_event(
                session,
                locked,
                "diligence_artifact_saved",
                {"artifact_id": str(row.artifact_id), "sha256": row.sha256, "stage": stage},
            )
            await session.flush()
            crash("P5_business_before_commit", run_id=str(run.run_id), stage=stage)
            return {
                "artifact_id": str(row.artifact_id),
                "sha256": row.sha256,
                "stage": stage,
                "repair_needed": payload.get("repair_needed", False),
            }

        await repository.commit_local_step(
            factory,
            run.run_id,
            step.step_id,
            **owner,
            write_result=write,
            allow_metered=bool(payload.get("reader")),
        )
        crash("P5_business_after_commit", run_id=str(run.run_id), stage=stage)
