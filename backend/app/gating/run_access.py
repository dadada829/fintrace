"""运行资源与已发布报告的读取、操作授权。

授权分三个互不推导的最小单元：

1. `view_run`：读取运行列表、快照、事件、回放与流；范围是本单位主体拥有的
   run，或受信任运维登记的 `view_all_runs`。
2. `operate_run`：取消/恢复运行；范围同样是本单位主体，或 `operate_all_runs`。
   查看全量**不**自动获得操作全量。
3. 报告内容：沿用 P6 的 `view_report_content` + 该报告 `read` 授权；报告授权
   不推导 run 事件读取，run 查看权也不推导报告内容。

`trace_id`、namespace、不可猜 UUID 都不是权限凭据；无资源范围时统一返回
“任务不存在”（404），避免用不同状态码枚举别人的 run。
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Literal
from uuid import UUID

from sqlalchemy import ColumnElement, false, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.report_exports import ReportAuthority, ReportGrant
from app.db.models.runs import QUESTION_RUN_KIND, Run, RunStatus
from app.errors import NotFoundError, RunStateConflictError, UnauthorizedError
from app.gating.identity import Permission, Principal, load_principal

ViewScope = Literal["all", "owner", "denied"]
OperateScope = Literal["all", "owner", "denied"]
ReportReadAccess = Literal["not_published", "unregistered", "never_granted", "revoked", "granted"]


async def report_read_access(
    session: AsyncSession,
    principal: Principal,
    run_id: UUID,
    authority: ReportAuthority | None,
) -> tuple[ReportReadAccess, bool, int | None]:
    """当前主体对该 run 已发布报告的读取状态（不读取正文）。

    - `not_published`：没有发布记录；
    - `unregistered`：已发布但尚未登记不可变报告身份（历史缺口）；
    - `never_granted`：已登记，但当前主体从未有授权行；
    - `revoked`：授权行存在但不再包含 `read`（显式撤权保留行）；
    - `granted`：可进入正文，仍受全局 `view_report_content` 约束。

    第三个返回值是当前主体授权版本，便于页面提示“已变化”，不是权限凭据。
    """
    from app.db.models.diligence import DiligencePublication

    publication = await session.get(DiligencePublication, run_id)
    if publication is None:
        return "not_published", False, None
    if authority is None:
        return "unregistered", False, None
    grant = await session.get(ReportGrant, (authority.report_key, principal.principal_id))
    if grant is None:
        return "never_granted", False, None
    rights = set(grant.rights or ())
    if "read" in rights:
        return "granted", True, grant.version
    return "revoked", False, grant.version


def view_scope(principal: Principal, *, run_principal_id: str | None) -> ViewScope:
    """纯决策函数：便于把权限矩阵钉成表驱动测试。"""
    if not principal.has(Permission.VIEW_RUN):
        return "denied"
    if principal.has(Permission.VIEW_ALL_RUNS):
        return "all"
    if run_principal_id is not None and run_principal_id == principal.principal_id:
        return "owner"
    return "denied"


def operate_scope(principal: Principal, *, run_principal_id: str | None) -> OperateScope:
    if not principal.has(Permission.OPERATE_RUN):
        return "denied"
    if principal.has(Permission.OPERATE_ALL_RUNS):
        return "all"
    if run_principal_id is not None and run_principal_id == principal.principal_id:
        return "owner"
    return "denied"


def run_visibility_clause(principal: Principal) -> ColumnElement[bool]:
    """SQL 可见范围；与 `view_scope` 必须保持同一语义。"""
    if not principal.has(Permission.VIEW_RUN):
        return false()
    if principal.has(Permission.VIEW_ALL_RUNS):
        return Run.kind != QUESTION_RUN_KIND
    return (Run.kind != QUESTION_RUN_KIND) & (
        func.coalesce(Run.principal_id, Run.execution_config["run_creator_id"].astext)
        == principal.principal_id
    )


def _owner(run: Run) -> str | None:
    """治理主体优先；普通 P7 尽调使用服务端冻结的创建者，不冒充治理授权。"""
    if run.principal_id is not None:
        return run.principal_id
    creator = (run.execution_config or {}).get("run_creator_id")
    return creator if isinstance(creator, str) else None


async def load_run_for_view(session: AsyncSession, principal: Principal, run_id: UUID) -> Run:
    # 先检查全局能力：缺少它属于部署/登记问题，返回 403 比伪装成“资源不存在”更可诊断。
    principal.require(Permission.VIEW_RUN)
    run = await session.get(Run, run_id)
    if run is None or run.kind == QUESTION_RUN_KIND:
        raise NotFoundError("任务不存在", details={"run_id": str(run_id)})
    if view_scope(principal, run_principal_id=_owner(run)) == "denied":
        raise NotFoundError("任务不存在", details={"run_id": str(run_id)})
    return run


async def load_run_for_operate(session: AsyncSession, principal: Principal, run_id: UUID) -> Run:
    principal.require(Permission.OPERATE_RUN)
    run = await session.get(Run, run_id)
    if run is None or run.kind == QUESTION_RUN_KIND:
        raise NotFoundError("任务不存在", details={"run_id": str(run_id)})
    if operate_scope(principal, run_principal_id=_owner(run)) == "denied":
        raise NotFoundError("任务不存在", details={"run_id": str(run_id)})
    return run


def allowed_run_operations(
    principal: Principal, run: Run, *, workflow_resumable: bool
) -> list[str]:
    """快照里返回**建议**的操作许可；命令端点仍是最终判定点。

    只做与命令入口相同的最小条件判断，供前端决定是否显示按钮，避免前端另写
    一套与服务端冲突的状态规则：

    - 取消：非终态即可；已登记取消时重复请求是幂等的（`duplicate=true`）。
    - 恢复：仅尽调工作流、服务端判定该挂起可恢复、未停止消耗且当前无 lease。

    该列表不改变任何服务端授权；前端点击后仍会收到 403/409，必须以后者为准。
    """
    if operate_scope(principal, run_principal_id=_owner(run)) == "denied":
        return []
    if run.status in (RunStatus.SUCCEEDED, RunStatus.FAILED, RunStatus.CANCELED):
        return []
    operations = ["cancel"]
    if (
        run.kind == "due_diligence"
        and workflow_resumable
        and not run.consumption_stopped
        and run.lease_owner is None
    ):
        operations.append("resume")
    return operations


def operate_precondition(
    principal: Principal,
) -> Callable[[AsyncSession, Run], Awaitable[None]]:
    """命令写事务内的二次授权：重读当前政策，不信任请求开始时的快照。

    只做普通读取，不给主体行加锁：命令事务已先锁 run，再反向锁主体行会与
    P6 的锁序相反，制造跨模块死锁风险。
    """

    async def guard(session: AsyncSession, run: Run) -> None:
        current = await load_principal(session, principal.principal_id)
        if current is None or not current.enabled:
            raise UnauthorizedError("主体已禁用或不存在")
        current.require(Permission.OPERATE_RUN)
        if operate_scope(current, run_principal_id=_owner(run)) == "denied":
            raise NotFoundError("任务不存在", details={"run_id": str(run.run_id)})

    return guard


async def authorize_published_report(
    session: AsyncSession, principal: Principal, run_id: UUID
) -> tuple[ReportAuthority, bytes, UUID, str]:
    """读取报告正文前的只读鉴权；不创建 GovernanceResource、不拿写锁。

    返回值：授权头、已核验的规范 JSON 字节、artifact_id、字节摘要。
    这里刻意不复用 `gating.reports.read_authorized`：后者会为共享资源行执行
    `INSERT ... ON CONFLICT` 与 `FOR UPDATE`，在只读事务里不可用，也会让
    “纯读取”产生写副作用。
    """
    from app.gating.reports import authority_for_run, verified_publication

    principal.require(Permission.VIEW_REPORT_CONTENT)
    head = await authority_for_run(session, run_id)
    grant = await session.get(ReportGrant, (head.report_key, principal.principal_id))
    if grant is None or "read" not in set(grant.rights or ()):
        raise NotFoundError("报告不存在", details={"run_id": str(run_id)})
    report = await verified_publication(session, run_id)
    if report.artifact_id != head.artifact_id or report.published_sha256 != head.published_sha256:
        raise RunStateConflictError("已授权报告版本不一致")
    # `store.checked` 在 verified_publication 内已验证内容 hash 与字节数。
    return head, report.data, report.artifact_id, report.bytes_sha256


__all__ = [
    "OperateScope",
    "ReportReadAccess",
    "ViewScope",
    "allowed_run_operations",
    "authorize_published_report",
    "load_run_for_operate",
    "load_run_for_view",
    "operate_precondition",
    "operate_scope",
    "report_read_access",
    "run_visibility_clause",
    "view_scope",
]
