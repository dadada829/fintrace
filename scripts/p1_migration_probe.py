"""在事务内临时 schema 验证 P1 迁移往返，不降级或改写开发库业务数据。"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config.settings import EnvSettings


def main() -> int:
    schema = "p1_migration_" + uuid.uuid4().hex
    config = Config(str(ROOT / "backend/alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "backend/migrations"))
    engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    try:
        with engine.connect() as connection, connection.begin() as transaction:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            connection.execute(text(f'SET LOCAL search_path TO "{schema}", public'))
            config.attributes.update(connection=connection, version_table_schema=schema)
            command.upgrade(config, "head")
            columns = {
                column["name"]
                for column in inspect(connection).get_columns("ingest_jobs", schema=schema)
            }
            if not {"source_data", "owner_token", "event_seq"} <= columns:
                raise RuntimeError("升级后缺少摄取恢复字段")
            if "ingest_events" not in inspect(connection).get_table_names(schema=schema):
                raise RuntimeError("升级后缺少持久事件表")
            command.downgrade(config, "eaf5d156c274")
            if "ingest_events" in inspect(connection).get_table_names(schema=schema):
                raise RuntimeError("降级未移除事件表")
            command.upgrade(config, "head")
            constraints = connection.execute(
                text(
                    "SELECT c.conname, pg_get_constraintdef(c.oid) FROM pg_constraint c "
                    "JOIN pg_namespace n ON n.oid=c.connamespace "
                    "WHERE n.nspname=:schema AND c.conname IN "
                    "('ck_documents_source_kind', 'ck_documents_extractor', 'ck_tables_extractor')"
                ),
                {"schema": schema},
            ).all()
            if len(constraints) != 3 or not all(
                "scanned_pdf" in definition
                if name.endswith("source_kind")
                else "rapidocr" in definition
                for name, definition in constraints
            ):
                raise RuntimeError("OCR 来源 CHECK 与枚举不一致")
            print("P1 migration roundtrip: PASS；升级/降级/再升级与 OCR CHECK 通过。")
            transaction.rollback()
        with engine.connect() as connection:
            remaining = connection.scalar(
                text("SELECT count(*) FROM pg_namespace WHERE nspname=:schema"),
                {"schema": schema},
            )
            if remaining:
                raise RuntimeError("临时 schema 未回滚")
        print("ROLLBACK: PASS；临时 schema 不存在，未降级开发库。")
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
