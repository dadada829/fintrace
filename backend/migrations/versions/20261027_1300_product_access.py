"""上传产品：服务端上传授权绑定。"""
from alembic import op

revision = "20261027_1300_product_access"
down_revision = "20261027_1200_upload_index"
branch_labels = None
depends_on = None

def upgrade():
    op.execute('CREATE TABLE product_uploads (\n\tprincipal VARCHAR(128) NOT NULL, \n\tjob_id UUID NOT NULL, \n\tCONSTRAINT pk_product_uploads PRIMARY KEY (principal, job_id), \n\tCONSTRAINT fk_product_uploads_job_id_ingest_jobs FOREIGN KEY(job_id) REFERENCES ingest_jobs (job_id) ON DELETE CASCADE\n)')

def downgrade():
    op.drop_table("product_uploads")
