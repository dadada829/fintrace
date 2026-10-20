"""同一业务流程允许多个串行治理意图；步骤唯一约束继续保留。"""

import sqlalchemy as sa
from alembic import op

revision = "20261020_1930_p6_workflow_tools"
down_revision = "20261019_1800_p6_audit_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(op.f("ck_runs_principal_only_governed"), "runs", type_="check")
    op.create_check_constraint(
        "principal_requires_governance",
        "runs",
        "principal_id IS NULL OR kind = 'governed_tools' OR "
        "(kind = 'due_diligence' AND "
        "coalesce(jsonb_typeof(execution_config->'workflow_governance'), '') = 'object')",
    )
    op.drop_constraint("uq_governance_requests_run_id", "governance_requests", type_="unique")
    op.create_index("ix_governance_requests_run", "governance_requests", ["run_id"])


def downgrade() -> None:
    # 有多个已审计意图的流程不能无损降级为单意图；先拒绝，不删除历史。
    connection = op.get_bind()
    if connection.scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM runs "
            "WHERE principal_id IS NOT NULL AND kind != 'governed_tools')"
        )
    ):
        raise RuntimeError("存在绑定治理身份的业务流程，不能无损恢复旧身份约束")
    if connection.scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM governance_requests GROUP BY run_id HAVING count(*) > 1)"
        )
    ):
        raise RuntimeError("存在多意图流程，不能无损恢复旧唯一约束")
    op.drop_index("ix_governance_requests_run", table_name="governance_requests")
    op.create_unique_constraint("uq_governance_requests_run_id", "governance_requests", ["run_id"])
    op.drop_constraint(op.f("ck_runs_principal_requires_governance"), "runs", type_="check")
    op.create_check_constraint(
        "principal_only_governed", "runs", "principal_id IS NULL OR kind = 'governed_tools'"
    )
