"""事实权威度与原始格式；旧行保持 unknown，不猜历史来源。"""

from alembic import op
import sqlalchemy as sa

revision = "b7d2a023f941"
down_revision = "a3f1c0de5b27"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for name in ("source_authority", "source_format"):
        op.add_column("facts", sa.Column(name, sa.String(16), nullable=False, server_default="unknown"))
        op.alter_column("facts", name, server_default=None)


def downgrade() -> None:
    op.drop_column("facts", "source_format")
    op.drop_column("facts", "source_authority")
