"""在登记新库中复查无竞争主表时的来源层级，不回落默认库。"""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.db.models.facts import Fact, FactGap
from app.facts.committer import commit_facts
from app.facts.models import FactCandidate, PeriodPrecision, PeriodType, Scope, UnitSource
from tests.test_upload_facts_integration import annual, upload
from tests.test_upload_facts_integration import factory as factory

pytestmark = pytest.mark.integration


@pytest.mark.parametrize(
    "metric,heading,body,row,value",
    [
        (
            "research_and_development",
            "STATEMENTS OF OPERATIONS",
            (
                "<tr><td>Research and development</td><td>500</td></tr>"
                "<tr><td>Total stock-based compensation expense</td><td>500</td></tr>"
            ),
            1,
            "500",
        ),
        (
            "total_operating_expenses",
            "STATEMENTS OF OPERATIONS",
            (
                "<tr><td>Costs and Other Deductions</td><td></td></tr>"
                "<tr><td>Operating expenses</td><td>500</td></tr>"
                "<tr><td>Selling, general and administrative expenses</td><td>100</td></tr>"
                "<tr><td>Total Costs and Other Deductions</td><td>600</td></tr>"
            ),
            2,
            "500",
        ),
        (
            "total_assets",
            "BALANCE SHEETS",
            "<tr><td>Total assets at fair value</td><td>500</td></tr>",
            1,
            "500",
        ),
        (
            "accounts_payable",
            "BALANCE SHEETS",
            (
                "<tr><td>Type of Contract</td><td>Balance Sheet Classification</td></tr>"
                "<tr><td>Commodity</td><td>500</td></tr>"
            ),
            2,
            "500",
        ),
        (
            "deferred_revenue",
            "BALANCE SHEETS",
            (
                "<tr><td>Current liabilities</td><td></td></tr>"
                "<tr><td>Deferred revenue</td><td>500</td></tr>"
                "<tr><td>Total current liabilities</td><td>500</td></tr>"
                "<tr><td>Deferred revenue, noncurrent</td><td>700</td></tr>"
            ),
            2,
            "500",
        ),
        (
            "deferred_revenue_current",
            "BALANCE SHEETS",
            (
                "<tr><td>Current liabilities</td><td></td></tr>"
                "<tr><td>Deferred revenue</td><td>500</td></tr>"
                "<tr><td>Total current liabilities</td><td>500</td></tr>"
                "<tr><td>Deferred revenue, noncurrent</td><td>700</td></tr>"
            ),
            4,
            "700",
        ),
    ],
)
async def test_source_partition_is_enforced_without_a_competing_primary(
    factory, metric, heading, body, row, value
):
    extra = (
        f"<h2>CONSOLIDATED {heading}</h2><table><tr><th>USD in millions</th>"
        f"<th>Year Ended December 31, 2023</th></tr>{body}</table>"
    )
    ingest, facts, _, produced = await upload(factory, annual(extra=extra))
    try:
        async with factory() as session:
            before = await session.scalar(select(func.count()).select_from(Fact))
            assert await session.scalar(
                select(func.count())
                .select_from(Fact)
                .where(Fact.metric_code == metric, Fact.period_end == date(2023, 12, 31))
            ) == (1 if metric == "deferred_revenue_current" else 0)
            pit = heading == "BALANCE SHEETS"
            candidate = FactCandidate(
                metric_code=metric,
                value=Decimal(value),
                source_table_ordinal=1,
                source_cell=(row, 1),
                label="Forged full amount outside source partition",
                scope=Scope.CONSOLIDATED,
                period_end=date(2023, 12, 31),
                period_start=None if pit else date(2023, 1, 1),
                period_type=PeriodType.POINT_IN_TIME if pit else PeriodType.DURATION,
                period_precision=PeriodPrecision.EXACT,
                unit="million",
                scale=1000000,
                currency="USD",
                unit_source=UnitSource.TABLE,
            )
            report = await commit_facts(
                session,
                entity_id=produced.entity_id,
                document_id=produced.doc_id,
                candidates=[candidate],
            )
            await session.commit()
            assert report.written == 0 and report.gaps == 1 and report.rejected_conflicts == 0
            assert await session.scalar(select(func.count()).select_from(Fact)) == before
            reason = await session.scalar(
                select(FactGap.reason).where(FactGap.label == candidate.label)
            )
            assert reason and any(word in reason for word in ("组成项", "子集", "边界"))
    finally:
        await ingest.close()
        await facts.close()
