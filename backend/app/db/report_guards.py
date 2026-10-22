"""报告授权版本与不可变决定的数据库防线；迁移保存此版本的独立快照。"""

REPORT_GUARD_DDL = (
    """CREATE FUNCTION ft_report_record_guard() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_TABLE_NAME = 'report_signoffs' THEN
        RAISE EXCEPTION 'immutable report signoff' USING ERRCODE = '55000';
      END IF;
      IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'report identity cannot be deleted' USING ERRCODE = '55000';
      END IF;
      IF NEW.report_key IS DISTINCT FROM OLD.report_key OR NEW.version != OLD.version + 1 THEN
        RAISE EXCEPTION 'report identity/version conflict' USING ERRCODE = '55000';
      END IF;
      IF TG_TABLE_NAME = 'report_authorities' THEN
        IF NEW.source_run_id IS DISTINCT FROM OLD.source_run_id OR
          NEW.artifact_id IS DISTINCT FROM OLD.artifact_id OR
          NEW.published_sha256 IS DISTINCT FROM OLD.published_sha256 THEN
          RAISE EXCEPTION 'immutable published identity' USING ERRCODE = '55000';
        END IF;
      END IF;
      IF TG_TABLE_NAME = 'report_grants' THEN
        IF NEW.principal_id IS DISTINCT FROM OLD.principal_id THEN
          RAISE EXCEPTION 'immutable grant identity' USING ERRCODE = '55000';
        END IF;
      END IF;
      RETURN NEW;
    END $$""",
    "CREATE TRIGGER report_signoffs_immutable BEFORE UPDATE OR DELETE ON report_signoffs "
    "FOR EACH ROW EXECUTE FUNCTION ft_report_record_guard()",
    "CREATE TRIGGER report_authorities_version BEFORE UPDATE OR DELETE ON report_authorities "
    "FOR EACH ROW EXECUTE FUNCTION ft_report_record_guard()",
    "CREATE TRIGGER report_grants_version BEFORE UPDATE OR DELETE ON report_grants "
    "FOR EACH ROW EXECUTE FUNCTION ft_report_record_guard()",
)
