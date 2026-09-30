#!/usr/bin/env python
"""P2 事实层端到端（一次性，用完即删）：抽取 → 落库 → 抽样核对。

流程：对 `documents` 里的每份申报重新解析（拿 `tables` 与 `blocks`）→
通道 A 抽候选 → Facts Committer 落库 → 抽样核对值、口径、溯源。
全程一个事务，**结束 rollback**（与集成测试同一约定，不给开发库留数据）。
"""

from __future__ import annotations

import asyncio
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples"

sys.path.insert(0, str(BACKEND))

from app.config.settings import EnvSettings
from app.db.models.chunks import Chunk
from app.db.models.facts import Entity, Fact, FactGap
from app.db.models.ingest import Document, Table, TableCell
from app.db.session import (
    dispose_engine,
    get_session_factory,
    init_engine,
)
from app.facts.committer import (
    commit_facts,
    record_extraction_gaps,
    seed_metric_dict,
)
from app.facts.extractor import extract_facts
from app.facts.query import query_facts
from app.ingest.parser import parse_html_filing
from app.ingest.store import store_document


async def persisted_counts(session: AsyncSession) -> dict[str, int]:
    """Count persisted source and fact rows before/after rollback of the probe."""
    models = {
        "documents": Document,
        "tables": Table,
        "table_cells": TableCell,
        "chunks": Chunk,
        "facts": Fact,
        "fact_gaps": FactGap,
    }
    return {
        name: await session.scalar(select(func.count()).select_from(model)) or 0
        for name, model in models.items()
    }


