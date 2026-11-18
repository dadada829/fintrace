from uuid import UUID

import pytest

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import RetrieveRequest
from app.rag.disclosure_recall import cue_distance, disclosure_metric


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
