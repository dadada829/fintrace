"""P7 创建前置：当前主体可见的已登记输入、创建授权与预算天花板。

设计边界：

- 输入内容仍由 `diligence_inputs` 的不可变 `sha256` 引用；这里不复制事实/来源。
- 授权按 `(input_sha256, principal_id)` 登记。没有行即拒绝，不能仅凭知道 hash 创建。
- 预算天花板由服务端保存，创建请求只能**低于或等于**该上限；超限 422，不静默截断。
- 创建事务内重新读取主体与授权（`FOR SHARE`），避免撤销/降权与创建并发穿透。
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.read_models import (
    InputListPage,
    InputPeriodView,
    InputSummaryView,
)
from app.db.models.diligence import DiligenceInput, DiligenceInputGrant
from app.diligence import store
from app.diligence.inputs import DiligenceInputs
from app.errors import NotFoundError, ValidationError
from app.gating.identity import Permission, Principal, load_current_principal
from app.runs.budget import BudgetDimension, BudgetError, parse_limits

INPUT_LIST_SCHEMA = "p7-input-read-v1"


async def _grant_for(
    session: AsyncSession, principal_id: str, input_sha256: str
) -> DiligenceInputGrant:
    grant = await session.get(
        DiligenceInputGrant,
        (input_sha256, principal_id),
        with_for_update={"read": True},
    )
    if grant is None:
        # 与“输入不存在”统一 404，避免用不同状态码枚举其他主体的登记输入。
        raise NotFoundError("输入不存在或不在当前主体的创建授权范围")
    return grant


def _check_ceiling(grant: DiligenceInputGrant, requested: dict[str, Any]) -> None:
    try:
        ceiling = parse_limits(grant.budget_limits)
        wanted = parse_limits(requested)
    except BudgetError as exc:
        raise ValidationError(str(exc), details={"field": "budget_limits"}) from exc
    over = {
        dimension.value: {
            "requested": str(wanted[dimension]),
            "ceiling": str(ceiling[dimension]),
        }
        for dimension in BudgetDimension
        if wanted[dimension] > ceiling[dimension]
    }
    if over:
        raise ValidationError(
            "创建预算超过该输入的服务端天花板",
            details={"over_budget": over},
        )


async def authorize_create_in_transaction(
    session: AsyncSession,
    *,
    principal: Principal,
    input_sha256: str,
    budget_limits: dict[str, Any],
    expected_inputs: DiligenceInputs | None = None,
) -> None:
    """必须在创建事务内调用；任何一项失败都让 run/steps/events 整体回滚。"""
    current = await load_current_principal(
        session,
        principal.principal_id,
        required_authorization_version=principal.authorization_version,
        required_permissions=(Permission.CREATE_RUN,),
    )
    if not current.enabled:
        raise NotFoundError("主体已禁用或不存在")
    grant = await _grant_for(session, principal.principal_id, input_sha256)
    _check_ceiling(grant, budget_limits)
    inputs = await store.load_inputs(session, input_sha256)
    # 输入内容不可变；仍核对一次，防止登记行被替换成不同 payload 后继续用旧 hash 创建。
    if inputs.sha256 != input_sha256 or (
        expected_inputs is not None and inputs.sha256 != expected_inputs.sha256
    ):
        raise ValidationError("输入内容摘要与登记身份不一致，拒绝创建")


def _summary(sha256: str, payload: DiligenceInputs, grant: DiligenceInputGrant) -> InputSummaryView:
    target = payload.target.snapshot.analysis
    return InputSummaryView(
        input_sha256=sha256,
        schema_version=payload.schema_version,
        entity_id=target.entity_id,
        currency=target.currency,
        periods=[
            InputPeriodView(
                kind=str(period.kind),
                start=period.start.isoformat() if period.start else None,
                end=period.end.isoformat(),
            )
            for period in target.periods
        ],
        document_count=len(target.documents),
        subject_name=target.subject_name.name if target.subject_name else None,
        budget_limits={
            dimension.value: str(parse_limits(grant.budget_limits)[dimension])
            for dimension in BudgetDimension
        },
        grant_version=grant.version,
    )


async def list_authorized_inputs(
    session: AsyncSession, principal: Principal, *, limit: int = 50
) -> InputListPage:
    principal.require(Permission.CREATE_RUN)
    rows = (
        await session.execute(
            select(DiligenceInput, DiligenceInputGrant)
            .join(
                DiligenceInputGrant,
                DiligenceInputGrant.input_sha256 == DiligenceInput.sha256,
            )
            .where(DiligenceInputGrant.principal_id == principal.principal_id)
            .order_by(DiligenceInput.sha256)
            .limit(limit)
        )
    ).all()
    items: list[InputSummaryView] = []
    for row, grant in rows:
        try:
            payload = DiligenceInputs.model_validate(row.payload)
        except ValueError:
            # 已登记内容损坏时不把它包装成“可用输入”；由授权 CLI/运维修复。
            continue
        if payload.sha256 != row.sha256:
            continue
        items.append(_summary(row.sha256, payload, grant))
    return InputListPage(items=items)


async def set_input_grant(
    session: AsyncSession,
    *,
    input_sha256: str,
    principal_id: str,
    budget_limits: dict[str, Any],
    granted_by: str,
) -> DiligenceInputGrant:
    """受信任 CLI/开发脚本入口；不是 Web API。"""
    if not granted_by.strip():
        raise ValidationError("granted_by 不能为空")
    existing_input = await session.get(DiligenceInput, input_sha256)
    if existing_input is None:
        raise NotFoundError("输入未登记")
    await load_current_principal(session, principal_id)
    ceiling = parse_limits(budget_limits)
    values = {dimension.value: str(ceiling[dimension]) for dimension in BudgetDimension}
    grant = await session.get(
        DiligenceInputGrant, (input_sha256, principal_id), with_for_update=True
    )
    if grant is None:
        grant = DiligenceInputGrant(
            input_sha256=input_sha256,
            principal_id=principal_id,
            budget_limits=values,
            version=1,
            granted_by=granted_by,
        )
        session.add(grant)
    else:
        grant.budget_limits = values
        grant.version += 1
        grant.granted_by = granted_by
    try:
        await session.flush()
    except IntegrityError as exc:  # pragma: no cover - 并发登记由 DB 唯一键兜底
        raise ValidationError("输入授权登记冲突，请重试") from exc
    return grant


__all__ = [
    "INPUT_LIST_SCHEMA",
    "authorize_create_in_transaction",
    "list_authorized_inputs",
    "set_input_grant",
]
