"""P4-B 数据库保护 DDL；只在迁移或明确的隔离夹具安装时执行。"""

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
TRIGGERS = (
    "CREATE TRIGGER tr_runs_goal_immutable BEFORE UPDATE ON runs "
    "FOR EACH ROW EXECUTE FUNCTION ft_workflow_goal_guard()",
    "CREATE TRIGGER tr_prompt_templates_immutable BEFORE UPDATE OR DELETE ON prompt_templates "
    "FOR EACH ROW EXECUTE FUNCTION ft_prompt_template_guard()",
    "CREATE TRIGGER tr_run_plan_revisions_immutable BEFORE UPDATE OR DELETE ON run_plan_revisions "
    "FOR EACH ROW EXECUTE FUNCTION ft_plan_revision_guard()",
)

GUARD_DDL = (GOAL_GUARD, TEMPLATE_GUARD, PLAN_GUARD, *TRIGGERS)
