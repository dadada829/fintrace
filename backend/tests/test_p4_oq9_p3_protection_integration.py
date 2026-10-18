"""仅在自有随机 schema 验证摘要协议；不修改任何真实 P3 目标。"""

import psycopg
import pytest
from psycopg import sql
from psycopg.rows import dict_row
from scripts.p4_oq9_fixture import oq9_fixture
from scripts.p4_oq9_p3_protection import table_snapshot

from app.runs.isolation import snapshot_environment

pytestmark = pytest.mark.integration


async def test_server_hash_stream_matches_original_full_json_snapshot():
    async with oq9_fixture() as fixture:
        name = 'audit "quoted 中文'
        fixture.admin_sql(
            sql.SQL("CREATE TABLE {} (value text, detail jsonb, amount double precision)").format(
                sql.Identifier(fixture.read_schema, name)
            )
        )
        fixture.admin_sql(
            sql.SQL(
                "INSERT INTO {} VALUES "
                "('中文', '{{\"x\": [null, 1.25]}}', 1.25),"
                "('中文', '{{\"x\": [null, 1.25]}}', 1.25),"
                "(null, null, 'NaN'), ('quote '' slash \\', '{{}}', 'Infinity')"
            ).format(sql.Identifier(fixture.read_schema, name))
        )
        fixture.admin_sql(
            sql.SQL("GRANT SELECT ON {} TO {}").format(
                sql.Identifier(fixture.read_schema, name), sql.Identifier(fixture.role)
            )
        )
        reference = await snapshot_environment(
            fixture.reader,
            schema_name=fixture.read_schema,
            forbidden_databases=fixture.binding.forbidden_databases,
        )
        url = fixture.reader.kw["bind"].url.set(drivername="postgresql")
        with psycopg.connect(
            url.render_as_string(hide_password=False),
            connect_timeout=5,
            options="-c default_transaction_read_only=on",
            row_factory=dict_row,
        ) as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            actual = table_snapshot(conn, fixture.read_schema, name)
        assert actual["rows"] == 4
        assert actual["p4_table_sha256"] == reference["tables"][name]
