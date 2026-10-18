"""P4-B 原生双层持久流程、目标锁、计划版本与模板。

仅提供迁移文件；用户暂停数据库测试期间不执行迁移。
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "20261016_1900_p4b_native"
down_revision: str | None = "20261013_1330_p4_ledger_finite"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# 冻结本迁移使用的 DDL，后续实现变化不可改写已安装的保护协议。
GOAL_GUARD = """
CREATE FUNCTION ft_workflow_goal_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.goal_locked_at IS NOT NULL AND (
    NEW.goal IS DISTINCT FROM OLD.goal OR
    NEW.goal_locked_at IS DISTINCT FROM OLD.goal_locked_at OR
    NEW.goal_sha256 IS DISTINCT FROM OLD.goal_sha256 OR
    NEW.kind IS DISTINCT FROM OLD.kind
  ) THEN RAISE EXCEPTION 'locked workflow goal is immutable'; END IF;
  RETURN NEW;
END $$
"""
TEMPLATE_GUARD = """
CREATE FUNCTION ft_prompt_template_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN RAISE EXCEPTION 'prompt template is immutable'; END IF;
  IF NEW.template_id IS DISTINCT FROM OLD.template_id OR
     NEW.version IS DISTINCT FROM OLD.version OR
     NEW.content IS DISTINCT FROM OLD.content OR
     NEW.content_sha256 IS DISTINCT FROM OLD.content_sha256 OR
     NEW.variables IS DISTINCT FROM OLD.variables THEN
    RAISE EXCEPTION 'prompt template version is immutable';
  END IF;
  RETURN NEW;
