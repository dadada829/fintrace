"""已消费 AAPL 真实续表：真库逻辑格必须追溯至独立金标准的物理原格。"""

import hashlib
import json
import sys
from pathlib import Path

import pytest
from sqlalchemy import select

from app.config.settings import EnvSettings
from app.db.models.facts import Entity
from app.db.models.ingest import Table
from app.db.session import dispose_engine, get_session_factory, init_engine
from app.facts.committer import commit_facts, seed_metric_dict
from app.ingest.continuations import _append
from app.ingest.models import PageData, ParseResult, SourceKind
from app.ingest.store import store_document

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_development_tables import restored_table  # noqa: E402
from scripts.p2_gold_contract import GoldFact  # noqa: E402
from scripts.p2_gold_eval import as_candidate, read_actual, score_case  # noqa: E402

pytestmark = pytest.mark.integration
FIXTURE = (
    ROOT / "backend/tests/fixtures/p2/extension-regressions-v1/pdf-continuation-negative-proof.json"
)


@pytest.mark.parametrize("damage", [None, "missing_column", "negative_row", "non_object"])
@pytest.mark.parametrize("gold_view", ["original", "logical", "wrong_cell"])
async def test_real_continuation_source_projection_and_corrupt_origin(damage, gold_view):
    raw = FIXTURE.read_bytes()
    pair = json.loads(raw)["pairs"][0]
    left, right = restored_table(pair["left"]), restored_table(pair["right"])
    _append(left, right, {int(col): target for col, target in pair["mapping"].items()})
    # 三种金标准来源约定：original=物理原格（已消费 AAPL 回归约定）、logical=续表合并后
    # 逻辑格（v3 冻结金标准约定，首次正式验收 100 条 gold_source_mismatch 的形态）、
    # wrong_cell=指向另一个物理格的负例，证明兼容不以放松错绑判定为代价。
    if gold_view == "logical":
        gold_source = {
            "table_ordinal": left.ordinal,
            "row": 78,
            "col": 6,
            "page": 40,
            "bbox": right.cell_bboxes[10, 3].as_list(),
        }
    elif gold_view == "original":
        gold_source = {
            "table_ordinal": right.ordinal,
            "row": 10,
            "col": 3,
            "page": 40,
            "bbox": right.cell_bboxes[10, 3].as_list(),
        }
    else:
        wrong_row = 8
        gold_source = {
            "table_ordinal": right.ordinal,
            "row": wrong_row,
            "col": 3,
            "page": 40,
            "bbox": right.cell_bboxes[wrong_row, 3].as_list(),
        }
    gold = GoldFact.model_validate(
        {
            "case_id": "consumed-aapl-retained-earnings-previous",
            "document_id": "consumed-aapl-pdf",
            "metric_code": "retained_earnings",
            "scope": "consolidated",
            "period_type": "point_in_time",
            "period_start": None,
            "period_end": "2024-09-28",
            "unit": "thousand",
            "scale": 1000,
            "currency": "USD",
            "value": "-19154",
            "availability": "available",
            "unavailable_reason": None,
            "sources": [gold_source],
            "annotation_origin": "已消费真实续表原词修复回归；不进入业务金标准",
        }
    )
    init_engine(EnvSettings().database_url)
    try:
        async with get_session_factory()() as session:
            await seed_metric_dict(session)
            stored = await store_document(
                session,
                data=raw,
                filename=FIXTURE.name,
                result=ParseResult(
                    source_kind=SourceKind.NATIVE_PDF,
                    pages=[PageData(page_no=39, tables=[left]), PageData(page_no=40)],
                ),
            )
            entity = Entity(name="P2-real-continuation-source")
            session.add(entity)
            await session.flush()
            candidate = as_candidate(gold.model_dump(), ordinal=left.ordinal, row=78, col=6)
            report = await commit_facts(
                session,
                entity_id=entity.entity_id,
                document_id=stored.doc_id,
                candidates=[candidate],
            )
            assert report.written == 1
            await session.flush()
            if damage is not None:
                table = await session.scalar(select(Table).where(Table.doc_id == stored.doc_id))
                pages = json.loads(json.dumps(table.source_pages))
                origin = pages["rows"]["78"]["origin"]
                if damage == "missing_column":
                    del origin["columns"]["6"]
                elif damage == "negative_row":
                    origin["row"] = -1
                else:
                    pages["rows"]["78"]["origin"] = []
                table.source_pages = pages
                await session.flush()
            facts = await read_actual(
                session,
                entity_id=entity.entity_id,
                document_id=stored.doc_id,
                document_hash=hashlib.sha256(raw).hexdigest(),
            )
            assert len(facts) == 1
            actual = facts[0]
            assert actual["source"]["row"] == 78 and actual["source"]["col"] == 6
            if damage is None:
                assert actual["source"]["original_coordinates"] == {
                    "table_ordinal": right.ordinal,
                    "row": 10,
                    "col": 3,
                }
                assert not actual["source_errors"]
                if gold_view == "wrong_cell":
                    # 物理格换一个：逻辑格与原格约定都不命中，错绑判定不松。
                    result = score_case(gold, facts)
                    assert result["status"] == "mismatch"
                    assert result["serious_errors"] == ["gold_source_mismatch"]
                else:
                    assert score_case(gold, facts)["status"] == "match"
                    actual["scope"] = "parent"
                    assert score_case(gold, facts)["serious_errors"] == ["caliber_mismatch"]
            else:
                assert actual["source_errors"] == ["invalid_source_origin"]
                assert score_case(gold, facts)["serious_errors"] == ["invalid_source_origin"]
            await session.rollback()
    finally:
        await dispose_engine()
