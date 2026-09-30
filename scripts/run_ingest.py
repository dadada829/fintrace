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
   `--rerank` 时追加 P3 两段检索演示：本文档内向量 top-20 作候选集，交
   cross-encoder 重排（ADR-0020），打印重排后顺序与"向量 top-1 vs rerank
   top-1"的位移。候选集实返条数会打印——缺额时 `nearest_chunks` 另打 WARNING。

用法：
    python scripts/run_ingest.py                      # aapl 全链路（含向量化）
    python scripts/run_ingest.py --sample tsla-10k    # 换样本
    python scripts/run_ingest.py --stage ingest       # 只跑解析落库
    python scripts/run_ingest.py --stage verify       # 只做计数 + 近邻验证
    python scripts/run_ingest.py --stage verify --rerank   # 追加二段检索（rerank）
    python scripts/run_ingest.py --max-vectors 100    # 先向量化前 100 条试跑
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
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

# 二段检索的候选集规模默认值（--rerank-candidates 可调）。50 条：A/B 实测
# （docs/reviews/2026-09-20-p3-reranker-ab.md §3）的建议取值——rerank 成本随
# 条数线性涨，而答案片的向量排名在真实案例里最深到 404（GS），50 是成本与
# 召实的折中；不够时调大，或按该文档结论去补第一段检索本身。
RERANK_CANDIDATES = 50

# verify 阶段的两套判定口径（2026-09-21 审查 R-14）。两个阈值都**不是硬闸门**，
# 只是"这条链路在语义上没有断"的快速信号；真正的召回评测是 P3 的活。
# 0.9 取自 A/B 实测里"答案片排第 1"的典型 rerank 分数 0.9990~0.9995，
# P3 评测时按数据重定，别照抄。
VECTOR_VERDICT_THRESHOLD = 0.5
RERANK_VERDICT_THRESHOLD = 0.9

# 每批计量落盘位置（JSONL，只追加）。2026-09-21 优化审查 O-11 第 1 步：
# 向量化的墙钟由服务端决定，而"每批到底花在哪"此前只存在于控制台输出里
# （`EmbeddingResult.elapsed_s` 被调用方丢掉），于是"该加并发还是该调 batch_size"
# 只能靠猜；历史记录里 734.6 s ≈ 4.62 s/批 与今天实测的 0.63~0.81 s/批 差 6.6×，
# 谁也说不清是限速还是服务端慢。落盘后这两个问题都能用数据回答。
DEFAULT_METER_LOG = BACKEND / "var" / "embed-meter.jsonl"


def batch_meter_record(
    *,
    doc_id: uuid.UUID,
    batch_index: int,
    model: str,
    texts: Sequence[str],
    prompt_tokens: int,
    retries: int,
    api_elapsed_s: float,
    db_elapsed_s: float,
    wall_s: float,
    done: int,
    tokens_total: int,
) -> dict[str, object]:
    """一批的计量记录（纯函数：便于测试，也保证字段名不会随手改）。

    `retries` 是分辨"服务端慢"与"服务端限速"的关键：前者每批耗时高但 retries=0，
    后者的耗时里混着退避等待（`EmbeddingResult.retries` 记账，见 embed/client.py）。
    """
    return {
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "doc_id": str(doc_id),
        "batch_index": batch_index,
        "model": model,
        "texts": len(texts),
        "chars": sum(len(text) for text in texts),
        "prompt_tokens": prompt_tokens,
        "retries": retries,
        "api_elapsed_s": round(api_elapsed_s, 3),
        "db_elapsed_s": round(db_elapsed_s, 3),
        "wall_s": round(wall_s, 3),
        "done": done,
        "tokens_total": tokens_total,
    }


def append_meter_record(path: Path, record: Mapping[str, object]) -> None:
    """追加一行 JSON（父目录不存在则建）。落盘失败不打断向量化任务。"""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError as exc:
        print(
            f"  （计量落盘失败：{type(exc).__name__}: {exc}；不影响向量化）",
            file=sys.stderr,
        )


