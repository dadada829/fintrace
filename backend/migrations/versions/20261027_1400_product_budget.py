"""上传问答：共同调用预算和有界请求计数。"""
from alembic import op

revision = "20261027_1400_product_budget"
down_revision = "20261027_1300_product_access"
branch_labels = None
depends_on = None

STATEMENTS = ('CREATE TABLE product_model_calls (\n\tcall_id UUID NOT NULL, \n\tprincipal VARCHAR(128) NOT NULL, \n\trole VARCHAR(24) NOT NULL, \n\tmodel VARCHAR(128) NOT NULL, \n\trequest_sha256 VARCHAR(64) NOT NULL, \n\treserved NUMERIC NOT NULL, \n\tactual NUMERIC, \n\tusage JSONB, \n\tstate VARCHAR(32) NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_product_model_calls PRIMARY KEY (call_id)\n)', 'CREATE TABLE product_questions (\n\tquestion_id UUID NOT NULL, \n\tprincipal VARCHAR(128) NOT NULL, \n\trequest_sha256 VARCHAR(64) NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_product_questions PRIMARY KEY (question_id)\n)')

def upgrade():
    for statement in STATEMENTS:
        op.execute(statement)

def downgrade():
    for name in ['product_questions', 'product_model_calls']:
        op.drop_table(name)
