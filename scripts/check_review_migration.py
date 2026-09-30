"""审查迁移探针：真库预检查、隔离 schema 升降级、可选应用到开发库。"""

from __future__ import annotations

import argparse
import sys
import uuid
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config.settings import EnvSettings

QUERIES = {
    "duplicate_table_ordinals": "SELECT count(*) FROM (SELECT doc_id, ordinal FROM tables "
    "GROUP BY doc_id, ordinal HAVING count(*) > 1) q",
    "duplicate_block_orders": "SELECT count(*) FROM (SELECT doc_id, order_index FROM blocks "
    "GROUP BY doc_id, order_index HAVING count(*) > 1) q",
    "duplicate_intro_chunks": "SELECT count(*) FROM (SELECT table_id FROM chunks "
    "WHERE chunk_type = 'intro' AND table_id IS NOT NULL "
    "GROUP BY table_id HAVING count(*) > 1) q",
    "invalid_facts": "SELECT count(*) FROM facts WHERE scale <= 0 OR confidence < 0 "
    "OR confidence > 1 OR value_num IN ('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) "
    "OR (period_start IS NOT NULL "
    "AND (period_start > period_end OR period_type = 'point_in_time'))",
}


def alembic_config(connection) -> Config:
    config = Config(str(ROOT / "backend/alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "backend/migrations"))
    config.attributes["connection"] = connection
    return config


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="预检查通过后升级当前配置的开发库")
    args = parser.parse_args()
    settings = EnvSettings()
    if args.apply and settings.env == "prod":
        raise SystemExit("生产库不通过本地探针应用迁移")
    url = make_url(settings.database_url).set(drivername="postgresql+psycopg")
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            counts = {name: connection.scalar(text(query)) for name, query in QUERIES.items()}
            print(f"开发库预检查：{counts}")
            if any(counts.values()):
                raise SystemExit("现有数据不满足新约束；保留数据，停止迁移")
        schema = "review_" + uuid.uuid4().hex
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                connection.execute(text(f'CREATE SCHEMA "{schema}"'))
                connection.execute(text(f'SET LOCAL search_path TO "{schema}", public'))
                config = alembic_config(connection)
                config.attributes["version_table_schema"] = schema
                command.upgrade(config, "head")
                present = connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_schema = :schema AND table_name = 'documents'"
                    ),
                    {"schema": schema},
                )
                if present != 1:
                    raise RuntimeError("隔离 schema 未建立自身的 documents 表")
                command.downgrade(config, "-1")
                command.upgrade(config, "head")
                print("隔离 schema：完整升级、最后迁移降级、再次升级通过")
            finally:
                transaction.rollback()
        if args.apply:
            with engine.begin() as connection:
                config = alembic_config(connection)
                command.upgrade(config, "head")
                command.check(config)
                print("开发库：升级与模型一致性检查通过")
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
