"""ADR-0064：稳定主体标识和独立、可恢复的上传事实作业。"""

from alembic import op

revision = "20261026_1200_upload_facts"
down_revision = "20261022_1200_report_export"
branch_labels = None
depends_on = None

# 冻结 SQL；迁移不依赖后续 ORM 定义。
STATEMENTS = (
    """CREATE TABLE entity_identifiers (
    namespace VARCHAR(16) NOT NULL,
    value VARCHAR(32) NOT NULL,
    entity_id UUID NOT NULL,
    CONSTRAINT pk_entity_identifiers PRIMARY KEY (namespace, value),
    CONSTRAINT uq_entity_identifier_binding UNIQUE (namespace, value, entity_id),
    CONSTRAINT ck_entity_identifiers_ck_entity_identifier_namespace CHECK (namespace IN
        ('sec-cik','cn-sse','cn-szse','cn-bse')),
    CONSTRAINT ck_entity_identifiers_ck_entity_identifier_value CHECK ((namespace = 'sec-cik'
        AND value ~ '^[1-9][0-9]{0,9}$') OR (namespace <> 'sec-cik' AND value ~ '^[0-9]{6}$' AND
        value <> '000000')),
    CONSTRAINT fk_entity_identifiers_entity_id_entities FOREIGN KEY(entity_id) REFERENCES
        entities (entity_id)
)""",
    """CREATE TABLE fact_production_jobs (
    job_id UUID NOT NULL,
    doc_id UUID NOT NULL,
    producer_version VARCHAR(64) NOT NULL,
    producer_sha256 VARCHAR(64) NOT NULL,
    source_file_sha256 VARCHAR(64) NOT NULL,
    source_snapshot JSONB NOT NULL,
    source_snapshot_sha256 VARCHAR(64) NOT NULL,
    issuer_evidence JSONB NOT NULL,
    entity_id UUID,
    entity_namespace VARCHAR(16),
    entity_value VARCHAR(32),
    status VARCHAR(24) NOT NULL,
    reason VARCHAR(256),
    attempt INTEGER NOT NULL,
    event_seq INTEGER NOT NULL,
    owner_token VARCHAR(36),
    confirmation JSONB,
    result JSONB,
    error VARCHAR(256),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    finished_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT pk_fact_production_jobs PRIMARY KEY (job_id),
    CONSTRAINT fk_fact_job_identity_binding FOREIGN KEY(entity_namespace, entity_value,
        entity_id) REFERENCES entity_identifiers (namespace, value, entity_id),
    CONSTRAINT uq_fact_job_document_version UNIQUE (doc_id, producer_version),
    CONSTRAINT ck_fact_production_jobs_ck_fact_job_status CHECK (status IN
        ('pending','awaiting_entity','running','succeeded','failed')),
    CONSTRAINT ck_fact_production_jobs_ck_fact_job_attempt CHECK (attempt >= 0),
    CONSTRAINT ck_fact_production_jobs_ck_fact_job_binding CHECK ((entity_id IS NULL AND
        entity_namespace IS NULL AND entity_value IS NULL) OR (entity_id IS NOT NULL AND
        entity_namespace IS NOT NULL AND entity_value IS NOT NULL)),
    CONSTRAINT fk_fact_production_jobs_doc_id_documents FOREIGN KEY(doc_id) REFERENCES documents
        (doc_id) ON DELETE CASCADE,
    CONSTRAINT fk_fact_production_jobs_entity_id_entities FOREIGN KEY(entity_id) REFERENCES
        entities (entity_id)
)""",
    """CREATE TABLE fact_production_events (
    job_id UUID NOT NULL,
    event_id INTEGER NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_fact_production_events PRIMARY KEY (job_id, event_id),
    CONSTRAINT ck_fact_production_events_ck_fact_production_event_positive CHECK (event_id > 0),
    CONSTRAINT fk_fact_production_events_job_id_fact_production_jobs FOREIGN KEY(job_id)
        REFERENCES fact_production_jobs (job_id) ON DELETE CASCADE
)""",
)


def upgrade() -> None:
    for statement in STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    op.execute("DROP TABLE fact_production_events")
    op.execute("DROP TABLE fact_production_jobs")
    op.execute("DROP TABLE entity_identifiers")
