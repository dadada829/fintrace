"""P7 已有材料准备；身份来自治理认证，读权来自服务端产品映射。"""

import hashlib
from uuid import UUID, uuid5

from fastapi import Depends, Request, Response
from sqlalchemy import select

from app.acquisition import control as acquisition_control
from app.acquisition.contracts import ConfirmRequest as AcquisitionConfirmRequest
from app.api.envelope import make_router
from app.api.routers.run_views import _runtime as p7_runtime
from app.api.routers.run_views import create_p7_run
from app.api.schemas.runs import CreateRunRequest, DiligenceReference, RunView
from app.db.models.diligence import DiligenceCreateRequest
from app.db.models.preparation import Preparation
from app.diligence.input_access import authorize_create_in_transaction
from app.errors import (
    ForbiddenError,
    NotFoundError,
    RunStateConflictError,
    UnauthorizedError,
    ValidationError,
)
from app.gating.api import current_principal, same_origin
from app.gating.identity import Principal
from app.preparation import repository as repo
from app.preparation.contracts import ConfirmRequest, PreparationRequest, StartRequest
from app.preparation.handoff import public_key_fingerprint
from app.preparation.runtime import PreparationRuntime

router = make_router(tags=["preparation"])


def runtime(request: Request) -> PreparationRuntime:
    p7_runtime(request)
    value = getattr(request.app.state, "preparation", None)
    if not isinstance(value, PreparationRuntime):
        raise NotFoundError("从公司准备尚未开放；可使用现有分析材料")
    return value


@router.get("/p7/preparation-options")
async def options(request: Request, principal: Principal = Depends(current_principal)) -> dict:
    return await runtime(request).options(principal.principal_id)


@router.post("/p7/preparations", status_code=202)
async def create(
    request: Request,
    body: PreparationRequest,
    response: Response,
    principal: Principal = Depends(current_principal),
    _origin: None = Depends(same_origin),
) -> dict:
    service = runtime(request)
    _, product, _ = await service.identity(principal.principal_id)
    async with service.factory() as session:
        existing = await session.scalar(
            select(Preparation).where(
                Preparation.owner == principal.principal_id,
                Preparation.request_id == body.request_id,
            )
        )
    if existing is None:
        choices = await service.options(principal.principal_id)
        if not any(
            c["issuer"] == body.issuer and body.fiscal_year in c["fiscal_years"]
            for c in choices["companies"]
        ) and not (
            service.config.automatic_acquisition_enabled
            and service.acquisition is not None
            and service.acquisition.directory is not None
            and body.issuer.startswith(("cn-sse:", "cn-szse:", "cn-bse:"))
            and any(
                f"{record.issuer.namespace}:{record.issuer.value}" == body.issuer
                for record in service.acquisition.directory.records
            )
        ):
            raise ValidationError("该公司、财年尚无已开放的完整六项材料")
    task, created = await repo.create(
        service.factory,
        owner=principal.principal_id,
        product=product,
        request=body,
        frozen={
            "catalog_sha256": service.catalog.expected,
            "access_sha256": service.access_sha256,
            "handoff_public_key_sha256": public_key_fingerprint(service.handoff_public_key_b64),
        },
        timeout_s=service.config.timeout_s,
    )
    response.status_code = 202 if created else 200
    response.headers["Location"] = str(
        request.url_for("get_preparation", preparation_id=task.preparation_id)
    )
    service.wake()
    return await service.view(task.preparation_id, principal.principal_id)


@router.get("/p7/preparations/{preparation_id}", name="get_preparation")
async def get(
    request: Request, preparation_id: UUID, principal: Principal = Depends(current_principal)
) -> dict:
    return await runtime(request).view(preparation_id, principal.principal_id)


