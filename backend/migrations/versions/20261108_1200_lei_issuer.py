"""ESEF 原件使用 LEI 稳定主体标识；CIK 和证券代码保持原边界。"""

from alembic import op

revision = "20261108_1200_lei_issuer"
down_revision = "20261104_1200_p7_input_grants"
branch_labels = None
depends_on = None

_NAMESPACE = "ck_entity_identifiers_ck_entity_identifier_namespace"
_VALUE = "ck_entity_identifiers_ck_entity_identifier_value"


def upgrade() -> None:
    op.execute(f"ALTER TABLE entity_identifiers DROP CONSTRAINT {_NAMESPACE}")
    op.execute(f"ALTER TABLE entity_identifiers DROP CONSTRAINT {_VALUE}")
    op.execute(
        f"ALTER TABLE entity_identifiers ADD CONSTRAINT {_NAMESPACE} "
        "CHECK (namespace IN ('sec-cik','cn-sse','cn-szse','cn-bse','lei'))"
    )
    op.execute(
        f"ALTER TABLE entity_identifiers ADD CONSTRAINT {_VALUE} CHECK ("
        "(namespace = 'sec-cik' AND value ~ '^[1-9][0-9]{0,9}$') OR "
        "(namespace IN ('cn-sse','cn-szse','cn-bse') AND value ~ '^[0-9]{6}$' "
        "AND value <> '000000') OR (namespace = 'lei' AND value ~ '^[A-Z0-9]{18}[0-9]{2}$'))"
    )


def downgrade() -> None:
    # 有 LEI 主体时旧约束会明确拒绝回退；不能静默删除主体或既有作业。
    op.execute(f"ALTER TABLE entity_identifiers DROP CONSTRAINT {_NAMESPACE}")
    op.execute(f"ALTER TABLE entity_identifiers DROP CONSTRAINT {_VALUE}")
    op.execute(
        f"ALTER TABLE entity_identifiers ADD CONSTRAINT {_NAMESPACE} "
        "CHECK (namespace IN ('sec-cik','cn-sse','cn-szse','cn-bse'))"
    )
    op.execute(
        f"ALTER TABLE entity_identifiers ADD CONSTRAINT {_VALUE} CHECK ("
        "(namespace = 'sec-cik' AND value ~ '^[1-9][0-9]{0,9}$') OR "
        "(namespace <> 'sec-cik' AND value ~ '^[0-9]{6}$' AND value <> '000000'))"
    )
