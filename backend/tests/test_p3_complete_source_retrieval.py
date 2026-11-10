"""真实定位请求与零命中问句的检索回归。"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.facts.metric_dict import by_code
from app.facts.models import Scope
from app.rag.lexical import retrieve_lexical_channel
from app.rag.query_analysis import ExplicitConstraints, analyze, retrieval_query
from app.rag.vector import EvidenceSpace
from tests.test_rag_lexical import tsquery_binary

FIXTURE = Path(__file__).parent / "fixtures/p3/complete-source-v1"
DOC = uuid.UUID(int=1)
REQUESTS = json.loads((FIXTURE / "table-location-requests.json").read_bytes())
NATIVE_QUERIES = {
    row["query"]: row
    for row in json.loads((FIXTURE.parent / "narrative-native-tsquery-v1.json").read_bytes())[
        "cases"
    ]
}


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
async def test_actual_jpmorgan_query_runs_union_without_widening_documents():
    # 同一真实失败问句；数据库 probe 证实严格 AND 为零，放宽后原目标为第六名。
    query = (
        "How does JPMorgan Chase describe its regulatory jurisdictions and the possible effects "
        "of legal challenges to regulations?"
    )
    calls = []
    native = NATIVE_QUERIES[query]
    terms = sorted(set(re.findall(r"'(.*?)'", native["native_tsquery"])))

    class Session:
        async def execute(self, stmt, parameters=None):
            if "current_setting('plan_cache_mode')" in str(stmt):
                assert "replace(plainto_tsquery" in str(stmt) and " || " in str(stmt)
                assert parameters == {"query": query}
                return SimpleNamespace(
                    one=lambda: (
                        "auto",
                        "force_custom_plan",
                        native["native_tsquery"],
                        tsquery_binary(*terms),
                    )
                )
            if "set_config('plan_cache_mode'" in str(stmt):
                return SimpleNamespace(scalar_one=lambda: "auto")
            calls.append((str(stmt), parameters))
            return SimpleNamespace(
                all=lambda: [
                    SimpleNamespace(chunk_id=None, text=None, score=None, restored_mode="auto")
                ]
            )

    result = await retrieve_lexical_channel(
        Session(), query, allowed_doc_ids={DOC}, space=EvidenceSpace.NARRATIVE
    )
    assert len(calls) == 1
    assert "chunks.content_tsv @@ CAST(:prepared_tsquery AS tsquery)" in calls[0][0]
    assert "chunks.doc_id = ANY" in calls[0][0] and "chunks.chunk_type = ANY" in calls[0][0]
    assert calls[0][1] == {
        "previous_mode": "auto",
        "prepared_tsquery": native["filter_tsquery"],
        "terms": terms,
    }
    assert result.rule_version == "v3_strict_union_any_text"
    assert result.returned == 0


@pytest.mark.asyncio
async def test_union_query_failure_is_not_silently_converted_to_no_evidence():
    native = NATIVE_QUERIES["regulatory jurisdictions"]
    terms = sorted(set(re.findall(r"'(.*?)'", native["native_tsquery"])))

    class Session:
        async def execute(self, stmt, parameters=None):
            if "current_setting('plan_cache_mode')" in str(stmt):
                assert " || " in str(stmt) and parameters == {"query": native["query"]}
                return SimpleNamespace(
                    one=lambda: (
                        "auto",
                        "force_custom_plan",
                        native["native_tsquery"],
                        tsquery_binary(*terms),
                    )
                )
            if "set_config('plan_cache_mode'" in str(stmt):
                return SimpleNamespace(scalar_one=lambda: "auto")
            assert "chunks.content_tsv @@ CAST(:prepared_tsquery AS tsquery)" in str(stmt)
            assert parameters == {
                "previous_mode": "auto",
                "prepared_tsquery": native["filter_tsquery"],
                "terms": terms,
            }
            raise RuntimeError("actual_query_failure")

    with pytest.raises(RuntimeError, match="actual_query_failure"):
        await retrieve_lexical_channel(
            Session(),
            "regulatory jurisdictions",
            allowed_doc_ids={DOC},
            space=EvidenceSpace.NARRATIVE,
        )
