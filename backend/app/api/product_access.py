"""上传产品的服务端访问控制；清单只含令牌摘要，不接受客户端自报权限。"""

from __future__ import annotations

import hashlib
import hmac
import re
import uuid
from pathlib import Path
from typing import Any

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from app.acquisition.availability import source_access
from app.db.models.acquisition import AcquisitionJob, ReportDocumentBinding
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.index_jobs import IndexJob, ProductUpload
from app.db.models.jobs import IngestJob
from app.db.models.runs import Run


class AccessEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    principal: str = Field(min_length=1, max_length=128)
    token_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    upload: bool = False
    acquire: bool = False
    governance_principal_id: str | None = Field(default=None, min_length=1, max_length=200)
    doc_ids: list[uuid.UUID] = Field(default_factory=list)

    @model_validator(mode="after")
    def acquisition_identity(self) -> AccessEntry:
        if self.acquire and self.governance_principal_id is None:
            raise ValueError("允许获取年报的身份需要显式映射治理主体")
        return self


class AccessRegistry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: str = "upload-access-v1"
    entries: list[AccessEntry] = Field(min_length=1)

    @classmethod
    def load(cls, path: Path, expected: str) -> AccessRegistry:
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("上传产品访问清单摘要不符")
        result = cls.model_validate_json(raw)
        if result.version != "upload-access-v1":
            raise ValueError("未知访问清单版本")
        if len({e.principal for e in result.entries}) != len(result.entries) or len(
            {e.token_sha256 for e in result.entries}
        ) != len(result.entries):
            raise ValueError("访问清单身份或令牌重复")
        return result

    def authenticate(self, token: str) -> AccessEntry | None:
        digest = hashlib.sha256(token.encode()).hexdigest()
        return next((e for e in self.entries if hmac.compare_digest(e.token_sha256, digest)), None)


def denied(message: str, status: int = 403) -> JSONResponse:
    return JSONResponse(
        {"code": "PRODUCT_ACCESS_DENIED", "message": message, "data": None, "trace_id": None},
        status_code=status,
        headers={"Cache-Control": "no-store"},
    )


async def allowed_documents(
    factory: Any, entry: AccessEntry, *, db: AsyncSession | None = None
) -> set[uuid.UUID]:
    if db is None:
        async with factory() as session:
            return await allowed_documents(factory, entry, db=session)
    return await _document_grants(db, entry)


async def lock_allowed_documents(
    db: AsyncSession, entry: AccessEntry, doc_ids: set[uuid.UUID]
) -> set[uuid.UUID]:
    """Read selected grants under shared row locks for a caller-owned transaction."""
    return await _document_grants(db, entry, lock_ids=doc_ids) if doc_ids else set()


async def _document_grants(
    db: AsyncSession, entry: AccessEntry, *, lock_ids: set[uuid.UUID] | None = None
) -> set[uuid.UUID]:
    upload_query = (
        select(IngestJob.doc_id)
        .join(ProductUpload, ProductUpload.job_id == IngestJob.job_id)
        .where(ProductUpload.principal == entry.principal, IngestJob.doc_id.is_not(None))
    )
    acquisition_query = (
        select(ReportDocumentBinding.doc_id, Run.execution_config)
        .join(AcquisitionJob, AcquisitionJob.binding_id == ReportDocumentBinding.binding_id)
        .join(Run, Run.run_id == AcquisitionJob.run_id)
        .where(
            AcquisitionJob.creator == entry.principal,
            AcquisitionJob.access_granted.is_(True),
            AcquisitionJob.stage == "completed",
            ReportDocumentBinding.status == "content_verified",
            ReportDocumentBinding.doc_id.is_not(None),
        )
    )
    static = set(entry.doc_ids)
    if lock_ids is not None:
        static &= lock_ids
        upload_query = (
            upload_query.where(IngestJob.doc_id.in_(lock_ids))
            .order_by(IngestJob.job_id)
            .with_for_update(read=True, of=(ProductUpload, IngestJob))
        )
        acquisition_query = (
            acquisition_query.where(ReportDocumentBinding.doc_id.in_(lock_ids))
            .order_by(AcquisitionJob.acquisition_id)
            .with_for_update(read=True, of=(AcquisitionJob, ReportDocumentBinding, Run))
        )
    uploaded = (await db.scalars(upload_query)).all()
    acquired = (await db.execute(acquisition_query)).all()
    qualified = {doc_id for doc_id, config in acquired if source_access(config)[0]}
    return static | {d for d in uploaded if d is not None} | qualified


class ProductAccessMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: Any, *, registry: AccessRegistry, prefix: str):
        super().__init__(app)
        self.registry, self.prefix = registry, prefix.rstrip("/")

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path
        if not path.startswith(self.prefix + "/"):
            return await call_next(request)
        route = path[len(self.prefix) :].strip("/").split("/")
        # 仅新增明确经过 P7 治理认证的产品路由；它们使用治理令牌并在服务端映射读权。
        # 其余原产品控制面仍走下面的产品令牌及文档检查。
        p7_path = "/".join(route)
        if bool(getattr(request.app.state, "p7_enabled", False)):
            p7_read = request.method == "GET" and (
                p7_path in {"p7/preparation-options", "p7/inputs", "p7/report-writer", "p7/runs"}
                or re.fullmatch(r"p7/signoffs/[0-9a-f-]{36}", p7_path)
                or re.fullmatch(
                    r"p7/runs/[0-9a-f-]{36}(?:/(?:events|stream|report|cost)"
                    r"|/replay(?:/(?:page|attempts))?"
                    r"|/(?:citations|claims)/[0-9a-f-]{36}"
                    r"|/sources/[0-9a-f-]{36}/(?:file|pdf|html|text))?",
                    p7_path,
                )
            )
            if p7_read or (
                request.method == "POST" and p7_path in {"p7/inputs/from-document", "p7/runs"}
            ):
                request.state.product_access_entry = self.registry.authenticate(
                    request.cookies.get("fintrace_product", "")
                )
                return await call_next(request)
        if bool(getattr(request.app.state, "preparation_enabled", False)) and (
            (request.method == "GET" and p7_path == "p7/preparation-options")
            or (request.method == "POST" and p7_path == "p7/preparations")
            or (request.method == "GET" and re.fullmatch(r"p7/preparations/[0-9a-f-]{36}", p7_path))
            or (
                request.method == "POST"
                and re.fullmatch(r"p7/preparations/[0-9a-f-]{36}/(?:confirm|start)", p7_path)
            )
        ):
            return await call_next(request)
        # 产品实例只开放本流程。旧开发控制面不作为绕过文档权限的旁路。
        if route[0] == "product-session" and request.method == "POST":
            if request.headers.get("x-fintrace-request") != "1":
                return denied("缺少同源请求标记")
            try:
                body = await request.json()
                token = body.get("token", "")
                entry = self.registry.authenticate(token) if isinstance(token, str) else None
            except (ValueError, AttributeError):
                entry = None
            if entry is None:
                return denied("访问令牌无效", 401)
            session_response = JSONResponse(
                {
                    "code": "OK",
                    "message": "ok",
                    "data": {"principal": entry.principal},
                    "trace_id": None,
                },
                headers={"Cache-Control": "no-store"},
            )
            session_response.set_cookie(
                "fintrace_product",
                token,
                httponly=True,
                samesite="strict",
                secure=request.url.scheme == "https",
                path=self.prefix + "/",
            )
            return session_response
        bearer = request.headers.get("authorization", "")
        uses_bearer = bearer.startswith("Bearer ")
        token = bearer[7:] if uses_bearer else request.cookies.get("fintrace_product", "")
        entry = self.registry.authenticate(token)
        if entry is None:
            return denied("需要部署方签发的访问令牌", 401)
        if (
            not uses_bearer
            and request.method not in {"GET", "HEAD"}
            and (
                request.headers.get("x-fintrace-request") != "1"
                or request.headers.get("origin", str(request.base_url).rstrip("/"))
                != str(request.base_url).rstrip("/")
            )
        ):
            return denied("拒绝跨站写入")
        request.state.product_principal = entry.principal
        runtime = getattr(request.app.state, "ingest", None)
        if runtime is None:
            return denied("产品实例尚未就绪", 503)
        docs = await allowed_documents(runtime.factory, entry)
        request.state.allowed_doc_ids = docs

        async def current_documents(db: AsyncSession) -> set[uuid.UUID]:
            current_entry = self.registry.authenticate(token)
            if current_entry is None or current_entry.principal != entry.principal:
                return set()
            return await allowed_documents(runtime.factory, current_entry, db=db)

        async def lock_current_documents(
            db: AsyncSession, doc_ids: set[uuid.UUID]
        ) -> set[uuid.UUID]:
            current_entry = self.registry.authenticate(token)
            if current_entry is None or current_entry.principal != entry.principal:
                return set()
            return await lock_allowed_documents(db, current_entry, doc_ids)

        request.state.current_product_documents = current_documents
        request.state.lock_product_documents = lock_current_documents
        if (
            len(route) == 3
            and route[0] == "product-documents"
            and route[2] == "source-pdf"
            and request.method in {"GET", "HEAD"}
        ):
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            return response
        if route[0] == "conversations":
            collection = len(route) == 1 and request.method in {"GET", "POST"}
            member = (
                len(route) == 2
                and re.fullmatch(r"[0-9a-fA-F-]{36}", route[1])
                and request.method in {"GET", "PATCH", "DELETE"}
            )
            enabled = bool(getattr(request.app.state, "conversations_enabled", False))
            tasks = (
                len(route) in {3, 4, 5}
                and re.fullmatch(r"[0-9a-fA-F-]{36}", route[1])
                and route[2] == "question-runs"
                and getattr(request.app.state, "annual_question_runs", None) is not None
                and enabled
                and (
                    (len(route) == 3 and request.method == "POST")
                    or (len(route) == 4 and request.method == "GET")
                    or (len(route) == 4 and route[3] == "locate" and request.method == "POST")
                    or (
                        len(route) == 5
                        and route[4] in {"resume", "cancel"}
                        and request.method == "POST"
                    )
                )
            )
            turns = (
                len(route) in {3, 4}
                and re.fullmatch(r"[0-9a-fA-F-]{36}", route[1])
                and route[2] == "turns"
                and (
                    (len(route) == 3 and request.method in {"GET", "POST"})
                    or (
                        len(route) == 4
                        and request.method == "GET"
                        and re.fullmatch(r"[0-9a-fA-F-]{36}", route[3])
                    )
                )
            )
            if not (collection or member or turns or tasks) or (
                not enabled and request.method not in {"GET", "DELETE"}
            ):
                return denied("此产品实例未开放该会话接口")

            conversation_response = await call_next(request)
            conversation_response.headers["Cache-Control"] = "no-store"
            return conversation_response
        if route[0] == "memory-preferences":
            if not getattr(request.app.state, "conversation_preferences_enabled", False) or not (
                (len(route) == 1 and request.method in {"GET", "PATCH"})
                or (
                    route == ["memory-preferences", "scope"] and request.method in {"PUT", "DELETE"}
                )
            ):
                return denied("此产品实例未开放该偏好管理接口")
            preference_response = await call_next(request)
            preference_response.headers["Cache-Control"] = "no-store"
            return preference_response
        if route[0] == "question-runs":
            if getattr(request.app.state, "annual_question_runs", None) is None or not (
                (len(route) == 1 and request.method == "POST")
                or (len(route) == 2 and request.method == "GET")
                or (len(route) == 3 and route[2] == "events" and request.method == "GET")
                or (
                    len(route) == 3
                    and route[2] in {"pause", "resume", "cancel"}
                    and request.method == "POST"
                )
            ):
                return denied("此产品实例未开放该问题任务接口")
            question_response = await call_next(request)
            question_response.headers["Cache-Control"] = "no-store"
            return question_response
        if route[0] == "documents" and len(route) == 1 and request.method == "POST":
            if not entry.upload:
                return denied("此身份不允许上传")
        elif route[0] == "report-acquisitions":
            if not entry.acquire:
                return denied("此身份不允许获取年报")
            request.state.acquisition_principal_id = entry.governance_principal_id
        elif (
            route[0] in {"product-documents", "product-budget"}
            and len(route) == 1
            and request.method == "GET"
        ):
            pass
        elif route[0] in {"retrieve", "answers"} and len(route) == 1 and request.method == "POST":
            try:
                requested = {uuid.UUID(d) for d in (await request.json())["allowed_doc_ids"]}
            except (ValueError, KeyError, TypeError):
                return denied("需要明确授权文档范围")
            if not requested or not requested <= docs:
                return denied("请求包含未授权文档")
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            return response
        elif (
            route[0]
            in {
                "documents",
                "ingest-jobs",
                "ingest-events",
                "fact-production-jobs",
                "indexing-jobs",
            }
            and len(route) >= 2
        ):
            try:
                identifier = uuid.UUID(route[1])
            except ValueError:
                return denied("无效资源标识")
            if route[0] == "documents":
                permitted = identifier in docs
            else:
                model = {
                    "ingest-jobs": IngestJob,
                    "ingest-events": IngestJob,
                    "fact-production-jobs": FactProductionJob,
                    "indexing-jobs": IndexJob,
                }[route[0]]
                async with runtime.factory() as session:
                    job = await session.get(model, identifier)
                    grant = (
                        await session.get(ProductUpload, (entry.principal, identifier))
                        if model is IngestJob
                        else None
                    )
                    permitted = grant is not None or (job is not None and job.doc_id in docs)
            if not permitted:
                return denied("资源不在此身份的授权范围")
        else:
            return denied("此产品实例未开放该控制面接口")
        return await call_next(request)
