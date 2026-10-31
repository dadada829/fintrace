"""新冷库原始源格的写入防线；每例事务回滚，不改业务事实或来源。"""

import asyncio
import json
import sys
import uuid
from dataclasses import asdict, replace
from decimal import Decimal
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.db.models.fact_jobs import FactProductionJob
from app.db.models.facts import Fact, FactGap
from app.facts.committer import commit_facts
from app.facts.extractor import extract_facts
from app.facts.models import Scope
from app.facts.production import producer_digest
from app.facts.source_snapshot import restore_source
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


async def main():
    out = BASE / "source-guards.json"
    if out.exists():
        raise ValueError("不得覆盖验证记录")
    code = producer_digest()
    resources = json.loads(
        (
            ROOT / "backend/var/other-b1-regions-20261031/database-final/resources.json"
        ).read_bytes()
    )
    uploads = {
        r["document_id"]: r
        for r in json.loads((BASE / "database-final/uploads.json").read_bytes())
    }
    assert (
        json.loads((BASE / "database-final/reference-cells.json").read_bytes())[
            "app_sha256"
        ]
        == code
    )
    engine = create_async_engine(resources["writer_url"], hide_parameters=True)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    cases = []
    try:
        async with sessions() as session:
            identity = (
                await session.execute(text("SELECT current_database(),current_user"))
            ).one()
            assert tuple(identity) == (resources["database"], resources["writer_role"])
            before = [
                await session.scalar(select(func.count()).select_from(model))
                for model in (Fact, FactGap)
            ]
        for name, doc_name, ordinal, row, col, metric, amount, missing in (
            (
                "notes-number",
                "wb-2024",
                344,
                16,
                2,
                "goodwill",
                "6",
                "source_column_role",
            ),
            (
                "vie-subset",
                "iq-2024",
                15,
                9,
                7,
                "accounts_receivable_net",
                "2061497",
                "source_column_role",
            ),
            (
                "third-party-subset",
                "wb-2024",
                344,
                7,
                5,
                "accounts_receivable_net",
                "341486",
                "source_scope",
            ),
        ):
            async with sessions() as session:
                job = await session.get(
                    FactProductionJob,
                    uuid.UUID(uploads[doc_name]["processing"]["facts"]["job_id"]),
                )
                assert job.producer_sha256 == code and job.status == "succeeded"
                payload = await session.scalar(
                    select(FactProductionJob.source_snapshot).where(
                        FactProductionJob.job_id == job.job_id
                    )
                )
                parsed = restore_source(payload, job.source_snapshot_sha256)
                candidates, _ = extract_facts(parsed.tables, parsed.blocks)
                anchor_metric = "goodwill" if name == "third-party-subset" else metric
                anchor = next(
                    c
                    for c in candidates
                    if c.source_table_ordinal == ordinal
                    and c.metric_code == anchor_metric
                    and c.period_end.year == 2023
                )
                forged = replace(
                    anchor,
                    metric_code=metric,
                    source_cell=(row, col),
                    value=Decimal(amount),
                    scope=Scope.CONSOLIDATED,
                    label=metric,
                )
                report = await commit_facts(
                    session,
                    entity_id=job.entity_id,
                    document_id=job.doc_id,
                    candidates=[forged],
                )
                await session.flush()
                assert (
                    report.written
                    == report.superseded
                    == report.duplicates
                    == report.rejected_conflicts
                    == report.unresolved_cells
                    == 0
                )
                # Existing extraction gaps may have another reason; inspect the
                # actual guard field instead of counting an unrelated refusal.
                gaps = (
                    await session.scalars(
                        select(FactGap).where(
                            FactGap.document_id == job.doc_id,
                            FactGap.metric_code == metric,
                            FactGap.source_table_ordinal == ordinal,
                            FactGap.source_row == row,
                            FactGap.label == metric,
                        )
                    )
                ).all()
                assert any(missing in (g.missing_fields or []) for g in gaps)
                assert report.gaps == 1
                cases.append(
                    {
                        "case": name,
                        "source": doc_name,
                        "cell": [ordinal, row, col],
                        "guard": missing,
                        "report": asdict(report),
                        "rolled_back": True,
                    }
                )
                await session.rollback()
        async with sessions() as session:
            after = [
                await session.scalar(select(func.count()).select_from(model))
                for model in (Fact, FactGap)
            ]
        assert before == after and code == producer_digest()
        out.write_text(
            json.dumps(
                {
                    "app_sha256": code,
                    "cases": cases,
                    "facts_and_gaps_before": before,
                    "facts_and_gaps_after": after,
                    "status": "passed",
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf8",
        )
        print(
            json.dumps(
                {
                    "status": "passed",
                    "cases": len(cases),
                    "rollback_unchanged": before == after,
                }
            )
        )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