END $$
"""
PLAN_GUARD = """
CREATE FUNCTION ft_plan_revision_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'plan revision is append only'; END $$
"""
TEMPLATE_CONTENT = "协议夹具任务：{{ task }}\n主体：{{ subject }}\n期间：{{ periods }}\n文档：{{ documents }}"


def upgrade() -> None:
    op.add_column("runs", sa.Column("goal_locked_at", sa.DateTime(timezone=True)))
    op.add_column("runs", sa.Column("goal_sha256", sa.String(64)))
    op.add_column("runs", sa.Column("consumption_stopped", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    op.drop_constraint(op.f("ck_runs_goal_null"), "runs", type_="check")
    op.create_check_constraint("goal_by_kind", "runs",
        "(kind = 'linear_audit' AND goal IS NULL AND goal_locked_at IS NULL AND goal_sha256 IS NULL)"
        " OR (kind = 'due_diligence' AND goal IS NOT NULL AND jsonb_typeof(goal) = 'object')")
    op.create_check_constraint("goal_lock_pair", "runs", "(goal_locked_at IS NULL) = (goal_sha256 IS NULL)")
    op.create_unique_constraint("uq_run_steps_run_id_step_id", "run_steps", ["run_id", "step_id"])
    op.create_table("run_plan_revisions",
        sa.Column("run_id", UUID(as_uuid=True), sa.ForeignKey("runs.run_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("revision", sa.Integer(), primary_key=True), sa.Column("parent_revision", sa.Integer()),
        sa.Column("plan", JSONB(), nullable=False), sa.Column("plan_sha256", sa.Text(), nullable=False),
        sa.Column("patch_sha256", sa.Text(), nullable=False),
        sa.Column("replan_action_id", UUID(as_uuid=True)),
        sa.ForeignKeyConstraint(["run_id", "replan_action_id"], ["run_steps.run_id", "run_steps.step_id"], name="fk_run_plan_revisions_action"),
        sa.CheckConstraint("revision >= 1", name="revision_positive"),
        sa.ForeignKeyConstraint(["run_id", "parent_revision"], ["run_plan_revisions.run_id", "run_plan_revisions.revision"], name="fk_run_plan_revisions_parent"))
    op.create_table("run_states",
        sa.Column("run_id", UUID(as_uuid=True), sa.ForeignKey("runs.run_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("state_id", UUID(as_uuid=True), primary_key=True), sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("inner_phase", sa.Text(), nullable=False), sa.Column("group_id", UUID(as_uuid=True)),
        sa.Column("group_manifest", JSONB(none_as_null=True)),
        sa.Column("completed_groups", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("merged", JSONB(none_as_null=True)), sa.Column("assessment", JSONB(none_as_null=True)),
        sa.Column("approval_grant", JSONB(none_as_null=True)))
    op.create_table("run_workflows",
        sa.Column("run_id", UUID(as_uuid=True), sa.ForeignKey("runs.run_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("phase", sa.Text(), nullable=False), sa.Column("current_state_id", UUID(as_uuid=True)),
        sa.Column("active_plan_revision", sa.Integer()),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("block_reason", sa.Text()), sa.Column("termination_reason", sa.Text()), sa.Column("resume_phase", sa.Text()),
        sa.Column("progress_keys", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("resume_requests", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("summary", JSONB(none_as_null=True)), sa.CheckConstraint("version >= 0", name="version_nonneg"))
    op.create_foreign_key("fk_run_workflows_current_state", "run_workflows", "run_states",
                          ["run_id", "current_state_id"], ["run_id", "state_id"])
    op.create_foreign_key("fk_run_workflows_active_plan", "run_workflows", "run_plan_revisions",
                          ["run_id", "active_plan_revision"], ["run_id", "revision"])
    templates = op.create_table("prompt_templates", sa.Column("template_id", sa.Text(), primary_key=True),
        sa.Column("version", sa.Integer(), primary_key=True), sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.Text(), nullable=False), sa.Column("variables", JSONB(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.CheckConstraint("version >= 1", name="version_positive"))
    op.create_index("uq_prompt_templates_active", "prompt_templates", ["template_id"], unique=True, postgresql_where=sa.text("active"))
    op.bulk_insert(templates, [{"template_id": "p4.fixture.state", "version": 1,
        "content": TEMPLATE_CONTENT, "content_sha256": hashlib.sha256(TEMPLATE_CONTENT.encode()).hexdigest(),
        "variables": ["documents", "periods", "subject", "task"], "active": True}])
    for statement in (GOAL_GUARD, TEMPLATE_GUARD, PLAN_GUARD,
        "CREATE TRIGGER tr_runs_goal_immutable BEFORE UPDATE ON runs FOR EACH ROW EXECUTE FUNCTION ft_workflow_goal_guard()",
        "CREATE TRIGGER tr_prompt_templates_immutable BEFORE UPDATE OR DELETE ON prompt_templates FOR EACH ROW EXECUTE FUNCTION ft_prompt_template_guard()",
        "CREATE TRIGGER tr_run_plan_revisions_immutable BEFORE UPDATE OR DELETE ON run_plan_revisions FOR EACH ROW EXECUTE FUNCTION ft_plan_revision_guard()"):
        op.execute(sa.text(statement))


def downgrade() -> None:
    # 不能静默删除尽调历史；先关闭入口并显式迁移/归档，不在此删除业务数据。
    if op.get_bind().execute(sa.text("SELECT 1 FROM runs WHERE kind='due_diligence' "
        "UNION ALL SELECT 1 FROM run_workflows UNION ALL SELECT 1 FROM run_states "
        "UNION ALL SELECT 1 FROM run_plan_revisions LIMIT 1")).first():
        raise RuntimeError("存在尽调运行数据，拒绝降级丢弃")
    if op.get_bind().execute(sa.text("SELECT 1 FROM prompt_templates WHERE template_id != 'p4.fixture.state' "
        "OR version != 1 OR content_sha256 != :digest LIMIT 1"),
        {"digest": hashlib.sha256(TEMPLATE_CONTENT.encode()).hexdigest()}).first():
        raise RuntimeError("存在自定义模板，拒绝降级丢弃")
    for trigger, table in (("tr_runs_goal_immutable", "runs"), ("tr_prompt_templates_immutable", "prompt_templates"), ("tr_run_plan_revisions_immutable", "run_plan_revisions")):
        op.execute(sa.text(f"DROP TRIGGER {trigger} ON {table}"))
    for name in ("ft_workflow_goal_guard", "ft_prompt_template_guard", "ft_plan_revision_guard"):
        op.execute(sa.text(f"DROP FUNCTION {name}()"))
    op.drop_table("run_workflows")
    op.drop_table("run_states")
    op.drop_table("run_plan_revisions")
    op.drop_table("prompt_templates")
    op.drop_constraint("uq_run_steps_run_id_step_id", "run_steps", type_="unique")
    op.drop_constraint(op.f("ck_runs_goal_by_kind"), "runs", type_="check")
    op.drop_constraint(op.f("ck_runs_goal_lock_pair"), "runs", type_="check")
    op.create_check_constraint("goal_null", "runs", "goal IS NULL")
    op.drop_column("runs", "consumption_stopped")
    op.drop_column("runs", "goal_sha256")
    op.drop_column("runs", "goal_locked_at")
