"""上传索引契约：默认策略、预算防线与冻结身份。"""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.config.models import IngestSection
from app.embed.client import EmbeddingClient
from app.embed.jobs import IndexRuntime, digest


def runtime(**changes):
    defaults = {
        "indexing_billing_reference": "fixture/provider-limit-8192",
        "indexing_price_per_million": "0.1",
        "indexing_request_cap": "0.01",
        "indexing_document_budget": "1",
        "indexing_total_budget": "2",
    }
    defaults.update(changes)
    return IndexRuntime(
        None,
        IngestSection(**defaults),
        EmbeddingClient(
            base_url="https://fixture.invalid", api_key="fixture", model="fixture", max_retries=0
        ),
    )


def test_defaults_and_canonical_digest():
    assert IngestSection().auto_embed_enabled is False
    assert digest({"a": 1, "b": 2}) == digest({"b": 2, "a": 1})
    with pytest.raises(ValidationError):
        IngestSection(indexing_total_budget="-1")


@pytest.mark.parametrize(
    "changes,total,texts,used,doc_used,attempts,reason",
    [
        ({"indexing_billing_reference": None}, 1, ["a"], "0", "0", 0, "单价"),
        ({"indexing_request_cap": "0"}, 1, ["a"], "0", "0", 0, "上界"),
        ({"indexing_request_cap": "0.00001"}, 1, ["a"], "0", "0", 0, "token"),
        ({"indexing_max_chunks": 1}, 2, ["a"], "0", "0", 0, "容量"),
        ({"indexing_max_input_bytes": 1}, 1, ["中"], "0", "0", 0, "容量"),
        ({}, 1, ["a"], "2", "0", 0, "整体"),
        ({}, 1, ["a"], "0", "1", 0, "文档"),
        ({}, 1, ["a"], "0", "0", 1, "调用次数"),
    ],
)
def test_pause_barriers(changes, total, texts, used, doc_used, attempts, reason):
    assert reason in runtime(**changes).pause_reason(
        total, texts, Decimal(used), Decimal(doc_used), attempts
    )


def test_exact_budget_boundary_is_allowed():
    assert runtime().pause_reason(1, ["a"], Decimal("1.99"), Decimal(".99"), 0) is None
