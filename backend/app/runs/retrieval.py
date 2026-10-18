"""固定线性检索动作；P3 语义透传，费用状态由持久调用检查点决定。"""

from __future__ import annotations

import asyncio
import hashlib
import time
import uuid
from collections.abc import Awaitable, Callable, Mapping
from decimal import Decimal
from typing import Any, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic import ValidationError as SchemaValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine

from app.api.routers.retrieve import RetrievalDeps, run_evidence_retrieval
from app.api.schemas.retrieve import RetrieveRequest, bundle_to_model
from app.db.models.jobs import IngestJob, JobStatus
from app.db.models.runs import BudgetDimension, Run, RunStep, StepStatus
from app.embed.client import EmbeddingClient
from app.embed.constants import EMBEDDING_DIM
from app.errors import ValidationError
from app.observability.redaction import redact_text
from app.rag.evaluation import CombinationOutcome, EvidenceBundle, bundle_exit
from app.rerank.client import RerankClient
from app.runs import repository
from app.runs.actions import ActionOutcome, request_fingerprint
from app.runs.canonical import verify_canonical_args
from app.runs.crash_hook import crash
from app.runs.isolation import EnvironmentBinding, verify_environment
from app.runs.metering import MeteredContext, MeteringUnknownError, reconcile_model_calls
from app.runs.usage import ProviderProfile, receipt_json

RETRIEVAL_OPERATION = "p3.retrieve@1"


class RetrievalManifest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal["p4-retrieval-runtime-v1"] = "p4-retrieval-runtime-v1"
    parser_version: str = Field(min_length=1)
    allowed_doc_ids: list[str] = Field(min_length=1)
    embedding: ProviderProfile
    rerank: ProviderProfile
    reader: EnvironmentBinding
    receipt_lookups: dict[str, ProviderProfile] = Field(default_factory=dict)
    request_timeout_s: float = Field(default=30.0, gt=0, le=600, allow_inf_nan=False)
    embedding_dim: int = EMBEDDING_DIM

    @model_validator(mode="after")
    def _validate_contract(self) -> RetrievalManifest:
        if self.embedding.kind != "embedding" or self.rerank.kind != "rerank":
            raise ValueError("供应商能力与检索阶段不匹配")
        if self.embedding_dim != EMBEDDING_DIM:
            raise ValueError("embedding 维度不得偏离现有索引契约")
        if self.reader.purpose != "p4-retrieval-readonly":
            raise ValueError("受保护审计连接不能用于实际检索")
        for kind, lookup in self.receipt_lookups.items():
            original = {"embedding": self.embedding, "rerank": self.rerank}.get(kind)
            if (
                original is None
                or lookup.kind != "lookup"
                or not lookup.verified
                or lookup.provider != original.provider
                or not original.request_id_header
            ):
                raise ValueError("回执查询必须绑定已确认的原供应商、请求身份和协议")
        parsed = [str(uuid.UUID(value)) for value in self.allowed_doc_ids]
        if len(set(parsed)) != len(parsed):
            raise ValueError("检索 manifest 包含重复文档")
        if not self.parser_version.strip():
            raise ValueError("parser_version 不能为空白")
        return self

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(receipt_json(self.model_dump(mode="json")).encode()).hexdigest()


