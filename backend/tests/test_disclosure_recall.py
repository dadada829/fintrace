from uuid import UUID

import pytest

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import RetrieveRequest
from app.rag.disclosure_recall import (
    cue_distance,
    disclosure_metric,
    retrieve_disclosure_narrative,
    selector_cues,
)
from app.rag.original_pdf import OriginalPdfRegion


@pytest.mark.parametrize(
    ("question", "doc_count", "metric"),
    [
        ("公司为什么在2024年出现合并营业收入下降？", 1, "total_revenue"),
        ("公司为何出现合并经营活动现金流量净额下降？", 1, "cfo_operating"),
        ("公司为什么在2024年出现合并营业收入下降？", 2, None),
        ("公司2024年合并营业收入是多少？", 1, None),
    ],
)
def test_disclosure_recall_scope(question, doc_count, metric):
    parsed = _parse(
        RetrieveRequest(
            query=question,
            allowed_doc_ids=[UUID(int=index + 1) for index in range(doc_count)],
        )
    )
    assert disclosure_metric(parsed) == metric


def test_cue_distance_requires_a_metric_and_an_explanation_marker():
    text = "经营活动产生的现金流量\n净额下降，主要系报告期现金流出增加。"
    distance = cue_distance(text, "cfo_operating")
    assert distance == len("经营活动产生的现金流量净额下降，")
    assert cue_distance(text, "total_revenue") is None
    assert cue_distance("经营活动产生的现金流量净额下降。", "cfo_operating") is None


@pytest.mark.parametrize(
    ("text", "complete"),
    [
        ("受需求走弱影响，2024年，公司实现营业收入564亿元，同比下降16%。", True),
        ("公司实现收入2,614亿元，较上年增长7.3%。收入增长原因在于：（1）公司扩大海外销售。", True),
        ("营业收入变动原因说明：主要是本期产品销量增加以及结构变化所致。", True),
        (
            "报告期公司实现营业收入1,190,372.49万元，较上年同比上升26.30%。"
            "主要由于报告期内国内广告市场需求逐步回暖。",
            True,
        ),
        ("营业收入变动原因说明：", False),
        ("受市场影响，公司商誉下降。公司实现营业收入564亿元，同比下降16%。", False),
        ("受市场影响，2024年，公司实现营业收入564亿元。", False),
        ("营业收入同比增长7%。分部利润增加。收入增长原因在于：扩大销售。", False),
        ("公司实现收入2,614亿元，较上年增长7.3%。收入增长原因在于：", False),
        ("报告期公司实现营业收入1,190万元，同比上升26%。营业成本主要由于价格上涨。", False),
    ],
)
def test_revenue_cue_requires_the_cause_to_be_linked_to_reported_revenue(text, complete):
    assert selector_cues(text, "total_revenue")[1] is complete
    assert selector_cues(text, "cfo_operating") == (False, False)


def test_cash_cue_recognizes_items_linked_to_the_overall_cash_flow():
    text = (
        "经营活动产生的现金流量净额：报告期公司经营活动产生的现金净流入为720,881.34万元，"
        "较上年增加净流入56,700.22万元，同比上升8.54%。主要变动如下："
        "1）销售商品、提供劳务收到的现金为1,224,989.19万元，较上年增加净流入28,185.09万元。"
    )
    assert selector_cues(text, "cfo_operating") == (True, True)
    assert selector_cues(text.replace("主要变动如下：", ""), "cfo_operating") == (True, False)


async def test_disclosure_supplement_prefers_explicit_revenue_cause_over_proximity():
    nearby = "营业收入同比下降；商誉减少主要系计提减值。"
    explicit = "受需求走弱影响，2024年，公司实现营业收入564亿元，同比下降16%。"

    class Session:
        async def stream(self, statement):
            async def rows():
                yield UUID(int=1), nearby
                yield UUID(int=2), explicit

            return rows()

    candidate = await retrieve_disclosure_narrative(
        Session(), doc_id=UUID(int=3), metric_code="total_revenue"
    )

    assert candidate is not None
    assert (candidate.chunk_id, candidate.text) == (UUID(int=2), explicit)


@pytest.mark.parametrize("cause_page", [8, 9])
async def test_disclosure_anchors_original_pdf_cause_to_a_same_page_metric_row(
    monkeypatch, cause_page
):
    from app.rag import disclosure_recall

    doc_id, row_id = UUID(int=1), UUID(int=2)
    source_hash = "a" * 64
    reason = "营业收入变动原因说明：主要是本期订单增加。"

    class Anchors:
        def __aiter__(self):
            return self.rows()

        async def rows(self):
            yield row_id, "营业收入 130 100", UUID(int=4), 8, "营业收入"

        async def close(self):
            pass

    class Session:
        async def stream(self, statement):
            return Anchors()

        async def execute(self, statement):
            return []

        async def scalar(self, statement):
            return source_hash

    async def source(requested_doc, requested_hash):
        assert (requested_doc, requested_hash) == (doc_id, source_hash)
        return b"original"

    def read(data, *, source_sha256, pages):
        assert (data, source_sha256, pages) == (b"original", source_hash, {8})
        quote = reason if cause_page in pages else "营业收入 130 100"
        return (OriginalPdfRegion(8, (0, 0, 1, 1), quote, "page"),)

    monkeypatch.setattr(disclosure_recall, "read_pdf_regions", read)
    candidate = await disclosure_recall._table_page_anchor(
        Session(), doc_id=doc_id, metric_code="total_revenue", original_source=source
    )
    assert (candidate.chunk_id if candidate else None) == (row_id if cause_page == 8 else None)
