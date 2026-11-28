"""Retain distinct reported values for the same XBRL filing identity."""

from alembic import op

revision = "20261124_1900_xbrl_values"
down_revision = "20261117_1200_conversations"
branch_labels = None
depends_on = None

_IDENTITY = (
    "entity_id",
    "concept",
    "period_end",
    "period_start",
    "unit",
    "scale",
    "currency",
    "accession",
)


def upgrade() -> None:
    op.drop_index("uq_xbrl_facts_identity", table_name="xbrl_facts")
    op.create_index(
        "uq_xbrl_facts_identity",
        "xbrl_facts",
        [*_IDENTITY, "value_num"],
        unique=True,
        postgresql_nulls_not_distinct=True,
    )


def downgrade() -> None:
    # Rebuilding the old index fails transactionally if the filing contains
    # disputed observations. Keep both values until the operator resolves them.
    op.drop_index("uq_xbrl_facts_identity", table_name="xbrl_facts")
    op.create_index(
        "uq_xbrl_facts_identity",
        "xbrl_facts",
        list(_IDENTITY),
        unique=True,
        postgresql_nulls_not_distinct=True,
    )
