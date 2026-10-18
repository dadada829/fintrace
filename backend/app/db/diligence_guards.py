"""Explicit P5 DDL for migrations and owned-schema tests only."""

TABLES = (
    "diligence_inputs",
    "diligence_create_requests",
    "diligence_artifacts",
    "diligence_bindings",
    "hypotheses",
    "citations",
    "evidence",
    "findings",
    "finding_citations",
    "evidence_citations",
    "diligence_publications",
)

IMMUTABLE = """
CREATE FUNCTION ft_diligence_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'diligence content is append only'; END $$
"""
PUBLICATION = """
CREATE FUNCTION ft_diligence_publication() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM runs r JOIN run_workflows w USING(run_id)
    JOIN diligence_artifacts a ON a.run_id=r.run_id
    JOIN run_events e ON e.run_id=r.run_id
    WHERE r.run_id=NEW.run_id AND r.status='succeeded' AND w.phase='done'
      AND r.cancel_requested_at IS NULL AND NOT r.consumption_stopped
      AND a.artifact_id=NEW.artifact_id AND a.sha256=NEW.sha256
      AND a.business_key='report/0' AND e.event_id=NEW.event_id
      AND e.type='diligence_report_published'
      AND e.payload->>'sha256'=NEW.sha256
      AND e.payload->>'artifact_id'=NEW.artifact_id::text
  ) THEN RAISE EXCEPTION 'publication must share the successful final transaction'; END IF;
  RETURN NEW;
END $$
"""
RUN_GUARD = """
CREATE FUNCTION ft_diligence_run_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.execution_config ? 'diligence_input_sha256' AND
     NEW.execution_config IS DISTINCT FROM OLD.execution_config THEN
    RAISE EXCEPTION 'diligence execution config is immutable';
  END IF;
  IF EXISTS(SELECT 1 FROM diligence_publications p WHERE p.run_id=OLD.run_id)
     AND (NEW.status IS DISTINCT FROM OLD.status OR
          NEW.cancel_requested_at IS DISTINCT FROM OLD.cancel_requested_at OR
          NEW.consumption_stopped IS DISTINCT FROM OLD.consumption_stopped) THEN
    RAISE EXCEPTION 'published run is terminal';
  END IF;
  RETURN NEW;
END $$
"""
WORKFLOW_GUARD = """
CREATE FUNCTION ft_diligence_workflow_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.phase IS DISTINCT FROM OLD.phase AND
     EXISTS(SELECT 1 FROM diligence_publications p WHERE p.run_id=OLD.run_id) THEN
    RAISE EXCEPTION 'published workflow is terminal';
  END IF;
  RETURN NEW;
END $$
"""
GUARD_DDL = (
    IMMUTABLE,
    PUBLICATION,
    RUN_GUARD,
    WORKFLOW_GUARD,
    *(
        f"CREATE TRIGGER tr_{t}_immutable BEFORE UPDATE OR DELETE ON {t} "
        "FOR EACH ROW EXECUTE FUNCTION ft_diligence_immutable()"
        for t in TABLES
    ),
    "CREATE CONSTRAINT TRIGGER tr_diligence_publication AFTER INSERT ON diligence_publications "
    "DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION ft_diligence_publication()",
    "CREATE TRIGGER tr_diligence_run BEFORE UPDATE ON runs "
    "FOR EACH ROW EXECUTE FUNCTION ft_diligence_run_guard()",
    "CREATE TRIGGER tr_diligence_workflow BEFORE UPDATE ON run_workflows "
    "FOR EACH ROW EXECUTE FUNCTION ft_diligence_workflow_guard()",
)