@router.post("/p7/preparations/{preparation_id}/confirm")
async def confirm(
    request: Request,
    preparation_id: UUID,
    body: ConfirmRequest,
    principal: Principal = Depends(current_principal),
    _origin: None = Depends(same_origin),
) -> dict:
    service = runtime(request)
    await service.authorized_task(preparation_id, principal.principal_id)
    async with service.factory() as session, session.begin():
        task = await repo.current(session, preparation_id, principal.principal_id, lock=True)
        value = await repo.payload(session, task)
        confirmation = body.model_dump(mode="json")
        if confirmation not in value.get("confirmations", []):
            if task.revision != body.revision or task.status not in ("waiting_review", "ready"):
                raise RunStateConflictError("确认已过期或任务正在运行，请刷新当前修订")
            if body.item_id == "document_selection":
                if body.candidate_id is None:
                    raise ValidationError("缺少候选版本")
                candidates = [
                    c
                    for c in value["candidates"]
                    if c["candidate_id"] == body.candidate_id
                    and c["sha256"] == body.evidence_sha256
                ]
                if len(candidates) != 1 or task.checkpoint != "accepted":
                    raise ValidationError("选择未绑定当前可见候选及证据摘要")
                material = service.material(body.candidate_id, body.evidence_sha256)
                await service._check_sources(task, material)
                value = {**value, "selected": body.candidate_id}
            elif body.item_id == "authorization":
                grant = (
                    await service.grant(task.owner, value["input_sha256"])
                    if value["input_sha256"]
                    else None
                )
                if (
                    body.candidate_id is not None
                    or grant is None
                    or grant["evidence_sha256"] != body.evidence_sha256
                ):
                    raise ValidationError("没有匹配的实际授权回执；本接口不签发授权")
            elif body.item_id == "evidence_revision":
                if (
                    task.checkpoint != "registered"
                    or task.status not in ("waiting_review", "ready")
                    or body.candidate_id is not None
                ):
                    raise RunStateConflictError("当前修订不可补证")
                material = service.material(value["selected"], value["candidate_sha256"])
                await service._check_sources(task, material)
                current_count = value.get("evidence_revision_count", 1)
                next_index = body.evidence_revision
                if next_index is None:
                    raise ValidationError("缺少补证修订编号")
                try:
                    updated_inputs = service.supplemental_inputs(
                        material,
                        next_index=next_index,
                        expected_sha256=body.evidence_sha256,
                        active_count=current_count,
                    )
                except ValueError as exc:
                    raise ValidationError(str(exc)) from exc
                value = {
                    **value,
                    "inputs": updated_inputs.model_dump(mode="json"),
                    "evidence_revision_count": next_index + 1,
                    "input_sha256": None,
                    "coverage": None,
                    "gaps": [],
                }
                await repo.publish(
                    session,
                    task,
                    status="pending",
                    checkpoint="inputs",
                    value={
                        **value,
                        "confirmations": [*value.get("confirmations", []), confirmation],
                    },
                    retry_s=0,
                    actor=principal.principal_id,
                )
            else:
                acquisition = service.acquisition
                if (
                    acquisition is None
                    or task.checkpoint != "acquisition_wait"
                    or task.status != "waiting_review"
                ):
                    raise RunStateConflictError("当前任务没有待确认的获取候选")
                request_id = uuid5(
                    task.preparation_id,
                    f"adr0074/acquisition-confirm/{body.candidate_id}/{body.evidence_sha256}",
                )
                acquisition_job = await service.acquisition_job(
                    task.owner, service.acquisition_request_id(task.preparation_id)
                )
                if acquisition_job is None:
                    raise RunStateConflictError("获取子任务不存在，不能确认候选")
                entry = service.acquisition_entry(task.owner)
                actor = await service.acquisition_principal(task.owner)
                await acquisition_control.confirm(
                    acquisition,
                    acquisition_job.acquisition_id,
                    creator=entry.principal,
                    principal=actor,
                    body=AcquisitionConfirmRequest(
                        request_id=request_id,
                        expected_version=acquisition_job.version,
                        candidate_id=body.candidate_id or "",
                        source_record_sha256=body.evidence_sha256,
                        reason="用户在准备任务中核对并选择官方年报候选",
                    ),
                )
                acquisition.wake_worker(acquisition_job.run_id)
                value = {
                    **value,
                    "acquisition": {
                        **value.get("acquisition", {}),
                        "confirmation": body.model_dump(mode="json"),
                    },
                }
                await repo.publish(
                    session,
                    task,
                    status="pending",
                    checkpoint="acquisition_wait",
                    value={
                        **value,
                        "confirmations": [*value.get("confirmations", []), confirmation],
                    },
                    retry_s=0,
                    actor=principal.principal_id,
                )
            if body.item_id not in {"evidence_revision", "acquisition_candidate"}:
                await repo.publish(
                    session,
                    task,
                    status="pending",
                    checkpoint=task.checkpoint,
                    value={
                        **value,
                        "confirmations": [*value.get("confirmations", []), confirmation],
                    },
                    retry_s=0,
                    actor=principal.principal_id,
                )
    service.wake()
    return await service.view(preparation_id, principal.principal_id)


