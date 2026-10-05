#!/usr/bin/env python3
"""P3 FTS 迁移验证门探针（ADR-0030 验证计划；干净库/存量库均可跑）。

用法：
    FINTRACE_GATE_DATABASE_URL=postgresql+asyncpg://postgres:probe@192.168.100.128:5433/postgres \
        .venv/Scripts/python.exe scripts/p3_fts_gate_probe.py

探针分三组，全部真实读库、真实写库（可回滚），失败即非零退出：
1. **catalog 指纹**：stored generated 标志、生成表达式、归一化函数 volatility
   与定义 hash、GIN 索引、扩展版本、jiebacfg 配置位置——同一 revision 在
   不同库必须逐字一致；
2. **归一化契约 golden**：三种真实形态的 token 集合（与 2026-10-04 环境指纹
   探针记录逐字对应）；
3. **写入一致性**：ORM INSERT 不带 content_tsv（编译期断言）+ 写入后自动派生
   + 直接写生成列被数据库拒绝 + UPDATE text 后派生值同步。
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.chunks import Chunk
from app.db.models.ingest import Document
from app.ingest.models import SourceKind

# golden（与 docs/reviews/2026-10-04-p3-env-fingerprint.md §2/§3 逐字对应）
GOLDEN: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("营业收入 416,161 百万元", ("营业", "收入", "416", "161", "416161", "百万元")),
    ("Total revenue 2024", ("total", "revenue", "2024")),
    ("毛利率下降 1,234,567.89 元", ("毛利率", "下降", "234", "567.89", "1234567", "89", "元")),
)

RESULTS: list[tuple[str, bool, str]] = []


def _record(name: str, ok: bool, detail: str) -> None:
    RESULTS.append((name, ok, detail))
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {name}: {detail}")


async def main() -> int:
    url = os.environ.get("FINTRACE_GATE_DATABASE_URL")
    if not url:
        from app.config.settings import EnvSettings

        url = EnvSettings().database_url
    engine = create_async_engine(url)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    failures = 0
    try:
        async with factory() as session:
            # ---------- 1. catalog 指纹 ----------
            row = (
                await session.execute(
                    text(
                        "SELECT attgenerated, attnotnull FROM pg_attribute "
                        "WHERE attrelid = 'chunks'::regclass AND attname = 'content_tsv'"
                    )
                )
            ).first()
            # asyncpg 把 "char" 类型返成 bytes
            ok = row is not None and row[0] in ("s", b"s")
            _record(
                "stored_generated",
                ok,
                f"attgenerated={row[0] if row else None} attnotnull={row[1] if row else None}",
            )
            failures += 0 if ok else 1

            expr = (
                await session.execute(
                    text(
                        "SELECT pg_get_expr(d.adbin, d.adrelid) FROM pg_attrdef d "
                        "JOIN pg_attribute a ON a.attrelid = d.adrelid AND a.attnum = d.adnum "
                        "WHERE a.attrelid = 'chunks'::regclass AND a.attname = 'content_tsv'"
                    )
                )
            ).scalar_one()
            expected_expr = (
                "to_tsvector('public.jiebacfg'::regconfig, text) || "
                "to_tsvector('pg_catalog.simple'::regconfig, fts.ft_norm_numbers_v1(text))"
            )
            # pg_get_expr 会按 search_path 渲染 regconfig 名（public 内渲染成
            # 'jiebacfg'），因此两种限定形态都接受；空白归一后逐段断言
            normalized = " ".join((expr or "").split())
            # pg_get_expr 给整个表达式包了一层括号，剥掉再比
            if normalized.startswith("(") and normalized.endswith(")"):
                normalized = normalized[1:-1].strip()
            expected_bare = expected_expr.replace("public.jiebacfg", "jiebacfg").replace(
                "pg_catalog.simple", "simple"
            )
            parts = [
                "to_tsvector('jiebacfg'::regconfig, text)",
                "||",
                "to_tsvector('simple'::regconfig, fts.ft_norm_numbers_v1(text))",
            ]
            ok = normalized in (" ".join(expected_expr.split()), " ".join(expected_bare.split()))
            ok = ok and all(p in normalized for p in parts)
            _record("generated_expression", ok, normalized[:120])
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
            # asyncpg 把 "char" 类型返成 bytes；两种形态都接受
            ok = vol in ("i", b"i")
            _record("norm_function_immutable", ok, f"provolatile={vol!r}")
            failures += 0 if ok else 1

            fn_hash = (
                await session.execute(
                    text(
                        "SELECT md5(prosrc) FROM pg_proc WHERE proname = 'ft_norm_numbers_v1' "
                        "AND pronamespace = 'fts'::regnamespace"
                    )
                )
            ).scalar_one_or_none()
            ok = fn_hash is not None
            _record("norm_function_hash", ok, f"md5(prosrc)={fn_hash}")
            failures += 0 if ok else 1

            idx = (
                await session.execute(
                    text(
                        "SELECT indexdef FROM pg_indexes WHERE indexname = 'ix_chunks_content_tsv'"
                    )
                )
            ).scalar_one_or_none()
            ok = idx is not None and "using gin" in idx.lower()
            _record("gin_index", bool(ok), str(idx))
            failures += 0 if ok else 1

            exts = (
                await session.execute(
                    text("SELECT extname || ' ' || extversion FROM pg_extension ORDER BY 1")
                )
            ).scalars()
            ext_list = list(exts)
            ok = any("pg_jieba 1.1.1" in e for e in ext_list)
            _record("extensions", ok, "; ".join(ext_list))
            failures += 0 if ok else 1

            cfg = (
                await session.execute(
                    text(
                        "SELECT n.nspname FROM pg_ts_config c "
                        "JOIN pg_namespace n ON n.oid = c.cfgnamespace "
                        "WHERE c.cfgname = 'jiebacfg'"
                    )
                )
            ).scalar_one_or_none()
            ok = cfg == "public"
            _record("jiebacfg_in_public", ok, f"nspname={cfg}")
            failures += 0 if ok else 1

            blk_idx = (
                await session.execute(
                    text(
                        "SELECT indexdef FROM pg_indexes "
                        "WHERE indexname = 'ix_blocks_doc_id_page_no_order_index'"
                    )
                )
            ).scalar_one_or_none()
            ok = blk_idx is not None and "(doc_id,order_index)" in blk_idx.replace(" ", "")
            _record("blocks_index_converged", bool(ok), str(blk_idx))
            failures += 0 if ok else 1

            # ---------- 2. 归一化 golden ----------
            # chunks.doc_id 有 FK：先建一条文档行供 golden 与写入段复用
            doc = Document(
                file_hash="f" * 64,
                filename="gate.docx",
                byte_size=0,
                source_kind=SourceKind.UNKNOWN,
            )
            session.add(doc)
            await session.flush()
            for body, tokens in GOLDEN:
                tsv = (
                    await session.execute(
                        text("SELECT content_tsv::text FROM chunks WHERE text = :b"),
                        {"b": body},
                    )
                ).scalar_one_or_none()
                if tsv is None:
                    await session.execute(
                        text(
                            "INSERT INTO chunks (chunk_id, doc_id, chunk_type, text) "
                            "VALUES (gen_random_uuid(), :d, 'text', :b)"
                        ),
                        {"b": body, "d": doc.doc_id},
                    )
                    await session.flush()
                    tsv = (
                        await session.execute(
                            text("SELECT content_tsv::text FROM chunks WHERE text = :b"),
                            {"b": body},
                        )
                    ).scalar_one()
                missing = [t for t in tokens if f"'{t}'" not in tsv]
                ok = not missing
                _record(
                    f"golden[{body[:18]}…]",
                    ok,
                    f"missing={missing}" if missing else f"tokens ok: {tsv[:80]}",
                )
                failures += 0 if ok else 1

            # ---------- 3. 写入一致性 ----------
            # 3a. ORM INSERT 编译期不带 content_tsv
            from sqlalchemy.dialects import postgresql

            compiled = str(
                Chunk.__table__.insert()
                .values(
                    doc_id="00000000-0000-0000-0000-000000000000", chunk_type="text", text="probe"
                )
                .compile(dialect=postgresql.dialect())
            )
            ok = "content_tsv" not in compiled
            _record("orm_insert_excludes_tsv", ok, "INSERT 语句不含 content_tsv")
            failures += 0 if ok else 1

            chunk = Chunk(doc_id=doc.doc_id, chunk_type="text", text="写入前 营业收入 416,161")
            session.add(chunk)
            await session.flush()
            tsv_before = (
                await session.execute(
                    text("SELECT content_tsv::text FROM chunks WHERE chunk_id = :i"),
                    {"i": chunk.chunk_id},
                )
            ).scalar_one()
            ok = tsv_before is not None and "'416161'" in tsv_before
            _record(
                "orm_write_auto_derives", bool(ok), f"tsv={tsv_before[:60] if tsv_before else None}"
            )
            failures += 0 if ok else 1

            # 3b. 直接写生成列必须被数据库拒绝（SAVEPOINT 隔离失败语句，
            # 不动外层事务——否则前面建的行会被一起回滚）
            rejected = False
            try:
                async with session.begin_nested():
                    await session.execute(
                        text(
                            "INSERT INTO chunks (chunk_id, doc_id, chunk_type, text, "
                            "content_tsv) VALUES (gen_random_uuid(), :d, 'text', 'x', "
                            "to_tsvector('simple', 'x'))"
                        ),
                        {"d": doc.doc_id},
                    )
            except Exception:  # noqa: BLE001 — 期待被拒；异常类型随驱动
                rejected = True
            _record(
                "direct_write_rejected",
                rejected,
                "直接写 content_tsv 被数据库拒绝" if rejected else "竟被接受！",
            )
            failures += 0 if rejected else 1

            # 3c. UPDATE text 后派生值同步
            await session.execute(
                text("UPDATE chunks SET text = :t WHERE chunk_id = :i"),
                {"t": "更新后 归属于母公司股东的净利润 2,345.67 万元", "i": chunk.chunk_id},
            )
            await session.flush()
            tsv_after = (
                await session.execute(
                    text("SELECT content_tsv::text FROM chunks WHERE chunk_id = :i"),
                    {"i": chunk.chunk_id},
                )
            ).scalar_one()
            ok = "'2345'" in tsv_after and "'净利润'" in tsv_after and "'416161'" not in tsv_after
            _record("update_resyncs_tsv", bool(ok), f"tsv={tsv_after[:60] if tsv_after else None}")
            failures += 0 if ok else 1

            await session.rollback()  # 探针写的行全部回滚，不留探针数据
    finally:
        await engine.dispose()

    print(f"\n== gate probe: {len(RESULTS) - failures}/{len(RESULTS)} passed ==")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
