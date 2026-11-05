"""发布事务内的报告登记与创建者阅读授权（P7 F2 闭环）。

规则：**服务端记录的任务创建者**在报告首次发布时自动获得该报告的 `read`
授权；只授予 `read`，不推导 `signoff`/`export`、审批或工具执行。

边界：

- 创建者取自 `runs.principal_id` 或创建事务冻结的 `execution_config.run_creator_id`，
  不接受前端提交的所有者身份；
- 登记与授予发生在发布写事务内，与 `diligence_publications` 同时提交，不留
  “已发布但永久无授权”的窗口；
- 幂等：已有 `report_grants` 行时绝不改写。显式撤权保留同一行（`rights=[]`），
  因此重试、刷新或重复发布处理不会恢复已撤销的权限；
- 无法证明创建者时不猜测、不批量授权，只登记发布身份并返回 `None`。

该函数是纯写事务内的最小操作，不读配置、不发外部请求。
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.governance import GovernancePrincipal
from app.db.models.report_exports import ReportAuthority, ReportGrant
from app.db.models.runs import Run
from app.errors import RunStateConflictError

READ_RIGHT = "read"


def report_key_for(run_id: UUID, artifact_id: UUID) -> str:
    """与 `gating.reports.PublishedReport.report_key` 相同的稳定身份。"""
    return f"{run_id}/{artifact_id}"


def creator_of(run: Run) -> str | None:
    """只使用服务端记录；治理主体优先，其次创建事务冻结的创建者。"""
    if run.principal_id is not None:
        return run.principal_id
    creator = (run.execution_config or {}).get("run_creator_id")
    return creator if isinstance(creator, str) and creator else None


async def ensure_publication_access(
    session: AsyncSession,
    run: Run,
    *,
    artifact_id: UUID,
    published_sha256: str,
) -> ReportGrant | None:
    """登记不可变发布身份，并为可证明的创建者幂等授予 `read`。

    返回值是**当前新建或已存在**的创建者授权；创建者不可证明、主体缺失或已有
    授权时返回 `None`/既有行，调用方不应据此认为读取一定成功（全局权限仍需满足）。
    """
    key = report_key_for(run.run_id, artifact_id)
    await session.execute(
        insert(ReportAuthority)
        .values(
            report_key=key,
            source_run_id=run.run_id,
            artifact_id=artifact_id,
            published_sha256=published_sha256,
        )
        .on_conflict_do_nothing(index_elements=["report_key"])
    )
    head = await session.scalar(select(ReportAuthority).where(ReportAuthority.report_key == key))
    if head is None or head.published_sha256 != published_sha256:
        raise RunStateConflictError("报告发布身份与既有登记不一致")

    creator = creator_of(run)
    if creator is None:
        return None
    existing = await session.get(ReportGrant, (key, creator))
    if existing is not None:
        # 包括 rights=[] 的显式撤权：绝不把撤销过的授权重新写回。
        return existing
    principal = await session.get(GovernancePrincipal, creator)
    if principal is None or not bool(principal.enabled):
        return None
    grant = ReportGrant(report_key=key, principal_id=creator, rights=[READ_RIGHT], version=1)
    session.add(grant)
    await session.flush()
    return grant


__all__ = ["READ_RIGHT", "creator_of", "ensure_publication_access", "report_key_for"]
