"""运维登记的材料与受限来源。文件摘要来自服务端配置，HTTP 无登记入口。"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.diligence.contracts import AnalysisScope
from app.diligence.cost_sources import CostSourceContext
from app.diligence.inputs import DiligenceInputs
from app.diligence.profile_sources import ProfileSourceContext, ProfileSourceEnvironment
from app.diligence.receivables_source import ReceivableSourceContext
from app.preparation.mode import MODE, REQUIRED, SCHEMA, coverage
from app.runs.canonical import canonical_args_sha256
from app.runs.isolation import EnvironmentBinding


class FileRef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    path: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    def read(self, root: Path) -> bytes:
        path = Path(self.path)
        raw = (path if path.is_absolute() else root / path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != self.sha256:
            raise ValueError("准备材料登记文件摘要不符")
        return raw


class SourceEnvironmentSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    binding: EnvironmentBinding
    dsn_env: str = Field(pattern=r"^[A-Z][A-Z0-9_]+$")
    parser_versions: dict[UUID, str]

    @model_validator(mode="after")
    def readonly_only(self):
        if self.binding.purpose != "p4-retrieval-readonly":
            raise ValueError("准备仅接受已登记的受限只读环境")
        return self


class SourceRegistration(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    environments: tuple[SourceEnvironmentSpec, ...]
    snapshot_binding: str = Field(pattern=r"^[0-9a-f]{64}$")
    approved_bundle_hashes: frozenset[str] = frozenset()
    approved_review_hashes: frozenset[str] = frozenset()
    evidence: tuple[FileRef, ...] = ()
    cost_binding: str | None = None
    document_jobs: dict[UUID, UUID] = Field(default_factory=dict)
    issuer_ciks: dict[UUID, str] = Field(default_factory=dict)
    receivable_binding: str | None = None
    comparison_review_hashes: frozenset[str] = frozenset()

    @model_validator(mode="after")
    def bound_environments(self):
        fingerprints = [spec.binding.fingerprint for spec in self.environments]
        available = set(fingerprints)
        if len(available) != len(fingerprints):
            raise ValueError("准备来源环境绑定重复")
        if self.snapshot_binding not in available:
            raise ValueError("快照绑定未指向登记只读环境")
        if self.cost_binding is not None and self.cost_binding not in available:
            raise ValueError("成本来源绑定未指向登记只读环境")
        if self.receivable_binding is not None and self.receivable_binding not in available:
            raise ValueError("应收来源绑定未指向登记只读环境")
        for digest in (
            *self.approved_bundle_hashes,
            *self.approved_review_hashes,
            *self.comparison_review_hashes,
        ):
            if re.fullmatch(r"[0-9a-f]{64}", digest) is None:
                raise ValueError("来源核验摘要必须为小写 SHA-256")
        return self


class ProductionRef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    job_id: UUID
    producer_version: str
    producer_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    candidate_id: str = Field(min_length=1, max_length=128)
    issuer: str = Field(
        pattern=r"^(sec-cik:[1-9][0-9]{0,9}|lei:[A-Z0-9]{18}[0-9]{2}|cn-(sse|szse|bse):[0-9]{6})$"
    )
    subject_name: str
    fiscal_year: int = Field(ge=1900, le=2200)
    target_end: date
    available_at: AwareDatetime
    inputs: FileRef
    sources: SourceRegistration
    production_jobs: dict[UUID, ProductionRef]
    admission: FileRef | None = None

    @property
    def sha256(self) -> str:
        return canonical_args_sha256(self.model_dump(mode="json"))


class Catalog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    version: Literal["preparation-catalog-v1"] = "preparation-catalog-v1"
    mode: Literal["financial-six-checks-v1"] = "financial-six-checks-v1"
    candidates: tuple[Candidate, ...] = ()

    @model_validator(mode="after")
    def unique_ids(self):
        if len({c.candidate_id for c in self.candidates}) != len(self.candidates):
            raise ValueError("重复准备候选身份")
        return self


@dataclass(frozen=True)
class Material:
    candidate: Candidate
    template: DiligenceInputs
    snapshot_source: ProfileSourceEnvironment
    profiles: ProfileSourceContext
    costs: CostSourceContext | None
    receivables: ReceivableSourceContext | None
    visible_doc_ids: frozenset[UUID]
    admitted: bool

    @property
    def analysis(self) -> AnalysisScope:
        return self.template.target.snapshot.analysis


def document_ids(value) -> frozenset[UUID]:
    """包括同业、画像、文本及检索引用，不只检查目标快照的文档。"""
    found: set[UUID] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "doc_id":
                found.add(UUID(str(child)))
            elif key == "allowed_doc_ids":
                found.update(UUID(str(doc)) for doc in child)
            else:
                found.update(document_ids(child))
    elif isinstance(value, (list, tuple)):
        for child in value:
            found.update(document_ids(child))
    return frozenset(found)


def validate_candidate_documents(candidate: Candidate, inputs: DiligenceInputs) -> None:
    """快照中的每份原件必须绑定生产作业和精确解析版本。"""
    documents = {doc.doc_id: doc for doc in inputs.target.snapshot.analysis.documents}
    if not documents:
        raise ValueError("准备候选没有冻结目标原件")
    if set(candidate.production_jobs) != set(documents):
        raise ValueError("事实生产身份必须与快照原件一一对应")
    snapshot_spec = next(
        (
            spec
            for spec in candidate.sources.environments
            if spec.binding.fingerprint == candidate.sources.snapshot_binding
        ),
        None,
    )
    if snapshot_spec is None:
        raise ValueError("快照绑定未指向登记只读环境")
    if set(snapshot_spec.parser_versions) != set(documents):
        raise ValueError("只读环境解析版本必须与快照原件一一对应")
    if any(
        snapshot_spec.parser_versions[doc_id] != doc.parser_version
        for doc_id, doc in documents.items()
    ):
        raise ValueError("只读环境解析版本与冻结快照不一致")


class MaterialCatalog:
    def __init__(self, path: Path, expected: str):
        self.path, self.expected = path, expected
        self.materials: dict[str, Material] = {}
        self.engines: list[AsyncEngine] = []

    def load(self) -> None:
        raw = FileRef(path=str(self.path), sha256=self.expected).read(self.path.parent)
        catalog = Catalog.model_validate_json(raw)
        for candidate in catalog.candidates:
            material = self.materialize_candidate(candidate, self.path.parent)
            admitted = False
            if candidate.admission:
                import json

                receipt = json.loads(candidate.admission.read(self.path.parent))
                admitted = (
                    receipt.get("mode") == MODE
                    and receipt.get("candidate_sha256_without_admission")
                    == canonical_args_sha256(
                        candidate.model_dump(mode="json", exclude={"admission"})
                    )
                    and receipt.get("input_sha256") == material.template.sha256
                    and receipt.get("required_checks") == list(REQUIRED)
                    and receipt.get("original_to_p7_accepted") is True
                    and receipt.get("new_model_calls") == 0
                    and receipt.get("new_model_cost_cny") == "0"
                    and coverage(material.template, candidate.target_end)["deliverable"]
                )
                if not admitted:
                    raise ValueError("准备候选未满足完整六项真实准入回执")
            self.materials[candidate.candidate_id] = replace(material, admitted=admitted)

    def materialize_candidate(self, candidate: Candidate, root: Path) -> Material:
        """Assemble a catalog or signed handoff candidate with registered source contexts."""
        inputs = DiligenceInputs.model_validate_json(candidate.inputs.read(root))
        if (
            inputs.schema_version != SCHEMA
            or inputs.target.snapshot.analysis.scope != "consolidated"
        ):
            raise ValueError("首版准备固定 v3 和合并口径")
        if len({d.parser_version for d in inputs.target.snapshot.analysis.documents}) != 1:
            raise ValueError("准备首版要求冻结文档使用同一已核验解析版本")
        if candidate.target_end not in {
            p.end for p in inputs.target.snapshot.analysis.periods if p.kind == "duration"
        }:
            raise ValueError("候选目标财年没有冻结期间")
        validate_candidate_documents(candidate, inputs)
        envs = {}
        for spec in candidate.sources.environments:
            dsn = os.environ.get(spec.dsn_env)
            if not dsn:
                raise ValueError("准备来源缺少受信任连接配置")
            engine = create_async_engine(dsn, pool_pre_ping=True)
            self.engines.append(engine)
            envs[spec.binding.fingerprint] = ProfileSourceEnvironment(
                async_sessionmaker(engine, expire_on_commit=False),
                spec.binding,
                spec.parser_versions,
            )
        source = candidate.sources
        snapshot = envs.get(source.snapshot_binding)
        if snapshot is None:
            raise ValueError("快照绑定未能装配为受限只读环境")
        if inputs.target.snapshot.environment.binding_sha256 != snapshot.binding.fingerprint:
            raise ValueError("模板快照与登记只读环境不匹配")
        evidence = {ref.sha256: ref.read(root) for ref in source.evidence}
        profiles = ProfileSourceContext(
            envs, source.approved_bundle_hashes, source.approved_review_hashes, evidence
        )
        costs = None
        if source.cost_binding:
            env = envs[source.cost_binding]
            costs = CostSourceContext(
                env.factory,
                env.binding,
                source.document_jobs,
                source.issuer_ciks,
                source.approved_review_hashes,
                evidence,
            )
        receivables = None
        if source.receivable_binding:
            env = envs[source.receivable_binding]
            receivables = ReceivableSourceContext(
                env.factory, env.binding, source.comparison_review_hashes, evidence
            )
        return Material(
            candidate,
            inputs,
            snapshot,
            profiles,
            costs,
            receivables,
            document_ids(inputs.model_dump(mode="json")),
            False,
        )

    async def close(self):
        for engine in self.engines:
            await engine.dispose()
