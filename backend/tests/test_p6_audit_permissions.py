"""部署参数必须在形成 SQL 前拒绝注入、系统对象和角色重合。"""

import pytest

from app.gating.permissions import configure_audit_permissions


class NoDatabaseAccess:
    def in_transaction(self):
        return True

    def execute(self, *args, **kwargs):
        pytest.fail("不安全部署参数不能触达数据库")


@pytest.mark.parametrize(
    "value", ["", "Public", "a;DROP ROLE x", 'a"b', "pg_catalog", "a" * 64, "角色"]
)
def test_invalid_identifier_cannot_reach_database(value):
    with pytest.raises(ValueError):
        configure_audit_permissions(
            NoDatabaseAccess(),
            schema=value,
            owner="audit_owner",
            application="audit_app",
            anchor="audit_anchor",
        )


@pytest.mark.parametrize(
    "schema,owner",
    [("public", "audit_owner"), ("information_schema", "audit_owner"), ("isolated", "audit_app")],
)
def test_shared_schema_and_overlapping_roles_cannot_reach_database(schema, owner):
    with pytest.raises(ValueError):
        configure_audit_permissions(
            NoDatabaseAccess(),
            schema=schema,
            owner=owner,
            application="audit_app",
            anchor="audit_anchor",
        )


def test_deployment_without_transaction_is_rejected():
    class NoTransaction(NoDatabaseAccess):
        def in_transaction(self):
            return False

    with pytest.raises(ValueError, match="事务"):
        configure_audit_permissions(
            NoTransaction(),
            schema="isolated",
            owner="audit_owner",
            application="audit_app",
            anchor="audit_anchor",
        )
