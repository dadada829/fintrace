"""可恢复的材料准备编排；外部派发各自受默认关闭的阶段开关控制。"""

from __future__ import annotations

import asyncio
from contextlib import suppress
from datetime import datetime
from uuid import UUID, uuid5

from sqlalchemy import func, select, text

from app.acquisition import repository as acquisition_repo
from app.acquisition.contracts import (
    AcquisitionIntent,
    AcquisitionRequest,
    DiscoveryResult,
    IssuerKey,
    eligible_candidates,
)
from app.acquisition.runtime import AcquisitionRuntime
from app.api.product_access import AccessRegistry, allowed_documents
from app.db.models.acquisition import AcquisitionJob, ReportDocumentBinding
from app.db.models.diligence import DiligenceInputGrant
from app.db.models.fact_jobs import EntityIdentifier, FactProductionJob
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob
from app.db.models.preparation import Preparation, PreparationLaunch
from app.diligence import store
from app.diligence.contracts import SnapshotArtifact
from app.diligence.inputs import DiligenceInputs
from app.diligence.snapshot import read_snapshot
from app.errors import ForbiddenError, NotFoundError, RunStateConflictError, UnauthorizedError
from app.gating.identity import Permission, Principal, load_current_principal
from app.gating.run_access import load_run_for_view
from app.observability.logging import get_logger
from app.preparation import repository as repo
from app.preparation.catalog import FileRef, Material, MaterialCatalog
from app.preparation.handoff import (
    HandoffPayload,
    public_key_fingerprint,
    read_manifest,
)
from app.preparation.mode import MODE, coverage
from app.runs.canonical import canonical_args_sha256
from app.runs.isolation import verify_environment

_logger = get_logger("fintrace.preparation")


class InvalidHandoffError(RunStateConflictError):
    """A signed handoff changed or stopped matching after publication."""


def gap(code: str, action: str, *, responsibility: str = "operator", **extra) -> dict:
    return {
        "code": code,
        "blocking": True,
        "next_action": action,
        "responsibility": responsibility,
        **extra,
    }


