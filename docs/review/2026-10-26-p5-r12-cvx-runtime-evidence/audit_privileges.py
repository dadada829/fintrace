"""负责人使用两份限权登录连接，只读核对实际有效权限及唯一登记行。"""

# 固定目录先加入模块路径；仅输出不含凭证的最终状态。
# ruff: noqa: T201

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BASE, OWNER_SID, actor, database_network_only, load, plan, save, url
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


async def audit():
    identity = actor()
    if identity["sid"] != OWNER_SID:
        raise ValueError("须由实际负责人核验权限")
    records = {}
    for kind in ("writer", "reader"):
        engine = create_async_engine(
            url(kind),
            hide_parameters=True,
            connect_args={"server_settings": {"default_transaction_read_only": "on"}},
        )
        try:
            async with engine.connect() as connection:
                actual = (
                    await connection.execute(text("SELECT current_database(),current_user"))
                ).one()
                if tuple(actual) != (plan()["database"], plan()[f"{kind}_role"]):
                    raise ValueError("实际权限审计目标不符")
                row = (
                    await connection.execute(
                        text(
                            "SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication "
                            "FROM pg_roles WHERE rolname=current_user"
                        )
                    )
                ).one()
                if any(row):
                    raise ValueError("实际角色持有越界管理权限")
                grants = list(
                    (
                        await connection.execute(
                            text(
                                "SELECT table_name,privilege_type "
                                "FROM information_schema.role_table_grants "
                                "WHERE grantee=current_user AND table_schema='public' "
                                "ORDER BY table_name,privilege_type"
                            )
                        )
                    ).all()
                )
                wanted = (
                    [("diligence_inputs", "INSERT"), ("diligence_inputs", "SELECT")]
                    if kind == "writer"
                    else [("diligence_inputs", "SELECT")]
                )
                if [tuple(r) for r in grants] != wanted:
                    raise ValueError("实际表权限不等于精确登记清单")
                prohibited = (
                    await connection.execute(
                        text(
                            "SELECT has_table_privilege(current_user,"
                            "'public.diligence_inputs','UPDATE'),"
                            "has_table_privilege(current_user,'public.diligence_inputs','DELETE'),"
                            "has_table_privilege(current_user,'public.runs','INSERT'),"
                            "has_table_privilege(current_user,'public.documents','SELECT')"
                        )
                    )
                ).one()
                if any(prohibited):
                    raise ValueError("存在越界表的有效权限")
                count = await connection.scalar(
                    text("SELECT count(*) FROM public.diligence_inputs")
                )
                if count != 1:
                    raise ValueError("业务登记行数不是唯一一份")
                prepared_by = await connection.scalar(
                    text("SELECT prepared_by FROM public.diligence_inputs")
                )
                producer = load(BASE / "artifacts/registration.json")["actor"]
                if prepared_by != producer["name"] + ";" + producer["sid"]:
                    raise ValueError("真实登记行的准备者不是本次工程身份")
                records[kind] = {
                    "role": actual[1],
                    "management_privileges": list(row),
                    "table_privileges": [list(g) for g in grants],
                    "prohibited_effective_privileges": list(prohibited),
                    "registered_input_count": count,
                    "prepared_by": prepared_by,
                }
        finally:
            await engine.dispose()
    save(
        BASE / "privilege-audit.json",
        {"actor": identity, "database": plan()["database"], "read_only": True, "roles": records},
    )


if __name__ == "__main__":
    loop = asyncio.new_event_loop()
    try:
        with database_network_only():
            loop.run_until_complete(audit())
        print("实际两角色权限严格匹配；登记输入恰为一份，无管理及越界表权限")
    finally:
        loop.close()