class RetrievalAction:
    operation = RETRIEVAL_OPERATION
    safe_replay = False  # 子调用必须先对账；不能用“只读”作为盲重发依据。
    risk_level = "L1"

    def __init__(
        self,
        manifest: RetrievalManifest,
        reader_factory: repository.Factory,
        *,
        embedding_api_key: str,
        rerank_api_key: str,
        transports: Mapping[str, httpx.AsyncBaseTransport] | None = None,
        retrieval_function: Callable[..., Awaitable[EvidenceBundle]] = run_evidence_retrieval,
        owned_engine: AsyncEngine | None = None,
    ) -> None:
        if not manifest.embedding.verified or not manifest.rerank.verified:
            raise ValidationError("OQ9 供应商能力尚未验证，不能启用真实检索动作")
        self.manifest = manifest
        self.reader_factory = reader_factory
        self._keys = {"embedding": embedding_api_key, "rerank": rerank_api_key}
        self._transports = dict(transports or {})
        self._retrieve = retrieval_function
        self._owned_engine = owned_engine

    @property
    def execution_fingerprint(self) -> str:
        return self.manifest.fingerprint

    def frozen_config(self) -> dict[str, Any]:
        return {
            "retrieval_manifest_sha256": self.manifest.fingerprint,
            "retrieval_manifest": self.manifest.model_dump(mode="json"),
        }

    def validate_args(self, args: dict[str, Any]) -> RetrieveRequest:
        if set(args) - set(RetrieveRequest.model_fields):
            raise ValidationError("P4 检索参数含未知字段")
        try:
            body = RetrieveRequest.model_validate(args)
        except SchemaValidationError as exc:
            raise ValidationError(
                "P4 检索请求结构不合法",
                details={"errors": exc.errors(include_input=False, include_url=False)},
            ) from None
        if not body.query.strip() or body.manifest is None:
            raise ValidationError("P4 检索必须显式提供 query 与 manifest")
        if body.manifest.parser_version != self.manifest.parser_version:
            raise ValidationError("parser_version 与冻结 manifest 不一致")
        if body.manifest.evaluation_schema_id or body.manifest.evaluation_schema_frozen:
            raise ValidationError("P4 不能选择 P3 评测环境")
        allowed = {str(uuid.UUID(value)) for value in self.manifest.allowed_doc_ids}
        if not {str(value) for value in body.allowed_doc_ids}.issubset(allowed):
            raise ValidationError("allowed_doc_ids 超出已登记 P4 语料")
        return body

    def estimate_worst_case(self, canonical_args: dict[str, Any]) -> dict[BudgetDimension, Decimal]:
        self.validate_args(canonical_args)
        # 父动作不虚构一次发送；真实请求出现时按各自供应商上界原子预留。
        return {}

    async def execute(self, **kwargs: Any) -> ActionOutcome:
        raise repository.InvalidTransitionError("复合检索必须通过步骤执行器调用")

    async def close(self) -> None:
        if self._owned_engine is not None:
            await self._owned_engine.dispose()

    async def _original_source(self, doc_id: uuid.UUID, file_hash: str) -> bytes | None:
        async with self.reader_factory() as session:
            return await session.scalar(
                select(IngestJob.source_data)
                .where(
                    IngestJob.doc_id == doc_id,
                    IngestJob.file_hash == file_hash,
                    IngestJob.status == JobStatus.SUCCEEDED,
                )
                .order_by(IngestJob.finished_at.desc())
                .limit(1)
            )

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
        owner: repository.LeaseOwner = {
            "worker_instance": worker_instance,
            "fencing_token": fencing_token,
        }
        try:
            verify_canonical_args(
                step.canonical_args,
                step.canonical_args_sha256,
                canonicalization_version=step.canonicalization_version,
            )
            body = self.validate_args(step.canonical_args)
            if run.execution_config.get("retrieval_manifest_sha256") != self.manifest.fingerprint:
                raise ValidationError("检索能力与创建时冻结 manifest 不一致")
            await verify_environment(self.reader_factory, self.manifest.reader)
        except Exception as exc:  # noqa: BLE001 -- 前置校验/只读环境边界统一拒绝动作
            if step.status is StepStatus.PENDING:
                await repository.deny_step(
                    factory, run.run_id, step.step_id, **owner, reason=str(exc)
                )
            elif repository.pending_model_calls(step):
                await repository.mark_step_unknown(
                    factory, run.run_id, step.step_id, **owner, reason=str(exc)
                )
            else:
                await repository.fail_step(
                    factory, run.run_id, step.step_id, **owner, error=str(exc)
                )
            return
        if step.status is StepStatus.PENDING:
            step = await repository.start_step(factory, run.run_id, step.step_id, **owner)
        fingerprint = request_fingerprint(
            run_id=str(run.run_id),
            logical_step_id=step.logical_step_id,
            operation=step.operation,
            canonical_args=step.canonical_args,
            canonicalization_version=step.canonicalization_version,
            canonical_args_sha256=step.canonical_args_sha256,
        )
        context = MeteredContext(
            factory,
            run_id=run.run_id,
            step_id=step.step_id,
            **owner,
            action_fingerprint=fingerprint,
            lease_uncertain=lease_uncertain,
        )
        if repository.pending_model_calls(step):
            resolved = await reconcile_model_calls(
                context,
                step,
                profiles={"embedding": self.manifest.embedding, "rerank": self.manifest.rerank},
                lookups=self.manifest.receipt_lookups,
                api_keys=self._keys,
                transports=self._transports,
                timeout_s=self.manifest.request_timeout_s,
            )
            if not resolved:
                await repository.mark_step_unknown(
                    factory,
                    run.run_id,
                    step.step_id,
                    **owner,
                    reason="模型回执尚不可确认或对账预算不足",
                )
                return
        embedding = EmbeddingClient(
            base_url=self.manifest.embedding.base_url,
            api_key=self._keys["embedding"],
            model=self.manifest.embedding.model,
            dim=self.manifest.embedding_dim,
            batch_size=self.manifest.embedding.max_inputs,
            max_retries=self.manifest.embedding.max_attempts - 1,
            timeout_s=self.manifest.request_timeout_s,
            request_sender=context.sender(self.manifest.embedding),
            transport=self._transports.get("embedding"),
        )
        rerank = RerankClient(
            base_url=self.manifest.rerank.base_url,
            api_key=self._keys["rerank"],
            model=self.manifest.rerank.model,
            max_documents=self.manifest.rerank.max_inputs,
            max_retries=self.manifest.rerank.max_attempts - 1,
            timeout_s=self.manifest.request_timeout_s,
            request_sender=context.sender(self.manifest.rerank),
            transport=self._transports.get("rerank"),
        )
        error: Exception | None = None
        result: dict[str, Any] | None = None
        try:
            deps = RetrievalDeps(self.reader_factory, rerank, embedding, self._original_source)
            bundle = await self._retrieve(
                deps, body=body, deadline=time.monotonic() + self.manifest.request_timeout_s
            )
            if bundle_exit(bundle) is not CombinationOutcome.SUCCESS:
                raise ValidationError("检索失败出口不能作为成功证据包交付")
            model = bundle_to_model(bundle)
            if model.schema_version != "evidence-bundle-v1":
                raise ValidationError("未知 EvidenceBundle schema_version")
            result = model.model_dump(mode="json")
        except repository.LeaseLostError:
            raise
        except Exception as exc:  # noqa: BLE001 -- 检索边界捕获后仍复核持久计量状态
            error = exc
        finally:
            try:
                await context.drain()
            finally:
                await embedding.close()
                await rerank.close()
        current = next(
            item
            for item in await repository.list_steps(factory, run.run_id)
            if item.step_id == step.step_id
        )
        if repository.pending_model_calls(current) or isinstance(
            context.failure, MeteringUnknownError
        ):
            await repository.mark_step_unknown(
                factory,
                run.run_id,
                step.step_id,
                **owner,
                reason=str(context.failure or error or "模型发送缺可确认回执"),
            )
            return
        if error is not None or context.failure is not None:
            if await repository.cancel_confirmed_retrieval(
                factory, run.run_id, step.step_id, **owner
            ):
                return
            await repository.fail_step(
                factory,
                run.run_id,
                step.step_id,
                **owner,
                error=redact_text(str(context.failure or error)),
            )
            return
        try:
            await verify_environment(self.reader_factory, self.manifest.reader)
        except Exception as exc:  # noqa: BLE001 -- 最终环境检查失败保留已确认费用并终止
            await repository.fail_step(factory, run.run_id, step.step_id, **owner, error=str(exc))
            return
        if result is None:
            raise repository.InvalidTransitionError("检索完成但缺少结果")
        crash(
            "OQ9_parent_before_commit",
            run_id=str(run.run_id),
            step_id=str(step.step_id),
            stage="parent",
        )
        await repository.mark_step_succeeded(
            factory, run.run_id, step.step_id, **owner, result=result
        )
        crash(
            "OQ9_parent_committed",
            run_id=str(run.run_id),
            step_id=str(step.step_id),
            stage="parent",
        )
