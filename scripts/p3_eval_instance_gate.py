#!/usr/bin/env python3
"""P3 评测实例 G1 门探针（2026-10-06 启动检查单 §二：实例身份 + schema 就绪）。

用法（必须显式提供评测库 DSN；本探针**不允许**缺省回落 EnvSettings——
那是共享开发库的目标，回落即误伤）：

    export FINTRACE_GATE_DATABASE_URL='<显式评测库 DSN，不写入版本库>'
        backend/.venv/Scripts/python.exe scripts/p3_eval_instance_gate.py \
        --expect-revision 20261005_1200_p3_blocks_anchor

检查分四组，全部真实读库，失败即非零退出：
1. **目标身份 allowlist**：DSN 的 host/port/database 必须等于登记的评测实例；
   开发目标（共享库 :5432/postgres、容器 fintrace-postgres 对应的默认配置）
   一律拒绝，防止把迁移/探针打到开发库；
2. **迁移状态**：alembic_version 等于登记 revision；documents/chunks/
   chunk_embeddings 行数为 0（G1 是空库 schema 门，不检查模型数据覆盖）；
3. **P3 锚点对象**：blocks.source_anchor 存在且列注释与迁移 20261005_1200
   逐字一致（注释是 schema 契约，alembic check 会 diff）；
4. **向量层**：chunk_embeddings.embedding 实测 vector(1024)、HNSW 索引
   （vector_cosine_ops, m=16, ef_construction=64）；fts.ft_norm_numbers_v1
   必须是 IMMUTABLE（generated column 前提）。

FTS 细节 golden（生成列表达式、GIN、jiebacfg、写入一致性）由
p3_fts_gate_probe.py 覆盖；本探针不重复断言，只补它不查的实例身份、
revision、锚点注释与向量层。
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

# 登记的评测实例（docs/implementation/2026-10-06-p3-eval-instance-bootstrap.md）。
# 变更实例/端口/库名必须同步修改此处并升版执行记录。
EVAL_ALLOWLIST: tuple[tuple[str, int, str], ...] = (("192.168.100.128", 15432, "fintrace_eval"),)
# 开发目标黑名单：命中即拒绝（双保险，allowlist 已足够，防御显式化）。
DEV_TARGETS: tuple[tuple[str, int, str], ...] = (
    ("192.168.100.128", 5432, "postgres"),
    ("localhost", 5432, "fintrace"),
    ("127.0.0.1", 5432, "fintrace"),
)

# 与 migrations/versions/20261005_1200_p3_blocks_anchor.py 的 COMMENT 逐字一致。
SOURCE_ANCHOR_COMMENT = (
    "HTML 可重放源锚点（完整元素链+链内发射序号，2026-10-05 ADR-0029 §3）；"
    "PDF 块为 NULL（定位走 page+bbox+引文哈希）；存量 HTML 块未回填（无原始 HTML）"
)

RESULTS: list[tuple[str, bool, str]] = []


def _record(name: str, ok: bool, detail: str) -> None:
    RESULTS.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


def check_identity(dsn: str) -> tuple[str, int, str]:
    """allowlist 校验（不连库）：返回解析出的目标身份。"""
    url = make_url(dsn)
    target = (url.host or "", url.port or 5432, url.database or "")
    ok = target in EVAL_ALLOWLIST
    _record(
        "identity_allowlist",
        ok,
        f"target={target} allowlist={list(EVAL_ALLOWLIST)}"
        + ("" if ok else " —— 拒绝：非登记评测实例")
        + ("；命中开发目标黑名单！" if target in DEV_TARGETS else ""),
    )
    return target


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-revision", required=True, help="登记的 Alembic revision")
    args = parser.parse_args()

    dsn = os.environ.get("FINTRACE_GATE_DATABASE_URL", "")
    if not dsn:
        print("FAIL: 未提供 FINTRACE_GATE_DATABASE_URL（不允许回落开发库默认配置）")
        return 2
    target = check_identity(dsn)
    if target not in EVAL_ALLOWLIST:
        print("ABORT: 目标不在评测 allowlist，拒绝连接（不建引擎、不发任何查询）。")
        return 1

    engine = create_async_engine(dsn)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    failures = 0
    try:
        async with factory() as session:
            # ---------- 2. 迁移状态 ----------
            rev = (
                (await session.execute(text("SELECT version_num FROM alembic_version")))
                .scalars()
                .all()
            )
            ok = list(rev) == [args.expect_revision]
            _record(
                "alembic_revision",
                ok,
                f"version_num={list(rev)} expect={args.expect_revision}",
            )
            failures += 0 if ok else 1

            for table, count_query in (
                ("documents", "SELECT count(*) FROM documents"),
                ("chunks", "SELECT count(*) FROM chunks"),
                ("chunk_embeddings", "SELECT count(*) FROM chunk_embeddings"),
            ):
                cnt = (await session.execute(text(count_query))).scalar_one()
                ok = cnt == 0
                _record(f"empty_{table}", ok, f"rows={cnt}（G1 空库门要求 0）")
                failures += 0 if ok else 1

            # ---------- 3. P3 锚点对象 ----------
            col = (
                await session.execute(
                    text(
                        "SELECT a.attname FROM pg_attribute a "
                        "WHERE a.attrelid = 'blocks'::regclass AND a.attname = 'source_anchor' "
                        "AND a.attnum > 0 AND NOT a.attisdropped"
                    )
                )
            ).scalar_one_or_none()
            _record("blocks_source_anchor_column", col == "source_anchor", f"attname={col}")
            failures += 0 if col == "source_anchor" else 1

            comment = (
                await session.execute(
                    text(
                        "SELECT d.description FROM pg_description d "
                        "JOIN pg_class c ON c.oid = d.objoid "
                        "JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum = d.objsubid "
                        "WHERE c.relname = 'blocks' AND a.attname = 'source_anchor'"
                    )
                )
            ).scalar_one_or_none()
            ok = comment == SOURCE_ANCHOR_COMMENT
            _record(
                "blocks_source_anchor_comment",
                ok,
                f"comment={'<逐字一致>' if ok else comment!r}",
            )
            failures += 0 if ok else 1

            # ---------- 4. 向量层 ----------
            ftype = (
                await session.execute(
                    text(
                        "SELECT format_type(a.atttypid, a.atttypmod), a.attnotnull "
                        "FROM pg_attribute a "
                        "WHERE a.attrelid = 'chunk_embeddings'::regclass "
                        "AND a.attname = 'embedding'"
                    )
                )
            ).first()
            ok = ftype is not None and ftype[0] == "vector(1024)" and ftype[1]
            _record(
                "embedding_vector_1024",
                bool(ok),
                f"format_type={ftype[0] if ftype else None} not_null={ftype[1] if ftype else None}",
            )
            failures += 0 if ok else 1

            idx = (
                await session.execute(
                    text(
                        "SELECT indexdef FROM pg_indexes "
                        "WHERE indexname = 'ix_chunk_embeddings_embedding_hnsw'"
                    )
                )
            ).scalar_one_or_none()
            norm = (idx or "").lower().replace("'", "").replace(" ", "")
            ok = (
                idx is not None
                and "usinghnsw" in norm
                and "vector_cosine_ops" in norm
                and "m=16" in norm
                and "ef_construction=64" in norm
            )
            _record("embedding_hnsw_index", bool(ok), str(idx))
            failures += 0 if ok else 1

            vol = (
                await session.execute(
                    text(
                        "SELECT provolatile FROM pg_proc "
                        "WHERE proname = 'ft_norm_numbers_v1' "
                        "AND pronamespace = 'fts'::regnamespace"
                    )
                )
            ).scalar_one_or_none()
            ok = vol in ("i", b"i")
            _record("norm_function_immutable", ok, f"provolatile={vol!r}")
            failures += 0 if ok else 1
    finally:
        await engine.dispose()

    print(f"\n== eval instance gate: {len(RESULTS) - failures}/{len(RESULTS)} passed ==")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