def verdict(*, vector_similarity: float, rerank_score: float | None) -> bool:
    """verify 的通过判定：**有 rerank 分数时只看 rerank 分数**。

    为什么必须是"只看"：重排把向量第 30 条提到第 1，正是二段检索的卖点；
    而那一行的向量相似度完全可能低于向量阈值（2026-09-20 验证记录里 GS 的
    答案行片实测 0.4679 < 0.5）。若判定仍读向量相似度，就会出现"重排成功
    却打印 SUSPECT、返回退出码 1"—— 判定用的量对这次提升完全不敏感。
    没有重排分数时（纯向量路径）保持原语义：向量相似度说话。
    """
    if rerank_score is not None:
        return rerank_score >= RERANK_VERDICT_THRESHOLD
    return vector_similarity >= VECTOR_VERDICT_THRESHOLD


def resolve_scoped_limit(requested: int, *, max_documents: int) -> tuple[int, str | None]:
    """候选规模钳制：返回 (生效值, 提示语或 None)。

    `min` 本身不是问题 —— 重排对超过 max_documents 的候选是**报错不截断**，
    取候选集时就地钳制是必要的。问题在于**静默**：用户传 200 实际用 100，
    过去只在"请求 top-100"的打印里体现。所以钳制必须伴随一句明示的提示。
    """
    effective = min(requested, max_documents)
    if effective >= requested:
        return effective, None
    return effective, (
        f"--rerank-candidates={requested} 超过 rerank.max_documents={max_documents}，"
        f"已钳制到 {effective}（重排不接受超限候选：报错不截断）"
    )


if TYPE_CHECKING:
    from app.embed.client import EmbeddingClient
    from app.rerank.client import RerankClient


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


async def stage_embed(
    doc_id: uuid.UUID, *, model: str, max_vectors: int, meter_log: Path | None = None
) -> None:
    """向量化该文档的待办切片。每批一个 commit，进度即时落盘（可中断续跑）。

    翻页走 keyset 游标（`after=(created_at, chunk_id)`，2026-09-21 R-16）：
    没有它时每批都要全表 anti-join + 排序（实测 22~62 ms/次且不随进度变便宜）。
    中断后重跑脚本时游标从 None 重新开始，已写的批由 anti-join 自动跳过。

    每批追加一行计量到 `meter_log`（默认 `backend/var/embed-meter.jsonl`）：
    批序号 / 条数 / 字符数 / token / **重试次数** / API 耗时 / DB 耗时 / 墙钟，
    这是"要不要加并发、要不要调 batch_size"的裁决依据（O-11 第 1 步）。
    """
    from app.db.session import session_scope
    from app.embed.store import (
        build_embedding_rows,
        select_pending_chunks,
        upsert_embeddings,
    )

    client = _embedding_client()
    print(
        f"向量化：model={client.model} dim={client.dim} "
        f"batch_size={client.batch_size} base_url={client.base_url}"
    )
    meter_path = meter_log if meter_log is not None else DEFAULT_METER_LOG
    print(f"每批计量落盘：{meter_path}")
    started = time.perf_counter()
    done = 0
    tokens = 0
    retries_total = 0
    batch_index = 0
    # 每批显式 commit：这批完成了就是完成了，中断后 anti-join 自动跳过已写的
    async with session_scope() as session:
        cursor: tuple[datetime, uuid.UUID] | None = None
        while True:
            if max_vectors and done >= max_vectors:
                print(
                    f"已达到 --max-vectors={max_vectors}，停止（重跑本脚本即续跑）",
                    flush=True,
                )
                break
            limit = (
                client.batch_size if not max_vectors else min(client.batch_size, max_vectors - done)
            )
            pending = await select_pending_chunks(
                session, model=model, doc_id=doc_id, limit=limit, after=cursor
            )
            if not pending:
                break
            batch_started = time.perf_counter()
            encoded = await client.embed_texts([item.text for item in pending])
            api_elapsed = time.perf_counter() - batch_started
            rows = build_embedding_rows(
                [item.chunk_id for item in pending], encoded.vectors, model=model
            )
            await upsert_embeddings(session, rows)
            await session.commit()
            batch_index += 1
            done += len(rows)
            tokens += encoded.prompt_tokens
            retries_total += encoded.retries
            cursor = (pending[-1].created_at, pending[-1].chunk_id)
            wall_s = time.perf_counter() - batch_started
            append_meter_record(
                meter_path,
                batch_meter_record(
                    doc_id=doc_id,
                    batch_index=batch_index,
                    model=model,
                    texts=[item.text for item in pending],
                    prompt_tokens=encoded.prompt_tokens,
                    retries=encoded.retries,
                    api_elapsed_s=api_elapsed,
                    db_elapsed_s=wall_s - api_elapsed,
                    wall_s=wall_s,
                    done=done,
                    tokens_total=tokens,
                ),
            )
            print(
                f"  batch {batch_index}: +{len(rows)} 向量（累计 {done}，"
                f"prompt_tokens {encoded.prompt_tokens}，"
                f"本批 {wall_s:.1f}s"
                f"（API {api_elapsed:.1f}s / DB {wall_s - api_elapsed:.1f}s）"
                + (f"，重试 {encoded.retries}" if encoded.retries else "")
                + "）",
                flush=True,
            )
    print(
        f"向量化完成：{done} 条，prompt_tokens 累计 {tokens}，"
        f"重试 {retries_total} 次，耗时 {time.perf_counter() - started:.1f}s"
    )
    print(f"计量明细（每批一行 JSON）：{meter_path}")


