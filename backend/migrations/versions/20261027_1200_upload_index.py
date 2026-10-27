"""上传索引 v1：持久作业、事件和调用预留。"""
from alembic import op

revision = "20261027_1200_upload_index"
down_revision = "20261026_1200_upload_facts"
branch_labels = None
depends_on = None

STATEMENTS = ('CREATE TABLE index_jobs (\n\tjob_id UUID NOT NULL, \n\tdoc_id UUID NOT NULL, \n\tidentity VARCHAR(64) NOT NULL, \n\tmanifest JSONB NOT NULL, \n\tstatus VARCHAR(24) NOT NULL, \n\treason VARCHAR(256), \n\towner_token VARCHAR(36), \n\tattempt INTEGER NOT NULL, \n\tevent_seq INTEGER NOT NULL, \n\tprocessed INTEGER NOT NULL, \n\ttotal INTEGER NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_index_jobs PRIMARY KEY (job_id), \n\tCONSTRAINT uq_index_document_identity UNIQUE (doc_id, identity), \n\tCONSTRAINT fk_index_jobs_doc_id_documents FOREIGN KEY(doc_id) REFERENCES documents (doc_id) ON DELETE CASCADE\n)', 'CREATE TABLE index_events (\n\tjob_id UUID NOT NULL, \n\tevent_id INTEGER NOT NULL, \n\tevent_type VARCHAR(64) NOT NULL, \n\tpayload JSONB NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_index_events PRIMARY KEY (job_id, event_id), \n\tCONSTRAINT fk_index_events_job_id_index_jobs FOREIGN KEY(job_id) REFERENCES index_jobs (job_id) ON DELETE CASCADE\n)', 'CREATE TABLE index_batches (\n\tbatch_id UUID NOT NULL, \n\tjob_id UUID NOT NULL, \n\tchunk_ids JSONB NOT NULL, \n\tstate VARCHAR(32) NOT NULL, \n\treserved NUMERIC NOT NULL, \n\tactual NUMERIC, \n\tprompt_tokens INTEGER, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_index_batches PRIMARY KEY (batch_id), \n\tCONSTRAINT fk_index_batches_job_id_index_jobs FOREIGN KEY(job_id) REFERENCES index_jobs (job_id) ON DELETE RESTRICT\n)')

def upgrade():
    for statement in STATEMENTS:
        op.execute(statement)

def downgrade():
    for name in ['index_batches', 'index_events', 'index_jobs']:
        op.drop_table(name)
