"""ADR-0061 报告版本授权、不可变签核和逐调用绑定。"""

import sqlalchemy as sa
from alembic import op

revision = "20261022_1200_report_export"
down_revision = "20261020_1930_p6_workflow_tools"
branch_labels = None
depends_on = None

# 冻结 SQL；不依赖未来 ORM 定义。
STATEMENTS = (
    """
    CREATE TABLE report_authorities (
            report_key TEXT NOT NULL,
            source_run_id UUID NOT NULL,
            artifact_id UUID NOT NULL,
            published_sha256 TEXT NOT NULL,
            version INTEGER DEFAULT '0' NOT NULL,
            decision_id UUID,
            CONSTRAINT pk_report_authorities PRIMARY KEY (report_key),
            CONSTRAINT fk_report_authorities_artifact FOREIGN KEY(source_run_id, artifact_id,
    published_sha256) REFERENCES diligence_artifacts (run_id, artifact_id, sha256),
            CONSTRAINT ck_report_authorities_version_nonnegative CHECK (version >= 0),
            CONSTRAINT ck_report_authorities_sha256_format CHECK (published_sha256 ~
    '^[0-9a-f]{64}$'),
            CONSTRAINT uq_report_authorities_source_run_id UNIQUE (source_run_id),
            CONSTRAINT fk_report_authorities_source_run_id_diligence_publications FOREIGN
    KEY(source_run_id) REFERENCES diligence_publications (run_id)
    )
    """,
    """
    CREATE TABLE report_grants (
            report_key TEXT NOT NULL,
            principal_id TEXT NOT NULL,
            rights JSONB NOT NULL,
            version INTEGER DEFAULT '1' NOT NULL,
            CONSTRAINT pk_report_grants PRIMARY KEY (report_key, principal_id),
            CONSTRAINT ck_report_grants_version_positive CHECK (version >= 1),
            CONSTRAINT ck_report_grants_rights_allowed CHECK (jsonb_typeof(rights) = 'array'
    AND rights <@ '["read","signoff","export"]'::jsonb),
            CONSTRAINT fk_report_grants_report_key_report_authorities FOREIGN KEY(report_key)
    REFERENCES report_authorities (report_key),
            CONSTRAINT fk_report_grants_principal_id_governance_principals FOREIGN
    KEY(principal_id) REFERENCES governance_principals (principal_id)
    )
    """,
    """
    CREATE TABLE report_signoffs (
            decision_id UUID NOT NULL,
            report_key TEXT NOT NULL,
            version INTEGER NOT NULL,
            actor_id TEXT NOT NULL,
            request_id UUID NOT NULL,
            request_sha256 TEXT NOT NULL,
            decision TEXT NOT NULL,
            reason TEXT NOT NULL,
            actor_authorization_version INTEGER NOT NULL,
            grant_version INTEGER NOT NULL,
            policy_version TEXT NOT NULL,
            bytes_sha256 TEXT NOT NULL,
            serialization_version TEXT NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            CONSTRAINT pk_report_signoffs PRIMARY KEY (decision_id),
            CONSTRAINT uq_report_signoffs_report_key_version UNIQUE (report_key, version),
            CONSTRAINT uq_report_signoffs_report_key_decision_id UNIQUE (report_key,
    decision_id),
            CONSTRAINT uq_report_signoffs_actor_id_request_id UNIQUE (actor_id, request_id),
            CONSTRAINT ck_report_signoffs_version_positive CHECK (version >= 1),
            CONSTRAINT ck_report_signoffs_decision_allowed CHECK (decision IN
    ('approve','reject','withdraw')),
            CONSTRAINT fk_report_signoffs_report_key_report_authorities FOREIGN
    KEY(report_key) REFERENCES report_authorities (report_key),
            CONSTRAINT fk_report_signoffs_actor_id_governance_principals FOREIGN KEY(actor_id)
    REFERENCES governance_principals (principal_id)
    )
    """,
    """
    CREATE TABLE report_call_bindings (
            call_id UUID NOT NULL,
            report_key TEXT NOT NULL,
            signoff_id UUID NOT NULL,
            signoff_version INTEGER NOT NULL,
            requester_grant_version INTEGER NOT NULL,
            approver_id TEXT,
            approver_grant_version INTEGER,
            CONSTRAINT pk_report_call_bindings PRIMARY KEY (call_id),
            CONSTRAINT fk_report_call_bindings_signoff FOREIGN KEY(report_key, signoff_id)
    REFERENCES report_signoffs (report_key, decision_id),
            CONSTRAINT fk_report_call_bindings_call_id_tool_calls FOREIGN KEY(call_id)
    REFERENCES tool_calls (call_id),
            CONSTRAINT fk_report_call_bindings_report_key_report_authorities FOREIGN
    KEY(report_key) REFERENCES report_authorities (report_key)
    )
    """,
    """
    ALTER TABLE report_authorities ADD CONSTRAINT fk_report_authorities_decision FOREIGN
    KEY(report_key, decision_id) REFERENCES report_signoffs (report_key, decision_id)
    """,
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
    """
    CREATE TRIGGER report_signoffs_immutable BEFORE UPDATE OR DELETE ON report_signoffs FOR
    EACH ROW EXECUTE FUNCTION ft_report_record_guard()
    """,
    """
    CREATE TRIGGER report_authorities_version BEFORE UPDATE OR DELETE ON report_authorities
    FOR EACH ROW EXECUTE FUNCTION ft_report_record_guard()
    """,
    """
    CREATE TRIGGER report_grants_version BEFORE UPDATE OR DELETE ON report_grants FOR EACH ROW
    EXECUTE FUNCTION ft_report_record_guard()
    """,
)


def upgrade() -> None:
    for statement in STATEMENTS:
        op.execute(sa.text(statement))


def downgrade() -> None:
    connection = op.get_bind()
    for table in ("report_call_bindings", "report_signoffs", "report_grants", "report_authorities"):
        if connection.scalar(sa.text(f"SELECT EXISTS (SELECT 1 FROM {table})")):  # noqa: S608 - 固定表名白名单
            raise RuntimeError("报告授权/签核已有记录，拒绝破坏历史的降级")
    op.drop_constraint("fk_report_authorities_decision", "report_authorities", type_="foreignkey")
    for table in ("report_call_bindings", "report_signoffs", "report_grants", "report_authorities"):
        op.drop_table(table)
    op.execute(sa.text("DROP FUNCTION ft_report_record_guard()"))
