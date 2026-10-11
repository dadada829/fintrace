"""真实定位请求与零命中问句的检索回归。"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.facts.metric_dict import by_code
from app.facts.models import Scope
from app.rag.lexical import retrieve_lexical_channel
from app.rag.query_analysis import ExplicitConstraints, analyze, retrieval_query
from app.rag.vector import EvidenceSpace

FIXTURE = Path(__file__).parent / "fixtures/p3/complete-source-v1"
DOC = uuid.UUID(int=1)
REQUESTS = json.loads((FIXTURE / "table-location-requests.json").read_bytes())


@pytest.mark.parametrize("record", REQUESTS)
def test_actual_table_location_keeps_literal_metric_and_numeric_constraints(record):
    parsed = analyze(
        record["query"],
        explicit=ExplicitConstraints(
            allowed_doc_ids={DOC}, metric_code=record["metric_code"], scope=Scope(record["scope"])
        ),
    )
    projected = retrieval_query(parsed)
    assert "source cell" not in projected and "原格" not in projected
    metric = by_code(record["metric_code"])
    assert metric is not None
    label = projected.rsplit(" ", 1)[0]
    assert label.casefold() in record["query"].casefold()
    assert parsed.constraints.allowed_doc_ids == frozenset({DOC})
    assert parsed.query == record["query"]
    assert parsed.constraints.period is not None


def test_narrative_request_is_not_replaced_by_an_incidental_metric():
    query = (
        "How does JPMorgan Chase describe its regulatory jurisdictions and the possible effects "
        "of legal challenges to regulations?"
    )
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={DOC}))
    assert retrieval_query(parsed) == query


@pytest.mark.asyncio
async def test_zero_strict_hits_run_bound_text_query_without_widening_documents():
    # 同一真实失败问句；数据库 probe 证实严格 AND 为零，放宽后原目标为第六名。
    query = (
        "How does JPMorgan Chase describe its regulatory jurisdictions and the possible effects "
        "of legal challenges to regulations?"
    )
    calls = []

    class Session:
        async def execute(self, stmt, parameters):
            calls.append((str(stmt), parameters))
            return SimpleNamespace(all=lambda: [])

    result = await retrieve_lexical_channel(
        Session(), query, allowed_doc_ids={DOC}, space=EvidenceSpace.NARRATIVE
    )
    assert len(calls) == 2
    assert "replace(plainto_tsquery" not in calls[0][0]
    assert "replace(plainto_tsquery" in calls[1][0]
    assert "chunks.doc_id IN" in calls[1][0] and "chunks.chunk_type IN" in calls[1][0]
    assert calls[1][1] == {"query": query}
    assert result.rule_version == "v2_strict_then_any_text"
    assert result.returned == 0


@pytest.mark.asyncio
async def test_relaxed_query_failure_is_not_silently_converted_to_no_evidence():
    class Session:
        calls = 0

        async def execute(self, stmt, parameters):
            self.calls += 1
            if self.calls == 2:
                raise RuntimeError("actual_query_failure")
            return SimpleNamespace(all=lambda: [])

    with pytest.raises(RuntimeError, match="actual_query_failure"):
        await retrieve_lexical_channel(
            Session(),
            "regulatory jurisdictions",
            allowed_doc_ids={DOC},
            space=EvidenceSpace.NARRATIVE,
        )
