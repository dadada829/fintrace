"""SunPower／Tesla真实合并表：母公司权益不能替代含非控股权益总计。"""

import json
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from app.facts.extractor import extract_table
from app.facts.models import Scope
from app.facts.source_semantics import stored_metric_source_reason
from app.ingest.models import Extractor, StatementKind, TableData
from app.ingest.store import build_table_row

FIXTURE = Path(__file__).parent / "fixtures/p5_equity_boundary_sources.json"


def original_table(source_id):
    source = next(r for r in json.loads(FIXTURE.read_bytes()) if r["source_id"] == source_id)
    values = source["table"]
    table = TableData(
        **{k: v for k, v in values.items() if k not in {"extractor", "statement_kind"}},
        extractor=Extractor(values["extractor"]),
        statement_kind=StatementKind(values["statement_kind"]),
    )
    for name, rows in source["cell_metadata"].items():
        mapped = {}
        for item in rows:
            value = item["value"]
            if name == "cell_periods":
                value = tuple(value)
            elif name == "cell_dimensions":
                value = tuple(tuple(pair) for pair in value)
            mapped[item["row"], item["col"]] = value
        setattr(table, name, mapped)
    return table


def test_sunpower_uses_disclosed_group_equity_total():
    table = original_table("spwr-2022-amendment")
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    equity = [c for c in result.candidates if c.metric_code == "total_equity"]
    assert [(c.period_end.isoformat(), c.value, c.source_cell[0]) for c in equity] == [
        ("2023-01-01", Decimal("556045"), 57),
        ("2022-01-02", Decimal("383603"), 57),
    ]


def test_tesla_does_not_invent_undisclosed_group_equity():
    result = extract_table(original_table("tsla-2024"), scope=Scope.CONSOLIDATED)
    assert not any(c.metric_code == "total_equity" for c in result.candidates)
    assert any("非控股权益" in g.reason for g in result.gaps)


@pytest.mark.parametrize("source_id,row", [("spwr-2022-amendment", 55), ("tsla-2024", 40)])
def test_stored_l1_context_prevents_owner_equity_bypass(source_id, row):
    table = original_table(source_id)
    stored = build_table_row(table, table_id=uuid4(), doc_id=uuid4())
    metadata = json.loads(json.dumps(stored["extract_quality"]))
    reason = stored_metric_source_reason(
        "total_equity",
        "Total equity",  # 改候选标签也不能改掉真实L1行的边界。
        {"concept": "StockholdersEquity"},
        metadata["source_metric_contexts"].get(str(row), {}),
    )
    assert reason and "非控股权益" in reason
