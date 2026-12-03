"""ORM 模型的导入汇总点。

Alembic 的 autogenerate 通过导入 Base.metadata 来发现表，所以新增模型
必须在这里 import 一次，否则迁移脚本会"看不到"新表。
"""

from __future__ import annotations

from app.chunking.tables import ChunkType
from app.db.base import Base
from app.db.models import acquisition as acquisition
from app.db.models import conversations as conversations
from app.db.models import diligence as diligence
from app.db.models import index_jobs as index_jobs
from app.db.models import preparation as preparation
from app.db.models import report_exports as report_exports
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.db.models.dynamic_config import DynamicConfig
from app.db.models.fact_jobs import EntityIdentifier, FactProductionEvent, FactProductionJob
from app.db.models.facts import (
    Agreement,
    ConceptMap,
    Fact,
    FactGap,
    MetricDict,
    PeriodPrecision,
    UnitSource,
    XbrlFact,
)
from app.db.models.governance import (
    AnchorJobStatus,
    Approval,
    ApprovalGrant,
    ApprovalStatus,
    AuditAnchorJob,
    AuditHead,
    AuditLog,
    EffectStatus,
    GovernanceEffect,
    GovernancePrincipal,
    GovernanceReconciliation,
    GovernanceRequest,
    GovernanceResource,
    GovernanceResourcePin,
    GrantStatus,
    PinStatus,
    ResourceStatus,
    RiskLevel,
    RunDenial,
    ToolCall,
    ToolCallStatus,
)
from app.db.models.ingest import Block, Document, Page, Table, TableCell
from app.db.models.jobs import IngestEvent, IngestJob, JobStage, JobStatus
from app.db.models.question_runs import AnnualQuestionRequest
from app.db.models.runs import (
    BudgetDimension,
    BudgetLedger,
    LedgerOp,
    Run,
    RunEvent,
    RunStatus,
    RunStep,
    StepStatus,
)
from app.db.models.workflow import PromptTemplate, RunPlanRevision, RunState, RunWorkflow

__all__ = [
    "Agreement",
    "AnchorJobStatus",
    "AnnualQuestionRequest",
    "Approval",
    "ApprovalGrant",
    "ApprovalStatus",
    "AuditAnchorJob",
    "AuditHead",
    "AuditLog",
    "Base",
    "Block",
    "BudgetDimension",
    "BudgetLedger",
    "Chunk",
    "ChunkEmbedding",
    "ChunkType",
    "ConceptMap",
    "Document",
    "DynamicConfig",
    "EffectStatus",
    "EntityIdentifier",
    "Fact",
    "FactGap",
    "FactProductionEvent",
    "FactProductionJob",
    "GovernanceEffect",
    "GovernancePrincipal",
    "GovernanceReconciliation",
    "GovernanceRequest",
    "GovernanceResource",
    "GovernanceResourcePin",
    "GrantStatus",
    "IngestEvent",
    "IngestJob",
    "JobStage",
    "JobStatus",
    "LedgerOp",
    "MetricDict",
    "Page",
    "PeriodPrecision",
    "PinStatus",
    "PromptTemplate",
    "ResourceStatus",
    "RiskLevel",
    "Run",
    "RunDenial",
    "RunEvent",
    "RunPlanRevision",
    "RunState",
    "RunStatus",
    "RunStep",
    "RunWorkflow",
    "StepStatus",
    "Table",
    "TableCell",
    "ToolCall",
    "ToolCallStatus",
    "UnitSource",
    "XbrlFact",
]
