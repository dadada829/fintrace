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
        ("营业收入变动原因说明：", False),
        ("受市场影响，公司商誉下降。公司实现营业收入564亿元，同比下降16%。", False),
        ("受市场影响，2024年，公司实现营业收入564亿元。", False),
        ("营业收入同比增长7%。分部利润增加。收入增长原因在于：扩大销售。", False),
        ("公司实现收入2,614亿元，较上年增长7.3%。收入增长原因在于：", False),
    ],
)
def test_revenue_cue_requires_the_cause_to_be_linked_to_reported_revenue(text, complete):
    assert selector_cues(text, "total_revenue")[1] is complete
    assert selector_cues(text, "cfo_operating") == (False, False)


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
