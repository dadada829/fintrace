#!/usr/bin/env python
"""端到端摄取链路实测：真实年报 → 解析/切片落库 → 向量化 → 近邻检索验证。

这是**链路验证脚本**，不是正式的摄取任务编排器。P1 的 `POST /documents` 接口
与后台任务（ingest_jobs 驱动、SSE 进度）尚未开工（ROADMAP P1/P4），在那之前
"让真实年报走一遍生产代码路径"由本脚本承担。它组合的都是生产模块，自己不做
任何解析或编码逻辑 —— 脚本里出现"另一套解析"是本项目反复强调的禁区。

三个阶段（默认全部执行，可单独跳过）：

1. ingest   读样本（backend/var/samples/{html,html-new}/{key}.htm）→ `parse_document` →
   `store_document` 事务落库（幂等：同内容重跑命中已有文档，不会重复写入）。
2. embed    挑待向量化切片（anti-join，断点续跑的正式入口）→ 按批调云端
   embedding（.env 的 FINTRACE_EMBEDDING_*，同 config.yaml）→ upsert
   `chunk_embeddings`。**每批独立 commit**：免费额度/限流/网络中断都可能
   打断长任务，能续跑是硬需求（ADR-0019）。
3. verify   各表计数 + 用一个真实问题做 HNSW 近邻检索（全库 top-8 + 本文档内
   top-5，命中带来源文档与切片类型），人工核对命中切片是不是"该被检索到的
   那一条"—— 数字对不对要人看文本，脚本只负责把证据打出来。

用法：
    python scripts/run_ingest.py                      # aapl 全链路（含向量化）
    python scripts/run_ingest.py --sample tsla-10k    # 换样本
    python scripts/run_ingest.py --stage ingest       # 只跑解析落库
    python scripts/run_ingest.py --stage verify       # 只做计数 + 近邻验证
    python scripts/run_ingest.py --max-vectors 100    # 先向量化前 100 条试跑
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

# Windows 控制台默认 GBK：命中片段里出现 GBK 无法编码的字符（如 U+2022 •）
# 会让 print 直接抛 UnicodeEncodeError，把成功的验证误判成失败（amzn 实测）。
# 统一改走 UTF-8 + replace：验证脚本决不能因打印问题改变退出码。
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
# 样本分布在两代下载目录（p1_fetch_samples → html/，后来的补充样本 → html-new/）
SAMPLE_DIRS = (
    BACKEND / "var" / "samples" / "html",
    BACKEND / "var" / "samples" / "html-new",
)


def find_sample(key: str) -> Path | None:
    for directory in SAMPLE_DIRS:
        path = directory / f"{key}.htm"
        if path.exists():
            return path
    return None


def known_samples() -> list[str]:
    keys: set[str] = set()
    for directory in SAMPLE_DIRS:
        keys.update(p.stem for p in directory.glob("*.htm"))
    return sorted(keys)

sys.path.insert(0, str(BACKEND))

# 验证问题刻意选"资产负债表第一行数字"这一类事实查询：
# 命中应该是 balance_sheet 的 Total assets 行片，相似度显著高于正文段落。
DEFAULT_QUERY = "What were Apple's total assets at the end of fiscal year 2024?"

LINE = "-" * 100

if TYPE_CHECKING:
    from app.embed.client import EmbeddingClient


async def stage_ingest(data: bytes, filename: str) -> uuid.UUID | None:
    """解析 + 落库。返回 doc_id；命中幂等去重时 created=False。

    引擎由调用方（`_run`）初始化：这里如果再 init 一次会**重建**引擎，
    旧连接池的连接没人 dispose（静默泄漏）。
    """
    from app.db.session import session_scope
    from app.ingest import parse_document
    from app.ingest.store import store_document

    result = parse_document(data, filename=filename)
    print(
        f"解析完成：tables={len(result.tables)} blocks={len(result.blocks)} "
        f"source_kind={result.source_kind}"
    )
    started = time.perf_counter()
    async with session_scope() as session:
        outcome = await store_document(session, data=data, result=result, filename=filename)
    elapsed = time.perf_counter() - started
    print(
        f"{'落库（新文档）' if outcome.created else '命中幂等去重（未写入）'}"
        f"：doc_id={outcome.doc_id}\n"
        f"  pages={outcome.n_pages} tables={outcome.n_tables} cells={outcome.n_cells} "
        f"chunks={outcome.n_chunks} blocks={outcome.n_blocks}  耗时 {elapsed:.1f}s",
        flush=True,
    )
    return outcome.doc_id



async def _resolve_doc_id(data: bytes) -> uuid.UUID | None:
    """按内容哈希反查已落库的 doc_id（ingest 阶段跳过时的入口）。"""
    from sqlalchemy import select

    from app.db.models.ingest import Document
    from app.db.session import session_scope
    from app.ingest.store import content_hash

    async with session_scope() as session:
        return await session.scalar(
            select(Document.doc_id).where(Document.file_hash == content_hash(data))
        )


async def stage_embed(doc_id: uuid.UUID, *, model: str, max_vectors: int) -> None:
    """向量化该文档的待办切片。每批一个 commit，进度即时落盘（可中断续跑）。"""
    from app.db.session import session_scope
    from app.embed.store import build_embedding_rows, select_pending_chunks, upsert_embeddings

    client = _embedding_client()
    print(
        f"向量化：model={client.model} dim={client.dim} "
        f"batch_size={client.batch_size} base_url={client.base_url}"
    )
    started = time.perf_counter()
    done = 0
    tokens = 0
    # 每批显式 commit：这批完成了就是完成了，中断后 anti-join 自动跳过已写的
    async with session_scope() as session:
        while True:
            if max_vectors and done >= max_vectors:
                print(f"已达到 --max-vectors={max_vectors}，停止（重跑本脚本即续跑）", flush=True)
                break
            limit = client.batch_size if not max_vectors else min(
                client.batch_size, max_vectors - done
            )
            pending = await select_pending_chunks(session, model=model, doc_id=doc_id, limit=limit)
            if not pending:
                break
            batch_started = time.perf_counter()
            encoded = await client.embed_texts([text for _, text in pending])
            rows = build_embedding_rows(
                [chunk_id for chunk_id, _ in pending], encoded.vectors, model=model
            )
            await upsert_embeddings(session, rows)
            await session.commit()
            done += len(rows)
            tokens += encoded.prompt_tokens
            print(
                f"  batch {encoded.batches}: +{len(rows)} 向量（累计 {done}，"
                f"prompt_tokens {encoded.prompt_tokens}，"
                f"本批 {time.perf_counter() - batch_started:.1f}s）",
                flush=True,
            )
    print(
        f"向量化完成：{done} 条，prompt_tokens 累计 {tokens}，"
        f"耗时 {time.perf_counter() - started:.1f}s"
    )


async def stage_verify(doc_id: uuid.UUID | None, *, query: str) -> int:
    """计数 + 近邻检索。返回非零表示"没有任何向量"，verify 无从进行。

    多样本库（当前 6 份申报）里"全库 top-1"完全可能是别家公司的相似段落，
    所以命中必须显示**来源文档**；同时用 doc_id 圈定再查一次本文档内 top-k ——
    前者看链路通不通，后者看"答案在这份年报里能不能被找到"。闸门以本文档内
    top-1 为准（doc_id 缺失时退化为全库 top-1）。
    """
    from sqlalchemy import func, select

    from app.db.models.chunk_embeddings import ChunkEmbedding
    from app.db.models.chunks import Chunk
    from app.db.session import session_scope
    from app.embed.store import nearest_chunks

    async with session_scope() as session:
        doc_count = (await session.scalar(select(func.count()).select_from(Chunk))) or 0
        by_type: dict[str, int] = {}
        if doc_id is not None:
            rows = (
                await session.execute(
                    select(Chunk.chunk_type, func.count())
                    .where(Chunk.doc_id == doc_id)
                    .group_by(Chunk.chunk_type)
                )
            ).all()
            by_type = {str(kind): n for kind, n in rows}
        print(
            f"chunks 全库 {doc_count} 条"
            + (f"；本文档分布 {by_type}" if doc_id is not None else "")
        )

        client = _embedding_client()
        model = client.model
        emb_count = (await session.scalar(select(func.count()).select_from(ChunkEmbedding))) or 0
        print(f"chunk_embeddings 全库 {emb_count} 条（model={model}）")
        if emb_count == 0:
            print("没有向量可验证 —— 先跑 embed 阶段")
            return 1

        encoded = await client.embed_texts([query])
        vector = encoded.vectors[0]
        neighbours = await nearest_chunks(session, vector, limit=8, model=model)
        sources = await _chunk_sources(session, [n.chunk_id for n in neighbours])
        scoped: list = []
        scoped_sources: dict = {}
        if doc_id is not None:
            scoped = await nearest_chunks(session, vector, limit=5, model=model, doc_id=doc_id)
            scoped_sources = await _chunk_sources(session, [n.chunk_id for n in scoped])

    _print_neighbours(neighbours, sources, f"\n检索验证（全库 top-8）：{query!r}")
    gate = neighbours
    if scoped:
        _print_neighbours(scoped, scoped_sources, "本文档内 top-5（按 doc_id 圈定）")
        gate = scoped
    top = gate[0]
    # 经验阈值（不是硬闸门）：事实型问题与目标切片的相似度应明显高于 0.5。
    # 它只是"这条链路在语义上没有断"的快速信号；真正的召回评测是 P3 的活。
    ok = top.similarity >= 0.5
    print(f"  顶部相似度 {top.similarity:.4f}（阈值 0.5）→ {'PASS' if ok else 'SUSPECT'}")
    return 0 if ok else 1


async def _chunk_sources(
    session, chunk_ids: list[uuid.UUID]
) -> dict[uuid.UUID, tuple[str, str]]:
    """chunk_id → (来源申报文件名, 切片类型)。命中属于哪份文档必须可见。"""
    from sqlalchemy import select

    from app.db.models.chunks import Chunk
    from app.db.models.ingest import Document

    if not chunk_ids:
        return {}
    rows = (
        await session.execute(
            select(Chunk.chunk_id, Document.filename, Chunk.chunk_type)
            .join(Document, Document.doc_id == Chunk.doc_id)
            .where(Chunk.chunk_id.in_(chunk_ids))
        )
    ).all()
    return {row[0]: (str(row[1]), str(row[2])) for row in rows}


def _print_neighbours(items: list, sources: dict, title: str) -> None:
    """打印命中清单：相似度 + 来源文档 + 切片类型 + 文本片段。"""
    print(title)
    for rank, item in enumerate(items, start=1):
        filename, kind = sources.get(item.chunk_id, ("?", "?"))
        snippet = item.text[:96].replace("\n", " ")
        print(f"  {rank}. sim={item.similarity:.4f}  [{filename} {kind}]  {snippet}")


def _database_url() -> str:
    from app.config.settings import EnvSettings

    return EnvSettings().database_url


def _embedding_client() -> EmbeddingClient:
    """与 main.py lifespan / check_embedding.py 同源构造（.env + config.yaml）。"""
    from app.config.loader import load_config_file
    from app.config.settings import EnvSettings, resolve_backend_path
    from app.embed.client import EmbeddingClient

    settings = EnvSettings()
    file_config = load_config_file(resolve_backend_path(settings.config_file))
    embedding_cfg = file_config.embedding
    base_url = settings.embedding_base_url or embedding_cfg.base_url
    model = settings.embedding_model or embedding_cfg.model
    key = settings.embedding_api_key.get_secret_value() if settings.embedding_api_key else None
    if not base_url or not model or not key:
        raise SystemExit(
            "embedding 配置不全：需要 FINTRACE_EMBEDDING_BASE_URL / MODEL / API_KEY（backend/.env）"
        )
    return EmbeddingClient(
        base_url=base_url,
        api_key=key,
        model=model,
        dim=embedding_cfg.dim,
        timeout_s=embedding_cfg.timeout_s,
        batch_size=embedding_cfg.batch_size,
        max_retries=embedding_cfg.max_retries,
    )


def main() -> int:
    # Windows 控制台默认 GBK：切片文本里的 •/★ 等字符会让 print 直接崩掉
    # （amzn-10k 实测：检索验证已 PASS，却在打印第 6 条命中时 UnicodeEncodeError）。
    # 统一切到 UTF-8 + 替换不可编码字符，让"结果打印"永远不会推翻"已成功的验证"。
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="端到端摄取链路实测（真实年报，走生产代码路径）")
    parser.add_argument("--sample", default="aapl-10k", help="样本名（var/samples/html/{key}.htm）")
    parser.add_argument(
        "--stage",
        choices=["all", "ingest", "embed", "verify"],
        default="all",
        help="执行到哪一阶段",
    )
    parser.add_argument("--max-vectors", type=int, default=0, help="最多向量化多少条（0=全部）")
    parser.add_argument("--query", default=DEFAULT_QUERY, help="verify 阶段的检索问题")
    args = parser.parse_args()

    path = find_sample(args.sample)
    if path is None:
        print(f"样本不存在：{args.sample}\n可用样本：{known_samples()}", file=sys.stderr)
        return 2
    data = path.read_bytes()
    print(f"样本：{path.name}（{len(data) / 1024 / 1024:.2f} MB）\n{LINE}", flush=True)

    async def _run() -> int:
        # 整条链路必须跑在**同一个**事件循环里：连接池的连接绑定在首次使用的
        # loop 上，asyncio.run() 每次都建新 loop —— 跨 loop 取连接时 pre_ping
        # 写 socket 直接崩（proactor 报 'NoneType' object has no attribute 'send'）。
        from app.db.session import dispose_engine, init_engine

        init_engine(_database_url())
        try:
            doc_id: uuid.UUID | None = None
            if args.stage in ("all", "ingest"):
                doc_id = await stage_ingest(data, path.name)
            if args.stage == "ingest":
                return 0

            # 只跑 embed/verify 时按内容哈希反查 doc_id（没落过库的样本无从跑起）
            if doc_id is None:
                doc_id = await _resolve_doc_id(data)
                if doc_id is None:
                    print("库中没有这份文档 —— 先跑 ingest 阶段", file=sys.stderr)
                    return 1

            if args.stage in ("all", "embed"):
                print(LINE)
                await stage_embed(
                    doc_id, model=_embedding_client().model, max_vectors=args.max_vectors
                )

            print(LINE)
            return await stage_verify(doc_id, query=args.query)
        finally:
            # 引擎是本脚本建的，在同一个 loop 里清干净，避免进程收尾时连接池
            # 往已关闭的 loop 上写（asyncio 噪音报错）
            await dispose_engine()

    return asyncio.run(_run())


if __name__ == "__main__":
    raise SystemExit(main())


