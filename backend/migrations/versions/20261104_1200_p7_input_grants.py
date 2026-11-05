"""P7 创建前置：已登记输入的当前主体授权与服务端预算天花板。

输入内容仍在 `diligence_inputs`（不可变引用）；本表只追加创建授权和上限。
没有授权行时 fail-closed，不能仅凭 input_sha256 创建 run。
"""
from alembic import op

revision = "20261104_1200_p7_input_grants"
down_revision = "20261027_1400_product_budget"
branch_labels = None
depends_on = None

CREATE_TABLE = """
CREATE TABLE diligence_input_grants (
    input_sha256 TEXT NOT NULL,
    principal_id TEXT NOT NULL,
    budget_limits JSONB NOT NULL,
    version INTEGER DEFAULT 1 NOT NULL,
    granted_by TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_diligence_input_grants PRIMARY KEY (input_sha256, principal_id),
    CONSTRAINT fk_diligence_input_grants_input FOREIGN KEY(input_sha256)
        REFERENCES diligence_inputs (sha256) ON DELETE CASCADE,
    CONSTRAINT fk_diligence_input_grants_principal FOREIGN KEY(principal_id)
        REFERENCES governance_principals (principal_id) ON DELETE CASCADE,
    CONSTRAINT ck_diligence_input_grants_version CHECK (version >= 1),
    CONSTRAINT ck_diligence_input_grants_dimensions CHECK (
        jsonb_typeof(budget_limits) = 'object'
        AND budget_limits ? 'tokens' AND budget_limits ? 'tool_calls'
        AND budget_limits ? 'replans'
    ),
    CONSTRAINT ck_diligence_input_grants_values CHECK (
        jsonb_typeof(budget_limits->'tokens') = 'string'
        AND jsonb_typeof(budget_limits->'tool_calls') = 'string'
        AND jsonb_typeof(budget_limits->'replans') = 'string'
        AND budget_limits->>'tokens' ~ '^[0-9]+$'
        AND budget_limits->>'tool_calls' ~ '^[0-9]+$'
        AND budget_limits->>'replans' ~ '^[0-9]+$'
    )
)
"""


def upgrade():
    op.execute(CREATE_TABLE)
    op.execute(
        "CREATE INDEX ix_diligence_input_grants_principal "
        "ON diligence_input_grants (principal_id)"
    )


def downgrade():
    op.drop_table("diligence_input_grants")
