"""Report lineage read from PostgreSQL through the structured retrieval entry point."""

from datetime import date
from decimal import Decimal
from time import monotonic

import pytest

from app.api.routers.retrieve import RetrievalDeps, run_evidence_retrieval
from app.api.schemas.retrieve import RetrieveRequest
from app.db.models.facts import Entity, Fact, MetricDict
from app.db.models.ingest import Document, Table, TableCell
from app.ingest.models import Extractor, SourceKind
from app.rag.evaluation import Sufficiency
from tests import test_upload_index_integration as support

factory = support.factory
pytestmark = pytest.mark.integration


@pytest.mark.parametrize("hops", [1, 2])
async def test_persisted_revisions_do_not_mix_in_growth(factory, hops):
    async with factory() as db, db.begin():
        entity = Entity(name="Version boundary fixture")
        original = Document(file_hash="a" * 64, source_kind=SourceKind.HTML_FILING, version=1)
        db.add_all(
            [
                entity,
                original,
                MetricDict(
                    code="total_revenue",
                    name_cn="营业收入",
                    name_en="Revenue",
                    statement="income_statement",
                    period_type="duration",
                ),
                MetricDict(
                    code="gross_profit",
                    name_cn="毛利",
                    name_en="Gross profit",
                    statement="income_statement",
                    period_type="duration",
                ),
            ]
        )
        await db.flush()
        predecessor = original
        if hops == 2:
            predecessor = Document(
                file_hash="c" * 64,
                source_kind=SourceKind.HTML_FILING,
                version=2,
                supersedes_id=original.doc_id,
            )
            db.add(predecessor)
            await db.flush()
        revised = Document(
            file_hash="b" * 64,
            source_kind=SourceKind.HTML_FILING,
            version=hops + 1,
            supersedes_id=predecessor.doc_id,
        )
        independent = Document(file_hash="d" * 64, source_kind=SourceKind.HTML_FILING, version=1)
        db.add_all([revised, independent])
        await db.flush()
        for document, ordinal, metric_code, year, amount in (
            (original, 1, "total_revenue", 2023, "100"),
            (original, 2, "gross_profit", 2024, "45"),
            (revised, 1, "total_revenue", 2024, "130"),
            (independent, 1, "total_revenue", 2025, "156"),
        ):
            table = Table(
                doc_id=document.doc_id,
                ordinal=ordinal,
                extractor=Extractor.HTML_TABLE,
                n_rows=1,
                n_cols=1,
            )
            db.add(table)
            await db.flush()
            cell = TableCell(
                table_id=table.table_id,
                row_idx=0,
                col_idx=0,
                raw_text=amount,
                value_num=Decimal(amount),
            )
            db.add(cell)
            await db.flush()
            db.add(
                Fact(
                    entity_id=entity.entity_id,
                    metric_code=metric_code,
                    scope="consolidated",
                    period_type="duration",
                    period_start=date(year, 1, 1),
                    period_end=date(year, 12, 31),
                    unit="元",
                    scale=1,
                    currency="CNY",
                    value_num=cell.value_num,
                    source_cell_id=cell.cell_id,
                    source_table_ordinal=ordinal,
                    source_row=0,
                    source_col=0,
                )
            )
        entity_id, old_id, new_id = entity.entity_id, original.doc_id, revised.doc_id
        all_versions = list(dict.fromkeys([old_id, predecessor.doc_id, new_id]))
        independent_id = independent.doc_id

    async def answer(query, docs, year, *, metric_code="total_revenue"):
        body = RetrieveRequest(
            query=query,
            allowed_doc_ids=docs,
            entity_id=entity_id,
            metric_code=metric_code,
            scope="consolidated",
            period_type="duration",
            period_start=date(year, 1, 1),
            period_end=date(year, 12, 31),
            currency="CNY",
        )
        return await run_evidence_retrieval(
            RetrievalDeps(factory, None, None), body=body, deadline=monotonic() + 60
        )

    growth = await answer("2024年营业收入同比增长率", all_versions, 2024)
    assert growth.sufficiency is Sufficiency.AMBIGUOUS and not growth.answer_slots
    assert any("不同修订版本" in gap for gap in growth.gaps)
    assert {
        fragment.source_version for item in growth.items for fragment in item.source_fragments
    } == {1, hops + 1}

    formula = await answer("2024年毛利率是多少", all_versions, 2024, metric_code="gross_margin")
    assert formula.sufficiency is Sufficiency.AMBIGUOUS and not formula.answer_slots
    assert any("不同修订版本" in gap for gap in formula.gaps)

    if hops == 2:
        partial = await answer("2024年营业收入同比增长率", [old_id, new_id], 2024)
        assert partial.sufficiency is Sufficiency.AMBIGUOUS and not partial.answer_slots
        assert any("无法完整核实" in gap for gap in partial.gaps)
        assert str(predecessor.doc_id) not in repr(partial)

    independent_growth = await answer(
        "2025年营业收入同比增长率", [*all_versions, independent_id], 2025
    )
    assert independent_growth.sufficiency is Sufficiency.SUFFICIENT
    assert [slot.value for slot in independent_growth.answer_slots] == [Decimal("0.2")]

    for doc_id, year, value in ((old_id, 2023, "100"), (new_id, 2024, "130")):
        direct = await answer("营业收入是多少", [doc_id], year)
        assert direct.sufficiency is Sufficiency.SUFFICIENT
        assert [slot.value for slot in direct.answer_slots] == [Decimal(value)]