async def stage_verify(
    doc_id: uuid.UUID | None,
    *,
    query: str,
    rerank: bool = False,
    rerank_candidates: int = RERANK_CANDIDATES,
) -> int:
    """计数 + 近邻检索。返回非零表示"没有任何向量"，verify 无从进行。

    多样本库（当前 6 份申报）里"全库 top-1"完全可能是别家公司的相似段落，
    所以命中必须显示**来源文档**；同时用 doc_id 圈定再查一次本文档内 top-k ——
    前者看链路通不通，后者看"答案在这份年报里能不能被找到"。闸门以本文档内
    top-1 为准（doc_id 缺失时退化为全库 top-1）。

    `rerank=True` 时演示 P3 的两段检索：向量取本文档内 top-N 作候选集，
    交 cross-encoder 重排后输出。候选集规模受 rerank.max_documents 约束
    （超出报错不截断——截断会静默丢掉候选片）；用户在脚本参数里传得更大时
    就地钳制并打印提示（见 `resolve_scoped_limit`）。
    """
    from sqlalchemy import func, select

    from app.db.models.chunk_embeddings import ChunkEmbedding
    from app.db.models.chunks import Chunk
    from app.db.session import session_scope
    from app.embed.store import nearest_chunks

    # 候选集规模：不重排时 5 条够看；重排时取 rerank_candidates（默认 50，
    # 见 RERANK_CANDIDATES 注释），且不得突破 rerank.max_documents 守卫
    rerank_client = _rerank_client() if rerank else None
    scoped_limit, clamp_note = (
        resolve_scoped_limit(rerank_candidates, max_documents=rerank_client.max_documents)
        if rerank
        else (5, None)
    )
    if clamp_note is not None:
        print(f"注意：{clamp_note}")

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
            scoped = await nearest_chunks(
                session, vector, limit=scoped_limit, model=model, doc_id=doc_id
            )
            scoped_sources = await _chunk_sources(session, [n.chunk_id for n in scoped])
            print(
                f"本文档候选集：请求 top-{scoped_limit}，实返 {len(scoped)} 条"
                + ("（有缺额！见 WARNING 日志）" if len(scoped) < scoped_limit else "")
            )

    _print_neighbours(neighbours, sources, f"\n检索验证（全库 top-8）：{query!r}")
    gate = neighbours
    if scoped:
        shown = scoped[:5] if rerank else scoped
        _print_neighbours(shown, scoped_sources, f"本文档内 top-{len(shown)}（按 doc_id 圈定）")
        gate = scoped

    rerank_score: float | None = None
    if rerank and scoped and rerank_client is not None:
        items = await rerank_client.rerank(query, [n.text for n in scoped], top_n=8)
        print(f"\n二段检索（rerank，{rerank_client.model}）top-8：")
        for rank, item in enumerate(items, start=1):
            neighbour = scoped[item.index]
            filename, kind = scoped_sources.get(neighbour.chunk_id, ("?", "?"))
            snippet = neighbour.text[:96].replace("\n", " ")
            print(f"  {rank}. score={item.score:.4f}  [{filename} {kind}]  {snippet}")
        if items:
            vector_top = scoped_sources.get(scoped[0].chunk_id, ("?", "?"))
            rerank_top = scoped_sources.get(scoped[items[0].index].chunk_id, ("?", "?"))
            moved = (
                "相同"
                if items[0].index == 0
                else f"不同（向量第 {items[0].index + 1} 条被提到第 1）"
            )
            print(
                f"  向量 top-1 [{vector_top[0]} {vector_top[1]}] vs "
                f"rerank top-1 [{rerank_top[0]} {rerank_top[1]}]：{moved}"
            )
            gate = [scoped[items[0].index]]
            rerank_score = items[0].score

    vector_similarity = gate[0].similarity
    ok = verdict(vector_similarity=vector_similarity, rerank_score=rerank_score)
    if rerank_score is not None:
        # 两个口径分两行打印，并明确哪一个是判据（R-14）：实测两次运行里
        # rerank 分数 0.9990/0.9995，而判定曾读的向量相似度只有 0.5362/0.5524
        # —— 相差近一倍，判定用的量对重排的提升完全不敏感
        print(f"  向量相似度（参考，向量通道口径）：{vector_similarity:.4f}")
        print(
            f"  rerank 分数（判定，阈值 {RERANK_VERDICT_THRESHOLD}）：{rerank_score:.4f}"
            f" → {'PASS' if ok else 'SUSPECT'}"
        )
    else:
        print(
            f"  顶部相似度 {vector_similarity:.4f}"
            f"（阈值 {VECTOR_VERDICT_THRESHOLD}）→ {'PASS' if ok else 'SUSPECT'}"
        )
    return 0 if ok else 1


