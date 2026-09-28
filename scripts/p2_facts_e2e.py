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
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples"

sys.path.insert(0, str(BACKEND))

from app.config.settings import EnvSettings  # noqa: E402
from app.db.session import (  # noqa: E402
    dispose_engine,
    get_session_factory,
    init_engine,
)
from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict  # noqa: E402
from app.facts.extractor import extract_facts  # noqa: E402
from app.facts.query import query_facts  # noqa: E402
from app.ingest.parser import parse_html_filing  # noqa: E402


async def main() -> None:
    settings = EnvSettings()
    init_engine(settings.database_url)
    factory = get_session_factory()

    async with factory() as session:
        # 每份样本建一个 entity（幂等：按 CIK 找，找不到就建）
        from sqlalchemy import select

        from app.db.models.facts import Entity, Fact, FactGap

        seeded = await seed_metric_dict(session)
        print(f"metric_dict 播种 {seeded} 条")

        total = Counter()
        for path in sorted(SAMPLES.glob("html/*.htm")) + sorted(SAMPLES.glob("html-new/*.htm")):
            # 文档已在库里的才处理（6 份已入库）
            from app.db.models.ingest import Document

            doc = (
                await session.execute(select(Document.doc_id).where(Document.filename == path.name))
            ).scalar_one_or_none()
            if doc is None:
                continue

            entity = (
                await session.execute(select(Entity).where(Entity.name == path.stem))
            ).scalar_one_or_none()
            if entity is None:
                entity = Entity(name=path.stem, market="US")
                session.add(entity)
                await session.flush()

            result = parse_html_filing(path.read_bytes(), filename=path.name)
            candidates, gaps = extract_facts(result.tables, result.blocks)
            report = await commit_facts(
                session, entity_id=entity.entity_id, document_id=doc, candidates=candidates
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
        # 先 flush 再数：session 是 autoflush=False，最后一批 session.add 的
        # fact_gaps 还没进库，不 flush 就 count 会少算一整份样本的量
        # （2026-09-23 实测：nvda 的 109 条缺口就这样被漏数）。
        await session.flush()
        n_facts = (await session.execute(select(Fact))).scalars().all()
        n_gaps = (await session.execute(select(FactGap))).scalars().all()
        print(f"库内 facts {len(n_facts)} 条 / fact_gaps {len(n_gaps)} 条")

        print("\n=== 抽样核对（前 8 条）===")
        for fact in n_facts[:8]:
            print(
                f"  {fact.metric_code:24s} {fact.period_end!s:10s} "
                f"{fact.value_num!s:>12s} unit={fact.unit}/{fact.scale} "
                f"scope={fact.scope} 来源={fact.extractor}/{fact.unit_source} "
                f"坐标=({fact.source_table_ordinal},{fact.source_row},{fact.source_col})"
            )

        print("\n=== 外部真值复核（走 query_facts，P2-2 的端到端验证） ===")
        checks = [
            ("aapl-10k", "total_assets", "359241"),
            ("aapl-10k", "net_income", "112010"),
            ("msft-10k", "total_revenue", "281724"),
            ("baba-20f", "total_assets", "1804227"),
        ]
        for name, code, expect in checks:
            entity = (
                await session.execute(select(Entity).where(Entity.name == name))
            ).scalar_one_or_none()
            if entity is None:
                # 库里没入库该样本（6 份之外的申报）→ 明记 SKIP，不假装通过
                print(f"  SKIP {name:10s} {code:16s} 期望 {expect:>9s} 样本未入库")
                continue
            views = await query_facts(
                session, entity_id=entity.entity_id, metric_code=code, scope="consolidated"
            )
            got = str(views[0].value) if views else None
            print(
                f"  {name:10s} {code:16s} 期望 {expect:>9s} 实得 {got} "
                f"{'OK' if got == expect else '✗'}"
            )
            if views:
                view = views[0]
                print(
                    f"          坐标=({view.source.table_ordinal},{view.source.row},"
                    f"{view.source.col}) scope={view.scope} unit={view.unit}/{view.scale} "
                    f"chunk_id={view.source.chunk_id}（回填未做，见 P2-2 记录）"
                )

        print("\n（本脚本不改库：外层未 commit，退出即 rollback）")
        await session.rollback()

    await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