@router.post("/p7/preparations/{preparation_id}/start", status_code=202)
async def start(
    request: Request,
    preparation_id: UUID,
    body: StartRequest,
    principal: Principal = Depends(current_principal),
    _origin: None = Depends(same_origin),
) -> RunView:
    service = runtime(request)
    task, value = await service.authorized_task(preparation_id, principal.principal_id)
    if task.status != "ready" or task.revision != body.revision:
        raise RunStateConflictError("仅可启动当前就绪修订")
    material = service.material(value["selected"], value["candidate_sha256"])
    await service._check_sources(task, material)
    # 先在独立事务预检。不能跨调用持有主体行锁，否则嵌套的 P7 创建事务会自锁。
    async with service.factory() as session, session.begin():
        await authorize_create_in_transaction(
            session,
            principal=principal,
            input_sha256=value["input_sha256"],
            budget_limits=body.budget_limits,
        )
    async with service.factory() as session, session.begin():
        locked = await repo.current(session, preparation_id, principal.principal_id, lock=True)
        if locked.revision != body.revision or locked.status != "ready":
            raise RunStateConflictError("就绪修订已改变")
        await repo.bind_launch(
            session,
            locked,
            budget=body.budget_limits,
            input_sha256=value["input_sha256"],
            actor=principal.principal_id,
        )
    # 稳定启动意图先提交；串行持有准备行锁时调用原 P7 创建事务。Run 事务不触碰准备行。
    rejection = None
    async with service.factory() as session:
        locked = await repo.current(session, preparation_id, principal.principal_id, lock=True)
        launch = await repo.bind_launch(
            session,
            locked,
            budget=body.budget_limits,
            input_sha256=value["input_sha256"],
            actor=principal.principal_id,
        )
        await service._check_sources(locked, material)
        try:
            result = await create_p7_run(
                request,
                CreateRunRequest(
                    kind="due_diligence",
                    diligence=DiligenceReference(
                        create_request_id=launch.request_id, input_sha256=launch.input_sha256
                    ),
                    budget_limits=launch.budget,
                ),
                principal,
                None,
            )
        except (ValidationError, NotFoundError, ForbiddenError, UnauthorizedError) as exc:
            # 仅明确拒绝、且提交点对账确认没有 Run 时释放预算意图；未知错误保留原键。
            created = await session.scalar(
                select(DiligenceCreateRequest).where(
                    DiligenceCreateRequest.namespace
                    == "p7-"
                    + hashlib.sha256(
                        (
                            request.app.state.runs.config.diligence_namespace
                            + "\0"
                            + principal.principal_id
                        ).encode()
                    ).hexdigest(),
                    DiligenceCreateRequest.request_id == launch.request_id,
                )
            )
            if created is None:
                await session.delete(launch)
                await repo.event(session, locked, "launch_rejected", actor=principal.principal_id)
            else:
                launch.run_id = created.run_id
            rejection = exc
        else:
            launch.run_id = result.run_id
            await repo.event(session, locked, "run_accepted", actor=principal.principal_id)
        await session.commit()
    if rejection is not None:
        raise rejection
    return result