async def main() -> None:
    settings = EnvSettings()
    init_engine(settings.database_url)
    factory = get_session_factory()

    failures: list[str] = []
    try:
        async with factory() as session:
            # 记录事务外基线；结尾 rollback 后逐表复查，确认探针没有留下测试数据。
            baseline = await persisted_counts(session)
            print("事务前持久化行数:", baseline)

            seeded = await seed_metric_dict(session)
            print(f"metric_dict 播种 {seeded} 条")

            total = Counter()
            paths = sorted(SAMPLES.glob("html/*.htm")) + sorted(SAMPLES.glob("html-new/*.htm"))
            for path in paths:
                data = path.read_bytes()
                result = parse_html_filing(data, filename=path.name)
                doc = (
                    await session.execute(
                        select(Document.doc_id).where(Document.filename == path.name)
                    )
                ).scalar_one_or_none()
                if doc is None:
                    # 把缺少的真实样本也走生产摄取写入路径，且和 facts 留在同一个回滚事务。
                    stored = await store_document(
                        session, data=data, result=result, filename=path.name
                    )
                    doc = stored.doc_id
                    total["documents_created"] += int(stored.created)
                    total["document_tables"] += stored.n_tables
                    total["document_cells"] += stored.n_cells
                    total["document_chunks"] += stored.n_chunks
                    print(
                        f"{path.stem:12s} 文档{'新增' if stored.created else '按哈希复用'} "
                        f"tables={stored.n_tables} cells={stored.n_cells} chunks={stored.n_chunks}"
                    )

                entity = (
                    await session.execute(select(Entity).where(Entity.name == path.stem))
                ).scalar_one_or_none()
                if entity is None:
                    entity = Entity(name=path.stem, market="US")
                    session.add(entity)
                    await session.flush()

                candidates, gaps = extract_facts(result.tables, result.blocks)
                report = await commit_facts(
                    session,
                    entity_id=entity.entity_id,
                    document_id=doc,
                    candidates=candidates,
                )
                n_gap_rows = await record_extraction_gaps(
                    session, entity_id=entity.entity_id, document_id=doc, gaps=gaps
                )
                total["written"] += report.written
                total["conflicts"] += report.rejected_conflicts
                total["duplicates"] += report.duplicates
                total["gaps"] += report.gaps
                total["unresolved"] += report.unresolved_cells
                total["extraction_gaps"] += n_gap_rows
                print(f"{path.stem:12s} 候选 {len(candidates):4d} → {report.summary()}")
                print(f"{'':12s} 抽取层缺口 {len(gaps):4d} → 落库 {n_gap_rows:4d} 条")

            print(f"\n合计：{dict(total)}")
            # session 是 autoflush=False；先 flush 才能统计最后一批诊断行。
            await session.flush()
            n_facts = (await session.execute(select(Fact))).scalars().all()
            n_gaps = (await session.execute(select(FactGap))).scalars().all()
            reason_rows = (
                await session.execute(
                    select(FactGap.reason, func.count(FactGap.gap_id))
                    .group_by(FactGap.reason)
                    .order_by(func.count(FactGap.gap_id).desc(), FactGap.reason)
                )
            ).all()
            print(f"事务内 facts {len(n_facts)} 条 / fact_gaps {len(n_gaps)} 条")
            print("fact_gaps 按 reason 聚合:", dict(reason_rows))

            print("\n=== 外部金标准复核（走 query_facts） ===")
            # 每项固定指标、财年、值和源格；结果还必须返回 source_cell 与 row chunk。
            checks = [
                (
                    "aapl-10k",
                    "total_assets",
                    date(2025, 9, 27),
                    "359241",
                    (24, 17, 4),
                    "statement",
                ),
                (
                    "aapl-10k",
                    "net_income",
                    date(2025, 9, 27),
                    "112010",
                    (22, 23, 4),
                    "statement",
                ),
                (
                    "msft-10k",
                    "total_revenue",
                    date(2025, 6, 30),
                    "281724",
                    (23, 11, 3),
                    "statement",
                ),
                # Table 13 是 Parent/VIE 拆分，审计合并主表在 table 25。
                (
                    "baba-20f",
                    "total_assets",
                    date(2025, 3, 31),
                    "1804227",
                    (25, 21, 11),
                    "statement",
                ),
                # JPM 主报表 (table 328) 必须压过早出现的 MD&A/附注候选。
                (
                    "jpm-10k",
                    "noninterest_revenue",
                    date(2024, 12, 31),
                    "84973",
                    (328, 12, 9),
                    "statement",
                ),
                (
                    "jpm-10k",
                    "net_income",
                    date(2025, 12, 31),
                    "57048",
                    (328, 30, 4),
                    "statement",
                ),
                (
                    "jpm-10k",
                    "net_income",
                    date(2024, 12, 31),
                    "58471",
                    (328, 30, 10),
                    "statement",
                ),
                (
                    "jpm-10k",
                    "net_income",
                    date(2023, 12, 31),
                    "49552",
                    (328, 30, 16),
                    "statement",
                ),
            ]
            passed = 0
            for (
                name,
                code,
                period,
                expected,
                expected_cell,
                expected_authority,
            ) in checks:
                entity = (
                    await session.execute(select(Entity).where(Entity.name == name))
                ).scalar_one_or_none()
                if entity is None:
                    message = f"{name} {code} {period}: entity missing"
                    failures.append(message)
                    print(f"  FAIL {message}")
                    continue
                views = await query_facts(
                    session,
                    entity_id=entity.entity_id,
                    metric_code=code,
                    period_end=period,
                    scope="consolidated",
                )
                view = views[0] if views else None
                got = str(view.value) if view else None
                got_cell = (
                    (view.source.table_ordinal, view.source.row, view.source.col) if view else None
                )
                provenance_ok = bool(
                    view
                    and view.source.cell_id is not None
                    and view.source.chunk_id is not None
                    and view.source_authority == expected_authority
                )
                ok = got == expected and got_cell == expected_cell and provenance_ok
                status = "OK" if ok else "FAIL"
                print(
                    f"  {status} {name:10s} {code:24s} {period} "
                    f"expected={expected} actual={got} cell={got_cell} "
                    f"authority={view.source_authority if view else None} "
                    f"cell_id={bool(view and view.source.cell_id)} "
                    f"chunk_id={view.source.chunk_id if view else None}"
                )
                if ok:
                    passed += 1
                else:
                    failures.append(
                        f"{name} {code} {period}: expected value/cell "
                        f"{expected}/{expected_cell}, got {got}/{got_cell}, "
                        f"source_ok={provenance_ok}, authority="
                        f"{view.source_authority if view else None}, "
                        f"expected_authority={expected_authority}"
                    )
            print(f"金标准查询：{passed}/{len(checks)} passed；failures={len(failures)}")

            # 退出前显式回滚，随后在新事务里复核持久化行数没有变化。
            await session.rollback()
            after = await persisted_counts(session)
            print("回滚后持久化行数:", after)
            if after != baseline:
                failures.append(f"rollback row counts changed: before={baseline}, after={after}")
            print("（本脚本不改库：外层事务已 rollback）")
    finally:
        await dispose_engine()

    if failures:
        print("验收失败:")
        for failure in failures:
            print(" -", failure)
        raise SystemExit(1)
    print("P2 facts database e2e: PASS")


if __name__ == "__main__":
    asyncio.run(main())
