#!/usr/bin/env python
"""向量化配置验证：确认密钥可用、模型存在、维度正确、向量**真的有区分度**。

为什么需要这个脚本，而不是把探活挂进 /readyz：理由与 check_llm.py 完全一致 ——
readiness 探针每隔几秒被调用一次，让探针去发外部 API 请求会让"探针延迟"被外网
抖动决定、对按量计费的服务产生无意义开销、并可能触发对方限流。所以 /readyz 对
embedding 只判"配置是否齐备"（`embedding.probe_on_ready` 默认 false），
"能不能真的调用"属于**显式验证**。

用法：
    python scripts/dev.py embedding                 # 配置 + 模型列表 + 批量向量化 + 语义自检
    python scripts/check_embedding.py --db 8        # 追加：真实切片落库往返 + HNSW 索引可用性

--db N 的语义（探针只读原则，同 health/checks.py 的磁盘检查）：
    挑 N 条**还没有当前模型向量**的切片 → 编码 → upsert 进 chunk_embeddings →
    跑一次余弦近邻 + EXPLAIN → **默认把它写进去的行删掉**（`--keep` 可保留）。
    理由："验证"不该顺手改变数据库状态，否则下次跑评测时"哪些切片有向量"已经
    不是你以为的那个集合了。
"""

from __future__ import annotations

import argparse
import asyncio
import math
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

OK = "\033[32mPASS\033[0m"
FAIL = "\033[31mFAIL\033[0m"
WARN = "\033[33mWARN\033[0m"

_failures: list[str] = []
_warnings: list[str] = []

# 语义自检用的样本：一句"查询" + 一段"应该被它命中"的切片 + 一段无关切片。
# 表格行片的措辞直接取自 ADR-0017 的模板（真实形态，不是编的）。
QUERY = "2023年末合并资产负债表的应收账款是多少？"
RELATED = (
    "资产负债表。ASSETS 下，Accounts receivable：2023 为 1234；2022 为 1100。"
    "常见问法：应收账款 是多少？"
)
UNRELATED = "本公司董事会由九名成员组成，其中独立董事四名，审计委员会由三名独立董事构成。"


def check(name: str, passed: bool, detail: str = "") -> None:
    mark = OK if passed else FAIL
    suffix = f" — {detail}" if detail and not passed else ""
    print(f"  [{mark}] {name}{suffix}")
    if not passed:
        _failures.append(name)


def warn(message: str) -> None:
    _warnings.append(message)
    print(f"  [{WARN}] {message}")