class PreparationRuntime:
    @staticmethod
    def acquisition_request_id(preparation_id: UUID) -> UUID:
        return uuid5(preparation_id, "adr0074/acquisition")

    def __init__(
        self,
        factory,
        product_factory,
        *,
        catalog: MaterialCatalog,
        access_file,
        access_sha256: str,
        runs_config,
        config,
        handoff_path=None,
        handoff_public_key_b64: str | None = None,
        acquisition: AcquisitionRuntime | None = None,
        facts=None,
        ocr_enabled: bool = False,
    ):
        self.factory, self.product_factory = factory, product_factory
        self.catalog, self.access_file, self.access_sha256 = catalog, access_file, access_sha256
        self.runs_config, self.config = runs_config, config
        self.handoff_path = handoff_path
        self.handoff_public_key_b64 = handoff_public_key_b64
        self._dynamic_materials: dict[tuple[UUID, str], Material] = {}
        self.acquisition, self.facts = acquisition, facts
        self.ocr_enabled = ocr_enabled
        self._worker: asyncio.Task | None = None
        self._wake = asyncio.Event()

    async def identity(
        self, owner: str, *, product: str | None = None, documents: frozenset[UUID] = frozenset()
    ) -> tuple[Principal, str, set[UUID]]:
        async with self.factory() as session:
            principal = await load_current_principal(
                session, owner, required_permissions=(Permission.CREATE_RUN,)
            )
        registry = AccessRegistry.load(self.access_file, self.access_sha256)
        entries = [e for e in registry.entries if e.governance_principal_id == owner]
        if len(entries) != 1 or (product is not None and entries[0].principal != product):
            raise NotFoundError("准备身份映射缺失、歧义或已改变")
        visible = await allowed_documents(self.product_factory, entries[0])
        if not documents <= visible:
            raise NotFoundError("准备任务不存在或来源已不可见")
        return principal, entries[0].principal, visible

    def acquisition_entry(self, owner: str):
        registry = AccessRegistry.load(self.access_file, self.access_sha256)
        entries = [e for e in registry.entries if e.governance_principal_id == owner]
        if len(entries) != 1 or not entries[0].acquire:
            raise ForbiddenError("当前产品身份未获准发起年报获取")
        return entries[0]

    async def start_acquisition(self, task: Preparation) -> AcquisitionJob:
        runtime = self.acquisition
        if not self.config.automatic_acquisition_enabled or runtime is None:
            raise RunStateConflictError("准备自动获取未启用")
        entry = self.acquisition_entry(task.owner)
        if runtime.source is None or runtime.directory is None:
            raise RunStateConflictError("年报获取来源或发行人目录未装配")
        runtime.source.require_enabled()
        issuer_text = task.intent["issuer"]
        namespace, value = issuer_text.split(":", 1)
        if namespace not in {"cn-sse", "cn-szse", "cn-bse"}:
            raise RunStateConflictError("自动获取仅支持已登记的沪深北发行人")
        request_id = self.acquisition_request_id(task.preparation_id)
        request = AcquisitionRequest(
            request_id=request_id,
            issuer=IssuerKey(namespace=namespace, value=value),
            fiscal_year=task.intent["fiscal_year"],
            as_of=datetime.fromisoformat(task.frozen["as_of"]),
        )
        principal = await self.acquisition_principal(task.owner)
        return await runtime.create_request(
            creator=entry.principal,
            principal=principal,
            request=request,
            issuer=runtime.directory.resolve(request.issuer),
        )

    async def acquisition_principal(self, owner: str) -> Principal:
        async with self.factory() as session:
            return await load_current_principal(
                session, owner, required_permissions=(Permission.SUBMIT_INTENT,)
            )

    async def acquisition_job(self, owner: str, request_id: UUID) -> AcquisitionJob | None:
        entry = self.acquisition_entry(owner)
        async with self.factory() as session:
            return await session.scalar(
                select(AcquisitionJob).where(
                    AcquisitionJob.creator == entry.principal,
                    AcquisitionJob.request_id == request_id,
                )
            )

    def material(
        self,
        candidate_id: str,
        digest: str | None = None,
        *,
        preparation_id: UUID | None = None,
    ) -> Material:
        # 配置/原件/回执发生外部修改时停下，不沿用进程中的旧资格。
        FileRef(path=str(self.catalog.path), sha256=self.catalog.expected).read(
            self.catalog.path.parent
        )
        result = self.catalog.materials.get(candidate_id)
        is_catalog_material = result is not None
        if result is None and preparation_id is not None:
            result = self._dynamic_material(candidate_id, digest, preparation_id)
        if result is None or (is_catalog_material and not result.admitted):
            raise RunStateConflictError("冻结材料或模式资格已不可用")
        if digest and result.candidate.sha256 != digest:
            raise RunStateConflictError("冻结材料或模式资格已不可用")
        root = (
            self.handoff_path.parent
            if preparation_id is not None and candidate_id == f"handoff-{preparation_id}"
            else self.catalog.path.parent
        )
        result.candidate.inputs.read(root)
        for ref in result.candidate.sources.evidence:
            ref.read(root)
        if result.candidate.admission:
            result.candidate.admission.read(root)
        return result

    def _handoff(self, preparation_id: UUID) -> HandoffPayload | None:
        if self.handoff_path is None or self.handoff_public_key_b64 is None:
            return None
        entries = read_manifest(self.handoff_path, self.handoff_public_key_b64)
        matching = [e.payload for e in entries if e.payload.preparation_id == preparation_id]
        if len(matching) > 1:
            raise ValueError("同一准备任务存在重复或冲突的只读交接条目")
        return matching[0] if matching else None

    def _dynamic_material(
        self, candidate_id: str, digest: str | None, preparation_id: UUID
    ) -> Material | None:
        payload = self._handoff(preparation_id)
        if payload is None or candidate_id != f"handoff-{preparation_id}":
            return None
        if self.handoff_path is None:
            return None
        candidate = payload.candidate
        if digest is not None and candidate.sha256 != digest:
            return None
        key = (preparation_id, candidate.sha256)
        material = self._dynamic_materials.get(key)
        if material is None:
            material = self.catalog.materialize_candidate(candidate, self.handoff_path.parent)
            self._dynamic_materials[key] = material
        return material

    async def _validate_handoff(self, task: Preparation, value: dict) -> Material | None:
        payload = self._handoff(task.preparation_id)
        if payload is None:
            return None
        if self.handoff_path is None:
            raise ValueError("只读交接清单路径未配置")
        expected_key = public_key_fingerprint(self.handoff_public_key_b64)
        if task.frozen.get("handoff_public_key_sha256") != expected_key:
            raise ValueError("准备任务冻结的交接签名公钥与当前部署不匹配")
        acquisition_value = value.get("acquisition") or {}
        acquisition_id = UUID(acquisition_value["acquisition_id"])
        expected_request_id = self.acquisition_request_id(task.preparation_id)
        if (
            payload.preparation_id != task.preparation_id
            or payload.acquisition_id != acquisition_id
            or payload.acquisition_request_id != expected_request_id
            or payload.fact_job_id != UUID(value["fact_job_id"])
        ):
            raise ValueError("只读交接条目与准备、获取或事实任务不匹配")
        if payload.candidate.candidate_id != f"handoff-{task.preparation_id}":
            raise ValueError("交接候选身份不匹配准备任务")
        candidate = payload.candidate
        if (
            candidate.issuer != task.intent["issuer"]
            or candidate.fiscal_year != task.intent["fiscal_year"]
            or len(candidate.production_jobs) != 1
            or candidate.sources.snapshot_binding != payload.readonly_binding_fingerprint
        ):
            raise ValueError("交接候选与准备发行人、财年或只读绑定不匹配")
        if payload.doc_id not in candidate.production_jobs:
            raise ValueError("交接事实原件不属于候选快照")
        production = candidate.production_jobs[payload.doc_id]
        if (
            production.job_id != payload.fact_job_id
            or production.producer_version != payload.producer_version
            or production.producer_sha256 != payload.producer_sha256
        ):
            raise ValueError("交接候选事实生产身份不匹配")
        await self.identity(
            task.owner,
            product=task.product_principal,
            documents=frozenset({payload.doc_id}),
        )
        material = self._dynamic_material(
            f"handoff-{task.preparation_id}", candidate.sha256, task.preparation_id
        )
        if material is None:
            raise ValueError("交接材料不能按签名候选装配")
        documents = material.analysis.documents
        if len(documents) != 1:
            raise ValueError("M2 当前只接受绑定单份获取原件的候选")
        document = documents[0]
        if document.doc_id != payload.doc_id or document.file_sha256 != payload.file_sha256:
            raise ValueError("交接候选文档与已核验获取原件不匹配")
        if material.snapshot_source.binding.fingerprint != payload.readonly_binding_fingerprint:
            raise ValueError("交接候选只读环境绑定指纹不匹配")
        if (
            candidate.target_end
            not in {period.end for period in material.analysis.periods if period.kind == "duration"}
            or material.template.policy.information_cutoff
            > datetime.fromisoformat(task.frozen["as_of"]).date()
        ):
            raise ValueError("交接候选期间或冻结政策截止时间不匹配")

        async with self.factory() as session:
            acquisition = await acquisition_repo.get_acquisition(
                self.factory, acquisition_id, creator=task.product_principal
            )
            binding = await session.get(ReportDocumentBinding, acquisition.binding_id)
            ingest = await session.get(IngestJob, acquisition.ingest_job_id)
            fact_job = await session.get(FactProductionJob, payload.fact_job_id)
            doc = await session.get(Document, payload.doc_id)
            namespace, issuer_value = candidate.issuer.split(":", 1)
            issuer_binding = await session.get(EntityIdentifier, (namespace, issuer_value))
            if (
                acquisition.request_id != expected_request_id
                or acquisition.stage != "completed"
                or not acquisition.access_granted
                or binding is None
                or binding.status != "content_verified"
                or binding.doc_id != payload.doc_id
                or binding.file_sha256 != payload.file_sha256
                or ingest is None
                or ingest.doc_id != payload.doc_id
                or doc is None
                or doc.file_hash != payload.file_sha256
                or fact_job is None
                or fact_job.status != "succeeded"
                or fact_job.doc_id != payload.doc_id
                or fact_job.source_file_sha256 != payload.file_sha256
                or fact_job.producer_version != payload.producer_version
                or fact_job.producer_sha256 != payload.producer_sha256
                or fact_job.source_snapshot_sha256 != payload.source_snapshot_sha256
                or fact_job.entity_namespace != namespace
                or fact_job.entity_value != issuer_value
                or issuer_binding is None
                or issuer_binding.entity_id != fact_job.entity_id
                or fact_job.entity_id != material.analysis.entity_id
                or candidate.production_jobs[payload.doc_id].producer_sha256
                != fact_job.producer_sha256
            ):
                raise ValueError("获取授权、原件绑定或事实生产记录与交接清单不匹配")
        await self._check_sources(task, material)
        key = (task.preparation_id, candidate.sha256)
        self._dynamic_materials[key] = material
        return material

    @staticmethod
    def supplemental_inputs(
        material: Material, *, next_index: int, expected_sha256: str, active_count: int
    ) -> DiligenceInputs:
        """Activate one sequential, policy-qualified evidence revision from frozen inputs."""
        revisions = material.template.evidence_revisions
        if next_index != active_count or next_index >= len(revisions) or next_index > 2:
            raise RunStateConflictError("补证必须按冻结修订顺序提交")
        revision = revisions[next_index]
        digest = canonical_args_sha256(revision.model_dump(mode="json"))
        if (
            digest != expected_sha256
            or not revision.evidence
            or any(not material.template.admits(item.receipt) for item in revision.evidence)
        ):
            raise ValueError("补证未绑定已批准的冻结来源与审核回执")
        data = material.template.model_dump(mode="json")
        data["evidence_revisions"] = [
            item.model_dump(mode="json") for item in revisions[: next_index + 1]
        ]
        return DiligenceInputs.model_validate(data)

    async def options(self, owner: str) -> dict:
        principal, _, visible = await self.identity(owner)
        FileRef(path=str(self.catalog.path), sha256=self.catalog.expected).read(
            self.catalog.path.parent
        )
        choices = [
            m
            for m in self.catalog.materials.values()
            if m.admitted and m.visible_doc_ids <= visible
        ]
        acquire_entry = next(
            (
                e
                for e in AccessRegistry.load(self.access_file, self.access_sha256).entries
                if e.governance_principal_id == owner and e.acquire
            ),
            None,
        )
        acquisition_choices = []
        if (
            self.config.automatic_acquisition_enabled
            and principal.has(Permission.SUBMIT_INTENT)
            and self.acquisition
            and acquire_entry
        ):
            directory = self.acquisition.directory
            if directory is not None:
                current_year = datetime.now().year
                acquisition_choices = [
                    {
                        "issuer": f"{record.issuer.namespace}:{record.issuer.value}",
                        "name": record.name,
                        "fiscal_years": list(range(current_year - 20, current_year)),
                    }
                    for record in directory.records
                ]
        return {
            "modes": [
                {
                    "id": MODE,
                    "name": "六项财务核查",
                    "rules": ["R01", "R02", "R03", "R04", "R06", "R09"],
                }
            ]
            if choices or acquisition_choices
            else [],
            "companies": [
                {
                    "issuer": issuer,
                    "name": name,
                    "fiscal_years": sorted(
                        {m.candidate.fiscal_year for m in choices if m.candidate.issuer == issuer},
                        reverse=True,
                    ),
                }
                for issuer, name in sorted(
                    {(m.candidate.issuer, m.candidate.subject_name) for m in choices}
                )
            ]
            + acquisition_choices,
        }

    async def authorized_task(self, preparation_id: UUID, owner: str):
        async with self.factory() as session:
            task = await repo.current(session, preparation_id, owner)
            value = await repo.payload(session, task)
        if task.frozen["catalog_sha256"] != self.catalog.expected:
            raise RunStateConflictError("准备任务冻结目录与当前部署不符，需运维恢复原版本")
        if task.frozen["access_sha256"] != self.access_sha256:
            raise RunStateConflictError("准备任务身份映射版本已改变")
        docs = frozenset(UUID(d) for source in value["sources"] for d in source["doc_ids"])
        docs |= frozenset(UUID(d["doc_id"]) for c in value["candidates"] for d in c["documents"])
        if value.get("selected"):
            try:
                material = self.material(
                    value["selected"],
                    value.get("candidate_sha256"),
                    preparation_id=preparation_id,
                )
                if value["selected"] == f"handoff-{preparation_id}":
                    checked = await self._validate_handoff(task, value)
                    if checked is None or checked.candidate.sha256 != material.candidate.sha256:
                        raise ValueError("已发布只读交接不再匹配当前准备候选")
            except (ValueError, KeyError, TypeError, OSError, RunStateConflictError) as exc:
                if value.get("selected") == f"handoff-{preparation_id}":
                    raise InvalidHandoffError("已发布只读交接不再有效") from exc
                raise
            docs |= material.visible_doc_ids
        await self.identity(owner, product=task.product_principal, documents=docs)
        return task, value

    async def grant(self, owner: str, sha: str) -> dict | None:
        async with self.factory() as session:
            row = await session.get(DiligenceInputGrant, (sha, owner))
            if row is None:
                return None
            result = {
                "input_sha256": sha,
                "principal_id": owner,
                "version": row.version,
                "budget_limits": row.budget_limits,
            }
            return {**result, "evidence_sha256": canonical_args_sha256(result)}

    async def view(self, preparation_id: UUID, owner: str) -> dict:
        task, value = await self.authorized_task(preparation_id, owner)
        grant = await self.grant(owner, value["input_sha256"]) if value["input_sha256"] else None
        supplemental_evidence = []
        material = (
            self.material(
                value["selected"],
                value.get("candidate_sha256"),
                preparation_id=preparation_id,
            )
            if value.get("selected")
            else None
        )
        if material is not None:
            supplemental_evidence = [
                {
                    "revision": item.revision,
                    "sha256": canonical_args_sha256(item.model_dump(mode="json")),
                }
                for item in material.template.evidence_revisions[1:]
                if item.evidence
                and all(material.template.admits(evidence.receipt) for evidence in item.evidence)
            ]
        async with self.factory() as session:
            launch = await session.get(PreparationLaunch, (preparation_id, task.revision))
            if launch is None:
                launch = await session.scalar(
                    select(PreparationLaunch)
                    .where(PreparationLaunch.preparation_id == preparation_id)
                    .order_by(PreparationLaunch.revision.desc())
                    .limit(1)
                )
            run = None
            if launch and launch.run_id:
                principal, _, _ = await self.identity(owner)
                run = await load_run_for_view(session, principal, launch.run_id)
        # ready 不是权限缓存；撤 grant 后读回即显示待授权，start 仍在事务中再核对。
        status = "waiting_review" if task.status == "ready" and grant is None else task.status
        return {
            "preparation_id": str(task.preparation_id),
            "status": status,
            "revision": task.revision,
            "checkpoint": task.checkpoint,
            "mode": task.intent["mode"],
            "fiscal_year": task.intent["fiscal_year"],
            "as_of": task.frozen["as_of"],
            "revision_sha256": canonical_args_sha256(value),
            **{
                key: value.get(key)
                for key in ("coverage", "gaps", "candidates", "sources", "input_sha256", "selected")
            },
            "authorization": grant,
            "authorization_required": bool(value["input_sha256"] and not grant),
            "supplemental_evidence": supplemental_evidence,
            "active_evidence_revision_count": value.get("evidence_revision_count", 1),
            "acquisition": value.get("acquisition"),
            "fact_job_id": value.get("fact_job_id"),
            "launch": {
                "run_id": str(launch.run_id) if launch and launch.run_id else None,
                "run_status": run.status.value if run else None,
            },
        }

    async def _publish(self, claimed, status, checkpoint, value):
        async with self.factory() as session, session.begin():
            task = await repo.fenced(session, claimed)
            await repo.publish(
                session,
                task,
                status=status,
                checkpoint=checkpoint,
                value=value,
                retry_s=self.config.retry_interval_s,
            )
            return task

    async def _check_sources(self, task: Preparation, material: Material) -> None:
        await self.identity(
            task.owner, product=task.product_principal, documents=material.visible_doc_ids
        )

    async def _production(self, material: Material) -> tuple[str | None, list[dict]]:
        candidate, analysis = material.candidate, material.analysis
        namespace, value = candidate.issuer.split(":", 1)
        sources: list[dict] = []
        await verify_environment(material.snapshot_source.factory, material.snapshot_source.binding)
        async with material.snapshot_source.factory() as session:
            await session.execute(
                text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            )
            binding = await session.get(EntityIdentifier, (namespace, value))
            if binding is None or binding.entity_id != analysis.entity_id:
                return "issuer_mapping_missing", sources
            for doc in analysis.documents:
                expected = candidate.production_jobs.get(doc.doc_id)
                if expected is None:
                    return "production_identity_missing", sources
                job = await session.get(FactProductionJob, expected.job_id)
                if job is None:
                    return "environment_not_synchronized", sources
                if (
                    job.doc_id != doc.doc_id
                    or job.source_file_sha256 != doc.file_sha256
                    or job.entity_id != analysis.entity_id
                    or job.producer_version != expected.producer_version
                    or job.producer_sha256 != expected.producer_sha256
                ):
                    return "production_identity_conflict", sources
                if job.status != "succeeded":
                    if job.status in ("pending", "running"):
                        return "production_pending", sources
                    if job.status == "awaiting_entity":
                        return "production_review_required", sources
                    return "production_failed", sources
                sources.append(
                    {
                        "doc_ids": [str(doc.doc_id)],
                        "document": doc.model_dump(mode="json"),
                        "production_job_id": str(job.job_id),
                        "producer_version": job.producer_version,
                        "producer_sha256": job.producer_sha256,
                        "source_snapshot_sha256": job.source_snapshot_sha256,
                    }
                )
        await verify_environment(material.snapshot_source.factory, material.snapshot_source.binding)
        return None, sources

    async def step(self, claimed: Preparation) -> Preparation:
        task, value = await self.authorized_task(claimed.preparation_id, claimed.owner)
        if task.generation != claimed.generation:
            raise RunStateConflictError("准备已被其他 worker 接管")
        if task.checkpoint == "accepted":
            _, _, visible = await self.identity(task.owner, product=task.product_principal)
            if task.frozen["catalog_sha256"] != self.catalog.expected:
                raise RunStateConflictError("准备任务冻结目录与当前部署不符，需运维恢复原版本")
            if task.frozen["access_sha256"] != self.access_sha256:
                raise RunStateConflictError("准备任务身份映射版本已改变")
            as_of = datetime.fromisoformat(task.frozen["as_of"])
            materials = [
                m
                for m in self.catalog.materials.values()
                if m.admitted
                and m.candidate.issuer == task.intent["issuer"]
                and m.candidate.fiscal_year == task.intent["fiscal_year"]
                and m.candidate.available_at <= as_of
                and m.visible_doc_ids <= visible
            ]
            materials = [
                m for m in materials if m.template.policy.information_cutoff <= as_of.date()
            ]
            selected = value.get("selected")
            if selected:
                materials = [m for m in materials if m.candidate.candidate_id == selected]
            candidates = [
                {
                    "candidate_id": m.candidate.candidate_id,
                    "sha256": m.candidate.sha256,
                    "subject_name": m.candidate.subject_name,
                    "target_end": m.candidate.target_end.isoformat(),
                    "documents": [d.model_dump(mode="json") for d in m.analysis.documents],
                }
                for m in materials
            ]
            if len(materials) != 1 and selected:
                return await self._publish(
                    task,
                    "failed",
                    "accepted",
                    {
                        **value,
                        "candidates": candidates,
                        "gaps": [
                            gap("document_choice_stale", "使用新 request_id 重新选择当前可见原件")
                        ],
                    },
                )
            if len(materials) != 1:
                if not materials and self.config.automatic_acquisition_enabled:
                    return await self._publish(
                        task,
                        "running",
                        "acquisition_dispatch",
                        {
                            **value,
                            "gaps": [],
                            "subtasks": {
                                "acquisition_request_id": str(
                                    self.acquisition_request_id(task.preparation_id)
                                )
                            },
                        },
                    )
                return await self._publish(
                    task,
                    "waiting_review" if materials else "failed",
                    "accepted",
                    {
                        **value,
                        "candidates": candidates,
                        "gaps": [
                            gap(
                                "document_selection" if materials else "unsupported_material",
                                "明确选择可见原件版本"
                                if materials
                                else "登记完整合格材料后使用新请求",
                                responsibility="user" if materials else "operator",
                            )
                        ],
                    },
                )
            material = self.material(materials[0].candidate.candidate_id)
            await self._check_sources(task, material)
            return await self._publish(
                task,
                "running",
                "documents",
                {
                    **value,
                    "gaps": [],
                    "candidates": candidates,
                    "selected": material.candidate.candidate_id,
                    "candidate_sha256": material.candidate.sha256,
                    "sources": [
                        {
                            "doc_ids": [str(d) for d in sorted(material.visible_doc_ids, key=str)],
                            "binding_sha256": material.snapshot_source.binding.fingerprint,
                        }
                    ],
                },
            )
        if task.checkpoint == "acquisition_dispatch":
            job = await self.start_acquisition(task)
            request_id = self.acquisition_request_id(task.preparation_id)
            return await self._publish(
                task,
                "waiting_dependency",
                "acquisition_wait",
                {
                    **value,
                    "acquisition": {
                        "request_id": str(request_id),
                        "acquisition_id": str(job.acquisition_id),
                        "stage": job.stage,
                    },
                    "gaps": [
                        gap(
                            "acquisition_pending",
                            "等待官方年报发现、用户候选确认及原件核验",
                            responsibility="acquisition",
                        )
                    ],
                },
            )
        if task.checkpoint == "acquisition_wait":
            request_id = self.acquisition_request_id(task.preparation_id)
            child_job = await self.acquisition_job(task.owner, request_id)
            if child_job is None:
                child_job = await self.start_acquisition(task)
            acquisition_view = await acquisition_repo.acquisition_view(
                self.factory, child_job.acquisition_id, creator=child_job.creator
            )
            if child_job.stage == "awaiting_confirmation":
                discovery = (
                    DiscoveryResult.model_validate(child_job.discovery)
                    if child_job.discovery
                    else None
                )
                eligible = (
                    eligible_candidates(
                        AcquisitionIntent.model_validate(child_job.intent), discovery
                    )
                    if discovery
                    else ()
                )
                return await self._publish(
                    task,
                    "waiting_review",
                    "acquisition_wait",
                    {
                        **value,
                        "acquisition": {
                            **value.get("acquisition", {}),
                            "acquisition_id": str(child_job.acquisition_id),
                            "stage": child_job.stage,
                            "version": child_job.version,
                            "candidates": [c.model_dump(mode="json") for c in eligible],
                        },
                        "gaps": [
                            gap(
                                "acquisition_candidate_confirmation",
                                "核对披露日、原件版本后明确选择一个候选",
                                responsibility="user",
                            )
                        ],
                    },
                )
            if (
                child_job.stage == "completed"
                and child_job.access_granted
                and child_job.ingest_job_id
            ):
                if not self.config.automatic_fact_production_enabled or self.facts is None:
                    return await self._publish(
                        task,
                        "waiting_dependency",
                        "acquisition_wait",
                        {
                            **value,
                            "acquisition": {
                                "acquisition_id": str(child_job.acquisition_id),
                                "stage": child_job.stage,
                                "access_granted": acquisition_view["access_granted"],
                                "doc_id": str(acquisition_view["doc_id"])
                                if acquisition_view["doc_id"]
                                else None,
                            },
                            "gaps": [
                                gap(
                                    "fact_production_disabled",
                                    "启用经批准的自动事实生产阶段",
                                )
                            ],
                        },
                    )
                return await self._publish(
                    task,
                    "running",
                    "fact_dispatch",
                    {
                        **value,
                        "acquisition": {
                            "acquisition_id": str(child_job.acquisition_id),
                            "stage": child_job.stage,
                            "access_granted": acquisition_view["access_granted"],
                            "doc_id": str(acquisition_view["doc_id"])
                            if acquisition_view["doc_id"]
                            else None,
                        },
                        "gaps": [],
                    },
                )
            if child_job.stage in {"failed", "rejected", "canceled", "cancelled"}:
                return await self._publish(
                    task,
                    "failed",
                    "acquisition_wait",
                    {
                        **value,
                        "gaps": [
                            gap(
                                "acquisition_failed",
                                "查看获取任务失败原因后使用新准备请求",
                            )
                        ],
                    },
                )
            return await self._publish(
                task,
                "waiting_dependency",
                "acquisition_wait",
                {
                    **value,
                    "acquisition": {
                        **value.get("acquisition", {}),
                        "acquisition_id": str(child_job.acquisition_id),
                        "stage": child_job.stage,
                        "version": child_job.version,
                    },
                    "gaps": [
                        gap(
                            "acquisition_pending",
                            "等待获取子任务或既有人工确认",
                            responsibility="acquisition",
                        )
                    ],
                },
            )
        if task.checkpoint == "fact_dispatch":
            if not self.config.automatic_fact_production_enabled or self.facts is None:
                raise RunStateConflictError("准备事实补产未启用")
            acquisition_id = UUID(value["acquisition"]["acquisition_id"])
            acquisition_job = await acquisition_repo.get_acquisition(
                self.factory, acquisition_id, creator=task.product_principal
            )
            if not acquisition_job.access_granted or not acquisition_job.ingest_job_id:
                raise RunStateConflictError("获取原件尚未完成授权交接")
            from app.acquisition.consumption import verified_fact_issuer

            async with self.factory() as session:
                binding = await session.get(ReportDocumentBinding, acquisition_job.binding_id)
                doc = (
                    await session.get(Document, binding.doc_id)
                    if binding and binding.doc_id
                    else None
                )
                ingest = await session.get(IngestJob, acquisition_job.ingest_job_id)
                if doc is None or ingest is None or ingest.doc_id != doc.doc_id:
                    raise RunStateConflictError("获取原件与 P1 摄取作业未匹配")
                await self.identity(
                    task.owner,
                    product=task.product_principal,
                    documents=frozenset({doc.doc_id}),
                )
                fact_job = await self.facts.enqueue_history(
                    session,
                    doc,
                    ingest.job_id,
                    ingest.filename or "annual-report",
                    ocr_enabled=self.ocr_enabled,
                    issuer_evidence=await verified_fact_issuer(
                        session, doc, creator=task.product_principal
                    ),
                )
                await session.commit()
            self.facts.start(fact_job.job_id)
            return await self._publish(
                task,
                "waiting_dependency",
                "fact_wait",
                {
                    **value,
                    "fact_job_id": str(fact_job.job_id),
                    "gaps": [
                        gap(
                            "fact_production_pending",
                            "等待现有事实作业完成",
                            responsibility="facts",
                        )
                    ],
                },
            )
        if task.checkpoint == "fact_wait":
            job_id = UUID(value["fact_job_id"])
            async with self.factory() as session:
                fact_job = await session.get(FactProductionJob, job_id)
            if fact_job is None:
                raise RunStateConflictError("已登记的事实作业不存在")
            if fact_job.status == "succeeded":
                return await self._publish(
                    task,
                    "waiting_dependency",
                    "handoff_wait",
                    {
                        **value,
                        "gaps": [
                            gap(
                                "readonly_handoff_missing",
                                "等待运维发布并核验包含该原件及事实摘要的只读环境交接清单",
                                responsibility="operator",
                            )
                        ],
                    },
                )
            if fact_job.status == "failed":
                return await self._publish(
                    task,
                    "failed",
                    "fact_wait",
                    {**value, "gaps": [gap("fact_production_failed", "检查原事实作业后显式恢复")]},
                )
            return await self._publish(
                task,
                "waiting_review" if fact_job.status == "awaiting_entity" else "waiting_dependency",
                "fact_wait",
                {
                    **value,
                    "gaps": [
                        gap(
                            "fact_entity_confirmation"
                            if fact_job.status == "awaiting_entity"
                            else "fact_production_pending",
                            "按原事实作业确认主体"
                            if fact_job.status == "awaiting_entity"
                            else "等待现有事实作业完成",
                            responsibility=(
                                "user" if fact_job.status == "awaiting_entity" else "facts"
                            ),
                        )
                    ],
                },
            )
        if task.checkpoint == "handoff_wait":
            try:
                handoff_material = await self._validate_handoff(task, value)
            except (ValueError, KeyError, TypeError, OSError):
                return await self._publish(
                    task,
                    "failed",
                    "handoff_wait",
                    {
                        **value,
                        "gaps": [
                            gap(
                                "readonly_handoff_invalid",
                                "检查签名清单及只读发布记录后使用新准备请求",
                            )
                        ],
                    },
                )
            if handoff_material is not None:
                candidate_id = f"handoff-{task.preparation_id}"
                await self._check_sources(task, handoff_material)
                handoff_payload = self._handoff(task.preparation_id)
                if handoff_payload is None:
                    raise RunStateConflictError("只读交接清单在发布期间消失")
                return await self._publish(
                    task,
                    "running",
                    "documents",
                    {
                        **value,
                        "selected": candidate_id,
                        "candidate_sha256": handoff_material.candidate.sha256,
                        "candidates": [
                            {
                                "candidate_id": candidate_id,
                                "sha256": handoff_material.candidate.sha256,
                                "subject_name": handoff_material.candidate.subject_name,
                                "target_end": handoff_material.candidate.target_end.isoformat(),
                                "documents": [
                                    doc.model_dump(mode="json")
                                    for doc in handoff_material.analysis.documents
                                ],
                            }
                        ],
                        "sources": [
                            {
                                "doc_ids": [
                                    str(d)
                                    for d in sorted(handoff_material.visible_doc_ids, key=str)
                                ],
                                "binding_sha256": (
                                    handoff_material.snapshot_source.binding.fingerprint
                                ),
                                "handoff_batch_id": handoff_payload.batch_id,
                            }
                        ],
                        "gaps": [],
                    },
                )
            return await self._publish(
                task,
                "waiting_dependency",
                "handoff_wait",
                {
                    **value,
                    "gaps": [
                        gap(
                            "readonly_handoff_missing",
                            "未发现匹配的只读发布批次；准备流程不会回落到业务写库",
                            responsibility="operator",
                        )
                    ],
                },
            )
        material = self.material(
            value["selected"],
            value["candidate_sha256"],
            preparation_id=task.preparation_id,
        )
        await self._check_sources(task, material)
        if task.checkpoint == "documents":
            reason, sources = await self._production(material)
            if reason:
                return await self._publish(
                    task,
                    "waiting_dependency"
                    if reason
                    in (
                        "production_pending",
                        "production_review_required",
                        "environment_not_synchronized",
                    )
                    else "failed",
                    "documents",
                    {
                        **value,
                        "gaps": [
                            gap(
                                reason,
                                "在原事实作业完成主体确认或等待受控副本同步；M1 不派发生产"
                                if reason
                                in (
                                    "production_pending",
                                    "production_review_required",
                                    "environment_not_synchronized",
                                )
                                else "核对材料与事实生产身份后使用新准备请求",
                            )
                        ],
                    },
                )
            return await self._publish(
                task, "running", "production", {**value, "production": sources, "gaps": []}
            )
        if task.checkpoint == "production":
            result = await read_snapshot(
                material.snapshot_source.factory,
                binding=material.snapshot_source.binding,
                analysis=material.analysis,
                parser_version=material.analysis.documents[0].parser_version,
                decimal_policy=material.template.target.snapshot.decimal_policy,
                resources=material.template.resources,
            )
            await self._check_sources(task, material)
            return await self._publish(
                task,
                "running",
                "snapshot",
                {**value, "snapshot": result.artifact.model_dump(mode="json"), "gaps": []},
            )
        if task.checkpoint == "snapshot":
            snapshot = SnapshotArtifact.model_validate(value["snapshot"])
            if snapshot.snapshot_sha256 != material.template.target.snapshot_sha256:
                raise RunStateConflictError("只读环境快照不同于冻结完整准入候选")
            data = material.template.model_dump(mode="json")
            data["target"] = snapshot.model_dump(mode="json")
            revision_count = value.get("evidence_revision_count", 1)
            data["evidence_revisions"] = data["evidence_revisions"][:revision_count]
            inputs = DiligenceInputs.model_validate(data)
            return await self._publish(
                task, "running", "inputs", {**value, "inputs": inputs.model_dump(mode="json")}
            )
        inputs = DiligenceInputs.model_validate(value["inputs"])
        if task.checkpoint == "inputs":
            report = await asyncio.to_thread(coverage, inputs, material.candidate.target_end)
            gaps = [
                gap(
                    r["reason"] or "required_input_missing",
                    "补齐合格证据或批准政策",
                    rule=r["code"],
                    period=r["period_end"],
                )
                for r in report["required"]
                if not r["deliverable"]
            ]
            # 全部原始 InputGap 保留在 coverage；已评估的风险观察不会变成阻断。
            return await self._publish(
                task,
                "running" if report["deliverable"] else "failed",
                "coverage",
                {**value, "coverage": report, "gaps": gaps},
            )
        if task.checkpoint == "coverage":
            async with self.factory() as session, session.begin():
                locked = await repo.fenced(session, task)
                await self._check_sources(task, material)
                sha = await store.register_inputs(
                    session,
                    inputs,
                    prepared_by=task.owner,
                    profile_sources=material.profiles,
                    cost_sources=material.costs,
                    receivable_sources=material.receivables,
                )
                repo.check_fence(locked, task, await session.scalar(select(func.clock_timestamp())))
                await repo.publish(
                    session,
                    locked,
                    status="running",
                    checkpoint="registered",
                    value={**value, "input_sha256": sha},
                )
                return locked
        if task.checkpoint == "registered":
            grant = await self.grant(task.owner, inputs.sha256)
            await self._check_sources(task, material)
            if (
                grant is None
                and value.get("gaps")
                and value["gaps"][0]["code"] == "authorization_missing"
            ):
                async with self.factory() as session, session.begin():
                    locked = await repo.fenced(session, task)
                    return await repo.park(
                        session, locked, "waiting_review", self.config.retry_interval_s
                    )
            return await self._publish(
                task,
                "ready" if grant else "waiting_review",
                "registered",
                {
                    **value,
                    "gaps": []
                    if grant
                    else [
                        gap(
                            "authorization_missing",
                            "授权方使用既有 p7_input_authorize CLI 登记授权，再引用实际回执",
                            responsibility="grant_authority",
                        )
                    ],
                    "grant_at_publication": grant,
                },
            )
        raise RunStateConflictError("未知准备检查点")

    async def _heartbeat(self, claimed):
        while True:
            await asyncio.sleep(self.runs_config.heartbeat_interval_s)
            async with self.factory() as session, session.begin():
                task = await repo.current(session, claimed.preparation_id, claimed.owner, lock=True)
                now = await session.scalar(select(func.clock_timestamp()))
                if (
                    task.generation != claimed.generation
                    or task.status != "running"
                    or task.lease_until <= now
                ):
                    return
                from datetime import timedelta

                task.lease_until = now + timedelta(seconds=self.runs_config.lease_ttl_s)

    async def _process(self, claimed):
        heartbeat = asyncio.create_task(self._heartbeat(claimed))
        try:
            while claimed.status == "running":
                claimed = await self.step(claimed)
        except (NotFoundError, ForbiddenError, UnauthorizedError) as exc:
            async with self.factory() as session:
                old = await repo.payload(session, claimed)
            await self._publish(
                claimed,
                "failed",
                claimed.checkpoint,
                {
                    **old,
                    "gaps": [gap("source_authorization_revoked", "由授权方恢复资格后发起新请求")],
                },
            )
            _logger.info("preparation_access_stopped", extra={"reason": type(exc).__name__})
        except InvalidHandoffError as exc:
            async with self.factory() as session:
                old = await repo.payload(session, claimed)
            await self._publish(
                claimed,
                "failed",
                claimed.checkpoint,
                {
                    **old,
                    "gaps": [
                        gap(
                            "readonly_handoff_invalid",
                            "检查签名清单及只读发布记录后使用新准备请求",
                            reason=str(exc)[:240],
                        )
                    ],
                },
            )
        except RunStateConflictError:
            # 代次失败不得覆盖新 worker 已提交的状态。
            _logger.info(
                "preparation_fenced", extra={"preparation_id": str(claimed.preparation_id)}
            )
        except Exception:
            _logger.exception(
                "preparation_checkpoint_failed", extra={"checkpoint": claimed.checkpoint}
            )
            async with self.factory() as session, session.begin():
                task = await repo.fenced(session, claimed)
                task.attempts += 1
                value = await repo.payload(session, task)
                await repo.publish(
                    session,
                    task,
                    status="waiting_dependency",
                    checkpoint=task.checkpoint,
                    value={
                        **value,
                        "gaps": [
                            gap(
                                "environment_or_source_verification_failed",
                                "核对受限来源、登记上下文与副本；不得切换写库或补造回执",
                            )
                        ],
                    },
                    retry_s=self.config.retry_interval_s,
                )
        finally:
            heartbeat.cancel()
            with suppress(asyncio.CancelledError):
                await heartbeat

    async def _run(self):
        while True:
            self._wake.clear()
            try:
                claimed = await repo.claim(
                    self.factory, self.runs_config.lease_ttl_s, self.runs_config.max_attempts
                )
                if claimed:
                    await self._process(claimed)
                    continue
            except Exception:
                _logger.exception("preparation_recovery_retry")
            with suppress(TimeoutError):
                await asyncio.wait_for(self._wake.wait(), timeout=self.config.retry_interval_s)

    def start(self):
        self._worker = asyncio.create_task(self._run())

    def wake(self):
        self._wake.set()

    async def close(self):
        if self._worker:
            self._worker.cancel()
            with suppress(asyncio.CancelledError):
                await self._worker
        await self.catalog.close()
