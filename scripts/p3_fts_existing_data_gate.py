#!/usr/bin/env python3
"""P3 FTS 存量库迁移验证门（ADR-0030 验证计划“存量库迁移”项）。

在**共享开发库**内以隔离 schema + 整体回滚的方式验证存量迁移，不降级开发库：

1. 迁移前盘点 `public.chunks` 实际行数（按 chunk_type 分列）；
2. 隔离 schema 建同形 chunks 表，`INSERT ... SELECT` 灌入**全部真实行**；
3. 应用 FTS 迁移（与干净库同一 revision），记录 ADD COLUMN 表重写耗时；
4. 迁移后核对：行数不变、**逐行** `content_tsv` 与同版本表达式重算值一致
   （“存量派生值全量对照”，件件过，不抽样）；
5. 整体 rollback，不在开发库留任何持久状态。

用法：cd backend && .venv/Scripts/python.exe ../scripts/p3_fts_existing_data_gate.py
"""

from __future__ import annotations

import importlib.util
import time
import uuid
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text

from app.config.settings import EnvSettings

_MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "backend/migrations/versions/20261004_1500_p3_chunk_fts.py"
)


def _load_migration():
    spec = importlib.util.spec_from_file_location("p3_fts_existing_gate", _MIGRATION_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载迁移文件：{_MIGRATION_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    module = _load_migration()
    engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    schema = "p3_existing_" + uuid.uuid4().hex
    failures = 0
    try:
        with engine.connect() as conn, conn.begin() as transaction:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
            conn.execute(text(f'SET LOCAL search_path TO "{schema}"'))
            # 迁移前盘点（真实行数，不用历史盘点代替）
            before = conn.execute(
                text("SELECT chunk_type::text, count(*) FROM public.chunks GROUP BY 1 ORDER BY 1")
            ).all()
            before_total = sum(count for _t, count in before)
            print(f"[盘点] public.chunks {before_total} 行：{[(t, c) for t, c in before]}")
            if before_total <= 0:
                print("[FAIL] 开发库 chunks 为空，存量门失去意义")
                return 1

            conn.execute(
                text(
                    "CREATE TABLE chunks ("
                    "chunk_id uuid PRIMARY KEY, "
                    "doc_id uuid NOT NULL, "
                    "table_id uuid, "
                    "block_id uuid, "
                    "chunk_type text NOT NULL, "
                    "text text NOT NULL, "
                    "row_idx integer, "
                    "min_block_order integer, "
                    "max_block_order integer, "
                    "has_header_path boolean NOT NULL DEFAULT true, "
                    "created_at timestamptz NOT NULL DEFAULT now())"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO chunks (chunk_id, doc_id, table_id, block_id, chunk_type, text, "
                    "row_idx, min_block_order, max_block_order, has_header_path, created_at) "
                    "SELECT chunk_id, doc_id, table_id, block_id, chunk_type, text, "
                    "row_idx, min_block_order, max_block_order, has_header_path, created_at "
                    "FROM public.chunks"
                )
            )
            copied = conn.execute(text("SELECT count(*) FROM chunks")).scalar_one()
            ok = copied == before_total
            print(f"[{'PASS' if ok else 'FAIL'}] 副本行数 {copied} == 源 {before_total}")
            failures += 0 if ok else 1

            with Operations.context(MigrationContext.configure(conn)):
                start = time.monotonic()
                module.upgrade()
                elapsed = time.monotonic() - start
            print(f"[迁移] ADD COLUMN 表重写耗时 {elapsed:.2f}s（{copied} 行）")

            after = conn.execute(text("SELECT count(*) FROM chunks")).scalar_one()
            ok = after == before_total
            print(f"[{'PASS' if ok else 'FAIL'}] 迁移后行数 {after} == 迁移前 {before_total}")
            failures += 0 if ok else 1

            # 存量派生值全量对照：逐行比 content_tsv 与同版本表达式重算值
            mismatched = conn.execute(
                text(
                    "SELECT count(*) FROM chunks "
                    "WHERE content_tsv::text IS DISTINCT FROM ("
                    "to_tsvector('public.jiebacfg'::regconfig, text) || "
                    "to_tsvector('pg_catalog.simple'::regconfig, fts.ft_norm_numbers_v1(text))"
                    ")::text"
                )
            ).scalar_one()
            ok = mismatched == 0
            print(f"[{'PASS' if ok else 'FAIL'}] 逐行派生值对照：{mismatched}/{after} 行不一致")
            failures += 0 if ok else 1

            # 派生值非空（NULL 派生 = 隐性坏行）
            nulls = conn.execute(
                text("SELECT count(*) FROM chunks WHERE content_tsv IS NULL")
            ).scalar_one()
            ok = nulls == 0
            print(f"[{'PASS' if ok else 'FAIL'}] content_tsv 全非空：NULL 行 {nulls}")
            failures += 0 if ok else 1

            # 可检索性检查：全部走**生产构造器**（rag/lexical.py 用 plainto_tsquery，
            # 不是 to_tsquery——后者对中文产出短语 <-> 语义，与生产路径不同）。
            # 数字/英文查真实语料；中文查一条合成行（真实语料是英文申报，没有
            # 中文标签——0 命中会是语料事实而不是检索问题，不能混为一谈）。
            conn.execute(
                text(
                    "INSERT INTO chunks (chunk_id, doc_id, chunk_type, text) "
                    "VALUES (gen_random_uuid(), '00000000-0000-0000-0000-000000000000', "
                    "'text', '营业收入 416,161 百万元 合成校验行')"
                )
            )
            checks = (
                (
                    "数字词项 416161（真实语料）",
                    "SELECT count(*) FROM chunks WHERE content_tsv @@ "
                    "plainto_tsquery('pg_catalog.simple', fts.ft_norm_numbers_v1('416,161'))",
                ),
                (
                    "英文词项 revenue（真实语料）",
                    "SELECT count(*) FROM chunks WHERE content_tsv @@ "
                    "plainto_tsquery('public.jiebacfg', 'revenue')",
                ),
                (
                    "中文词项 营业收入（合成行）",
                    "SELECT count(*) FROM chunks WHERE content_tsv @@ "
                    "plainto_tsquery('public.jiebacfg', '营业收入')",
                ),
            )
            for label, sql in checks:
                hits = conn.execute(text(sql)).scalar_one()
                ok = hits > 0
                print(f"[{'PASS' if ok else 'FAIL'}] GIN 命中 {label}: {hits} 行")
                failures += 0 if ok else 1

            transaction.rollback()

        # 回滚后现场应无残留
        with engine.connect() as conn:
            leftover = conn.execute(
                text("SELECT count(*) FROM pg_namespace WHERE nspname = :n"), {"n": schema}
            ).scalar_one()
            ok = leftover == 0
            print(f"[{'PASS' if ok else 'FAIL'}] 回滚后隔离 schema 已消失（剩 {leftover}）")
            failures += 0 if ok else 1
            fts_left = conn.execute(
                text("SELECT count(*) FROM pg_namespace WHERE nspname = 'fts'")
            ).scalar_one()
            ok = fts_left == 0
            print(f"[{'PASS' if ok else 'FAIL'}] 回滚后 fts schema 未落库（剩 {fts_left}）")
            failures += 0 if ok else 1
    finally:
        engine.dispose()

    status = "PASS" if failures == 0 else "FAIL"
    print(f"\n== existing-data gate: {status}（失败 {failures} 项）==")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