def cosine(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    norm_left = math.sqrt(sum(a * a for a in left))
    norm_right = math.sqrt(sum(b * b for b in right))
    if norm_left == 0 or norm_right == 0:
        return 0.0
    return dot / (norm_left * norm_right)


def check_config(model_cfg, key: str | None) -> None:
    from app.embed.client import EMBEDDING_DIM

    print("1) 配置齐备性")
    check("api_key 已配置", bool(key), "在 backend/.env 中设置 FINTRACE_EMBEDDING_API_KEY")
    check("base_url 已配置", bool(model_cfg.base_url))
    check("model 已配置", bool(model_cfg.model))
    # 维度不是"配置项"而是 schema 契约：改了配置列也不会变（ADR-0019）
    check(
        f"dim 与 EMBEDDING_DIM 一致（{model_cfg.dim}）",
        model_cfg.dim == EMBEDDING_DIM,
        f"config.yaml 是 {model_cfg.dim}，代码里是 {EMBEDDING_DIM}",
    )


def check_models(base_url: str, headers: dict[str, str], model: str) -> None:
    import httpx

    print("\n2) GET /models —— 密钥有效性与模型可用性")
    try:
        response = httpx.get(f"{base_url}/models", headers=headers, timeout=20)
    except httpx.HTTPError as exc:
        check("模型列表请求可达", False, f"{type(exc).__name__}: {exc}")
        return

    check(
        f"HTTP 200（实际 {response.status_code}）",
        response.status_code == 200,
        response.text[:200],
    )
    if response.status_code != 200:
        if response.status_code in (401, 403):
            print("       → 密钥无效或已撤销")
        return

    model_ids = [item.get("id") for item in response.json().get("data", [])]
    if len(model_ids) <= 60:
        print(f"       可用模型: {model_ids}")
    else:
        print(f"       可用模型共 {len(model_ids)} 个（太多，仅列出与本项目相关的）")
        print(f"       含 bge 的: {[m for m in model_ids if 'bge' in str(m).lower()]}")
    check(
        f"配置的模型 {model!r} 在可用列表中",
        model in model_ids,
        f"可用的是 {model_ids}",
    )


def check_embedding_calls(client) -> None:
    """批量编码 + 语义自检。语义那一步才是"向量能用"的证据。"""
    print("\n3) POST /embeddings —— 批量编码、维度、语义区分度")
    texts = [QUERY, RELATED, UNRELATED]
    started = time.perf_counter()
    try:
        result = asyncio.run(client.embed_texts(texts))
    except Exception as exc:  # noqa: BLE001 -- 顶层验证器要把任意客户端失败汇总成检查结果
        check("批量编码请求成功", False, f"{type(exc).__name__}: {exc}")
        return
    elapsed = (time.perf_counter() - started) * 1000

    check(f"返回 {len(texts)} 条向量", len(result.vectors) == len(texts))
    if len(result.vectors) != len(texts):
        return
    check(
        f"每条维度都是 {client.dim}",
        all(len(vector) == client.dim for vector in result.vectors),
        str([len(vector) for vector in result.vectors]),
    )
    norms = [math.sqrt(sum(value * value for value in vector)) for vector in result.vectors]
    check(
        "向量已归一化（L2 范数 ≈ 1）",
        all(abs(norm - 1.0) < 0.01 for norm in norms),
        str([round(norm, 4) for norm in norms]),
    )

    print(
        f"       {elapsed:.0f}ms / {len(texts)} 条（{elapsed / len(texts):.1f}ms 每条）"
        f"   batches={result.batches}  prompt_tokens={result.prompt_tokens}"
    )

    query_vector, related_vector, unrelated_vector = result.vectors
    similarity_related = cosine(query_vector, related_vector)
    similarity_unrelated = cosine(query_vector, unrelated_vector)
    print(f"       cos(查询, 相关切片) = {similarity_related:.4f}")
    print(f"       cos(查询, 无关文本) = {similarity_unrelated:.4f}")
    # 0.05 的间隔是"明显分开"的判据：随机猜的两个 BGE-M3 向量通常在 0.6 上下，
    # 真正相关的会到 0.75+。要的是"排序正确且不接近"，不是绝对阈值。
    check(
        "相关切片比无关文本更接近查询（且差距 ≥ 0.05）",
        similarity_related - similarity_unrelated >= 0.05,
        f"差距只有 {similarity_related - similarity_unrelated:.4f}，向量可能不具区分度",
    )


async def db_roundtrip(*, client, model: str, limit: int, keep: bool) -> None:
    """真实切片：编码 → upsert → 近邻查询 → 索引可用性 → 清理（默认不落数据）。"""
    from pydantic import ValidationError
    from pydantic_settings import SettingsError

    from app.config.settings import EnvSettings
    from app.db.session import dispose_engine, init_engine, session_scope
    from app.embed.store import (
        build_embedding_rows,
        delete_embeddings,
        nearest_chunks,
        select_pending_chunks,
        upsert_embeddings,
    )

    print(f"\n4) 落库往返 —— {limit} 条真实切片（表：chunk_embeddings）")
    try:
        dsn = EnvSettings().database_url
    except (ValidationError, SettingsError) as exc:
        check("读取 FINTRACE_DATABASE_URL", False, f"{type(exc).__name__}: {exc}")
        return

    init_engine(dsn)
    try:
        async with session_scope() as session:
            pending = await select_pending_chunks(session, model=model, limit=limit)
            if not pending:
                warn(
                    '库里没有"还没有该模型向量"的切片 —— 跳过落库往返'
                    "（可能还没有文档，或已全部向量化）"
                )
                return
            chunk_ids = [chunk_id for chunk_id, _ in pending]
            texts = [text_value for _, text_value in pending]
            print(f"       挑到 {len(pending)} 条待向量化切片（anti-join 过滤已有向量）")

            started = time.perf_counter()
            result = await client.embed_texts(texts)
            encode_ms = (time.perf_counter() - started) * 1000
            rows = build_embedding_rows(chunk_ids, result.vectors, model=model)
            written = await upsert_embeddings(session, rows)
            check(f"upsert {written} 行", written == len(pending))
            print(
                f"       编码 {encode_ms:.0f}ms（{encode_ms / len(texts):.1f}ms 每条）"
                f"  prompt_tokens={result.prompt_tokens}"
            )

            # 用第 1 条切片自己的向量去查：命中自己说明"写进去的向量 == 算出来的向量"
            # （距离 ≈ 0）。这是往返保真度的直接证据，而不是"写成功"的自我声明。
            neighbours = await nearest_chunks(session, result.vectors[0], limit=3, model=model)
            check("近邻查询返回结果", bool(neighbours))
            if neighbours:
                check(
                    "top-1 就是被查询的那条切片（向量往返无损）",
                    neighbours[0].chunk_id == chunk_ids[0],
                    f"top-1 是 {neighbours[0].chunk_id}",
                )
                for rank, neighbour in enumerate(neighbours, start=1):
                    preview = neighbour.text[:60].replace("\n", " ")
                    print(f"       #{rank} 相似度 {neighbour.similarity:.4f}  {preview}…")

            await check_index_plan(session, result.vectors[0])

            if keep:
                print("       --keep：保留本次写入的向量（默认会删除）")
            else:
                removed = await delete_embeddings(session, chunk_ids=chunk_ids)
                print(f"       已清理本次写入的 {removed} 行（探针不留状态；--keep 可保留）")
    finally:
        await dispose_engine()


async def check_index_plan(session, vector: list[float]) -> None:
    """HNSW 能不能用：禁用 SeqScan 复验。

    小表上规划器选 Seq Scan 是**正确**的（几行数据顺序扫更便宜），所以正常计划里
    没出现索引不构成缺陷；要回答的是"索引可用吗"，那就把 Seq Scan 关掉再问一次。
    """
    from sqlalchemy import text

    statement = text(
        "EXPLAIN (COSTS OFF) SELECT chunk_id FROM chunk_embeddings "
        "ORDER BY embedding <=> CAST(:vec AS vector) LIMIT 5"
    )
    literal = "[" + ",".join(f"{value:.8f}" for value in vector) + "]"
    plan = [row[0] for row in await session.execute(statement, {"vec": literal})]
    print(f"       EXPLAIN: {plan[0]}")
    await session.execute(text("SET LOCAL enable_seqscan = off"))
    forced_plan = [row[0] for row in await session.execute(statement, {"vec": literal})]
    print(f"       EXPLAIN(禁用 SeqScan): {forced_plan[0]}")
    check(
        "HNSW 索引可用于余弦近邻（禁用 SeqScan 后走索引）",
        any("hnsw" in line for line in forced_plan),
        str(forced_plan[:3]),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="向量化配置验证（真实调用，非探针）")
    parser.add_argument(
        "--db",
        type=int,
        default=0,
        metavar="N",
        help="额外交付：挑 N 条真实切片做落库往返（默认 0 = 只测 API）",
    )
    parser.add_argument("--keep", action="store_true", help="--db 写入的向量保留不删")
    args = parser.parse_args()

    from app.config.loader import load_config_file
    from app.config.settings import EnvSettings, resolve_backend_path
    from app.embed.client import EMBEDDING_DIM, EmbeddingClient

    settings = EnvSettings()
    # 配置与运行期完全同源（.env + config.yaml），不另造一份 ——
    # 否则会出现"脚本通过、服务不通过"这种最耗时的不一致
    file_config = load_config_file(resolve_backend_path(settings.config_file))
    embedding_cfg = file_config.embedding
    base_url = settings.embedding_base_url or embedding_cfg.base_url
    model = settings.embedding_model or embedding_cfg.model
    key = settings.embedding_api_key.get_secret_value() if settings.embedding_api_key else None

    print("向量化配置验证\n")
    print(f"  base_url : {base_url}")
    print(f"  model    : {model}")
    print(f"  dim      : {embedding_cfg.dim}（代码内 EMBEDDING_DIM={EMBEDDING_DIM}）")
    # 只报状态不回显片段（2026-09-21 R-20）：与 /meta/config 的口径一致 ——
    # key 片段没有诊断价值，却会被重定向进 var/*.txt、贴进求助信息
    print(f"  api_key  : {'已配置（不回显）' if key else '（未配置）'}")
    print()

    check_config(embedding_cfg, key)
    if not key:
        return report()

    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    check_models(base_url, headers, model)

    client = EmbeddingClient(
        base_url=base_url,
        api_key=key,
        model=model,
        dim=embedding_cfg.dim,
        timeout_s=embedding_cfg.timeout_s,
        batch_size=embedding_cfg.batch_size,
        max_retries=embedding_cfg.max_retries,
    )
    check_embedding_calls(client)

    if args.db > 0:
        asyncio.run(db_roundtrip(client=client, model=model, limit=args.db, keep=args.keep))
    else:
        print("\n4) 落库往返 —— 跳过（加 --db N 可对真实切片做一次往返验证）")

    return report()


def report() -> int:
    print()
    for message in _warnings:
        print(f"{WARN} {message}")
    if _failures:
        print(f"{FAIL} 验证失败 —— {len(_failures)} 项不通过：")
        for name in _failures:
            print(f"  - {name}")
        return 1
    print("验证通过 —— 密钥可用、模型存在、维度正确、向量具备区分度。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