async def _chunk_sources(session, chunk_ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[str, str]]:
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


def _rerank_client() -> RerankClient:
    """与 `_embedding_client()` 同源构造（.env + config.yaml）。

    api_key 刻意回退到 embedding 的 key：硅基流动的 rerank 与 embedding 是同一套
    凭证（ADR-0020 实测），少一个必须配的变量就少一个忘配的失效点。
    """
    from app.config.loader import load_config_file
    from app.config.settings import EnvSettings, resolve_backend_path
    from app.rerank.client import RerankClient

    settings = EnvSettings()
    file_config = load_config_file(resolve_backend_path(settings.config_file))
    rerank_cfg = file_config.rerank
    base_url = settings.rerank_base_url or rerank_cfg.base_url
    model = settings.rerank_model or rerank_cfg.model
    key = (
        settings.rerank_api_key.get_secret_value()
        if settings.rerank_api_key
        else (settings.embedding_api_key.get_secret_value() if settings.embedding_api_key else None)
    )
    if not base_url or not model or not key:
        raise SystemExit(
            "rerank 配置不全：需要 FINTRACE_RERANK_BASE_URL / MODEL / API_KEY"
            "（API_KEY 未设时回退 FINTRACE_EMBEDDING_API_KEY，见 backend/.env）"
        )
    return RerankClient(
        base_url=base_url,
        api_key=key,
        model=model,
        timeout_s=rerank_cfg.timeout_s,
        max_documents=rerank_cfg.max_documents,
        max_retries=rerank_cfg.max_retries,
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
    parser.add_argument(
        "--meter-log",
        type=Path,
        default=DEFAULT_METER_LOG,
        help="每批计量落盘的 JSONL 路径（默认 backend/var/embed-meter.jsonl，只追加）",
    )
    parser.add_argument("--query", default=DEFAULT_QUERY, help="verify 阶段的检索问题")
    parser.add_argument(
        "--rerank",
        action="store_true",
        help="verify 阶段追加二段检索：本文档内向量 top-N 交 reranker 重排（ADR-0020）",
    )
    parser.add_argument(
        "--rerank-candidates",
        type=int,
        default=RERANK_CANDIDATES,
        help="二段检索的候选集规模（默认 50；上限 rerank.max_documents）",
    )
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
                    doc_id,
                    model=_embedding_client().model,
                    max_vectors=args.max_vectors,
                    meter_log=args.meter_log,
                )

            print(LINE)
            return await stage_verify(
                doc_id,
                query=args.query,
                rerank=args.rerank,
                rerank_candidates=args.rerank_candidates,
            )
        finally:
            # 引擎是本脚本建的，在同一个 loop 里清干净，避免进程收尾时连接池
            # 往已关闭的 loop 上写（asyncio 噪音报错）
            await dispose_engine()

    return asyncio.run(_run())


if __name__ == "__main__":
    raise SystemExit(main())
