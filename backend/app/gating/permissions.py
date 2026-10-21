"""受信任部署者配置审计权限；API/worker 不执行此模块。

角色必须预先创建，凭据由部署环境分别提供。只修改显式业务 schema 的审计对象，
不创建登录、不修改共享 public 权限、不代替操作系统的密钥/锚点目录隔离。
调用者必须用 engine.begin() 包住整个部署，失败全部回滚。
"""

from __future__ import annotations

import re

from sqlalchemy import text
from sqlalchemy.engine import Connection

FUNCTIONS = (
    "ft_audit_material(text,text,bigint,text,text,jsonb)",
    "ft_audit_logs_guard()",
    "ft_audit_heads_guard()",
    "ft_audit_genesis(text)",
    "ft_audit_append(text,text,text,uuid,uuid,uuid,jsonb,text)",
)
TABLES = ("audit_logs", "audit_heads", "audit_anchor_jobs")


def identifier(value: str) -> str:
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", value) or value.startswith("pg_"):
        raise ValueError("仅接受 63 字节内的小写受管标识符，禁止 pg_ 前缀")
    return f'"{value}"'


def configure_audit_permissions(
    connection: Connection, *, schema: str, owner: str, application: str, anchor: str
) -> None:
    """固定函数路径/权限并授予三方最小权限；不会提交事务。"""
    names = [schema, owner, application, anchor]
    quoted = [identifier(name) for name in names]
    target, writer, app, signer = quoted
    if schema in ("public", "information_schema") or len(set(names)) != 4:
        raise ValueError("必须指定独立业务 schema 和三个不同角色")
    if not connection.in_transaction():
        raise ValueError("权限部署必须在显式事务内执行")
    for role in (owner, application, anchor):
        row = (
            connection.execute(
                text(
                    "SELECT oid, rolsuper, rolcreaterole, rolcreatedb, rolreplication, "
                    "rolbypassrls, rolcanlogin FROM pg_roles WHERE rolname=:role"
                ),
                {"role": role},
            )
            .mappings()
            .one_or_none()
        )
        if (
            row is None
            or any(
                row[key]
                for key in (
                    "rolsuper",
                    "rolcreaterole",
                    "rolcreatedb",
                    "rolreplication",
                    "rolbypassrls",
                )
            )
            or (role == owner and row["rolcanlogin"])
        ):
            raise ValueError("角色缺失、具特权，或函数所有者可登录")
        if connection.scalar(
            text("SELECT EXISTS(SELECT 1 FROM pg_auth_members WHERE member=:oid OR roleid=:oid)"),
            {"oid": row["oid"]},
        ):
            raise ValueError("隔离角色不能继承或授予其他角色成员关系")
        if connection.scalar(
            text(
                "SELECT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname=:schema AND nspowner=:oid) "
                "OR EXISTS(SELECT 1 FROM pg_database "
                "WHERE datname=current_database() AND datdba=:oid) "
                "OR EXISTS(SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname=:schema AND c.relowner=:oid)"
            ),
            {"schema": schema, "oid": row["oid"]},
        ):
            raise ValueError("隔离角色不能拥有业务 schema、表或数据库")
    extension = connection.scalar(
        text(
            "SELECT n.nspname FROM pg_extension e JOIN pg_namespace n ON n.oid=e.extnamespace "
            "WHERE e.extname='pgcrypto'"
        )
    )
    if not isinstance(extension, str):
        raise ValueError("必须先由部署者安装 pgcrypto")
    crypto = identifier(extension)
    # pgcrypto 所在 namespace 必须可信；不通过修改共享 public 来伪造本次隔离。
    for role in (owner, application, anchor):
        if connection.scalar(
            text("SELECT has_schema_privilege(:role,:schema,'CREATE')"),
            {"role": role, "schema": extension},
        ):
            raise ValueError("隔离角色或 PUBLIC 可写 pgcrypto schema，拒绝固定该搜索路径")
    connection.execute(
        text(f"REVOKE ALL ON SCHEMA {target} FROM PUBLIC, {app}, {signer}, {writer}")
    )
    connection.execute(
        text(f"GRANT USAGE ON SCHEMA {target}, {crypto} TO {app}, {signer}, {writer}")
    )
    for table in TABLES:
        relation = f'{target}."{table}"'
        connection.execute(
            text(f"REVOKE ALL ON TABLE {relation} FROM PUBLIC, {app}, {signer}, {writer}")
        )
        columns = connection.scalars(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema=:schema AND table_name=:table ORDER BY ordinal_position"
            ),
            {"schema": schema, "table": table},
        ).all()
        if not columns:
            raise ValueError("审计表缺失")
        column_list = ",".join(identifier(column) for column in columns)
        # 表级 REVOKE 不会清掉历史列级授权，必须显式撤销。
        for privilege in ("SELECT", "INSERT", "UPDATE", "REFERENCES"):
            connection.execute(
                text(
                    f"REVOKE {privilege} ({column_list}) ON {relation} "
                    f"FROM PUBLIC, {app}, {signer}, {writer}"
                )
            )
        connection.execute(text(f"GRANT SELECT ON {relation} TO {app}, {signer}, {writer}"))
    connection.execute(
        text(f"GRANT INSERT ON {target}.audit_logs, {target}.audit_heads TO {writer}")
    )
    connection.execute(
        text(f"GRANT UPDATE (seq,hash,updated_at) ON {target}.audit_heads TO {writer}")
    )
    connection.execute(
        text(
            "GRANT INSERT (chain_id,seq,head_hash,idempotency_key) "
            f"ON {target}.audit_anchor_jobs TO {app}"
        )
    )
    connection.execute(
        text(
            "GRANT UPDATE (anchored_seq,anchored_hash,updated_at) "
            f"ON {target}.audit_heads TO {signer}"
        )
    )
    connection.execute(
        text(
            "GRANT UPDATE (status,signed_at,receipt,error) "
            f"ON {target}.audit_anchor_jobs TO {signer}"
        )
    )
    for signature in FUNCTIONS:
        function = f"{target}.{signature}"
        connection.execute(
            text(f"REVOKE ALL ON FUNCTION {function} FROM PUBLIC, {app}, {signer}, {writer}")
        )
        # 所有 helper 都固定路径，避免 invoker/helper 间再次引入可写 namespace。
        connection.execute(
            text(
                f"ALTER FUNCTION {function} SET search_path "
                f"TO pg_catalog, {target}, {crypto}, pg_temp"
            )
        )
        connection.execute(text(f"ALTER FUNCTION {function} OWNER TO {writer}"))
        # 重部署时 owner 已是 writer；前面的 REVOKE 会撤销其自身 EXECUTE，必须显式恢复。
        connection.execute(text(f"GRANT EXECUTE ON FUNCTION {function} TO {writer}"))
    for signature in FUNCTIONS[3:]:
        function = f"{target}.{signature}"
        connection.execute(text(f"ALTER FUNCTION {function} SECURITY DEFINER"))
        connection.execute(text(f"GRANT EXECUTE ON FUNCTION {function} TO {app}"))
