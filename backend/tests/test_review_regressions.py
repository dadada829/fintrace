"""全量审查发现的失败样例；真实报表值与最小边界机制分别验证。"""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from app.config.manager import ConfigManager
from app.config.store import DynamicConfigUnavailableError
from app.embed.client import EmbeddingClient
from app.errors import EmbeddingError, RerankError
from app.facts.calculations import calculate_metric
from app.facts.calendar import detect_period_columns
from app.facts.extractor import _prefer_own_total_rows
from app.facts.metric_dict import by_code
from app.facts.models import FactCandidate, PeriodType, Scope
from app.ingest.html_pass import extract_tables_and_blocks
from app.ingest.models import BlockKind, StatementKind, TableData
from app.ingest.parser import parse_html_filing
from app.rerank.client import RerankClient
from tests.conftest import make_config_file, make_env
from tests.test_facts_calculations import fact


@pytest.mark.parametrize("indices", [[0, 0], [1, 2], [False, 1], ["0", 1], [None, 1]])
def test_embedding_rejects_invalid_indices(indices):
    client = EmbeddingClient(base_url="https://example.org", api_key=None, model="fixture", dim=2)
    payload = {"data": [{"index": i, "embedding": [0.2, 0.3]} for i in indices]}
    with pytest.raises(EmbeddingError):
        client._parse_vectors(payload, expected=2)


def test_embedding_requires_explicit_indices():
    client = EmbeddingClient(base_url="https://example.org", api_key=None, model="fixture", dim=2)
    with pytest.raises(EmbeddingError):
        client._parse_vectors({"data": [{"embedding": [0.2, 0.3]}]}, expected=1)


@pytest.mark.parametrize("vector", [[float("nan"), 1], [float("inf"), 1], [True, 1], ["1", 2]])
def test_embedding_rejects_unusable_values(vector):
    client = EmbeddingClient(base_url="https://example.org", api_key=None, model="fixture", dim=2)
    with pytest.raises(EmbeddingError):
        client._parse_vectors({"data": [{"index": 0, "embedding": vector}]}, expected=1)


@pytest.mark.parametrize("score", [float("inf"), float("-inf")])
def test_rerank_requires_finite_scores(score):
    with pytest.raises(RerankError):
        RerankClient._parse_items({"results": [{"index": 0, "relevance_score": score}]}, expected=1)


@pytest.mark.parametrize("top_n", [0, -1, True, 1.5])
async def test_rerank_rejects_invalid_top_n_before_network(top_n):
    client = RerankClient(base_url="https://example.org", api_key=None, model="fixture")
    try:
        with pytest.raises(ValueError, match="top_n"):
            await client.rerank("资产", ["资产总计"], top_n=top_n)
    finally:
        await client.close()


async def test_invalid_dynamic_override_keeps_last_good_snapshot(tmp_path):
    manager = ConfigManager(make_env(log_level=None), file_config=make_config_file(tmp_path))
    manager.apply_overrides({"logging.level": "DEBUG"})
    manager.apply_overrides({"logging.level": "invalid"})
    assert manager.log_level == "DEBUG"
    assert manager.overrides == {"logging.level": "DEBUG"}


async def test_refresh_without_database_still_applies_new_file(tmp_path, monkeypatch):
    manager = ConfigManager(make_env(log_level=None), file_config=make_config_file(tmp_path))
    manager.apply_overrides({"logging.level": "DEBUG"})
    changed = make_config_file(tmp_path)
    changed.http.request_timeout_s = 17
    monkeypatch.setattr("app.config.manager.load_config_file", lambda _: changed)

    async def unavailable():
        raise DynamicConfigUnavailableError

    monkeypatch.setattr(manager, "load_overrides_from_db", unavailable)
    await manager.refresh()
    assert manager.file.http.request_timeout_s == 17
    assert manager.log_level == "DEBUG"


def test_html_end_of_input_preserves_unwrapped_text():
    tables, blocks = extract_tables_and_blocks("<h1>财务报表</h1>末尾未包在段落中的披露")
    assert tables == []
    assert blocks[-1].text == "末尾未包在段落中的披露"


def test_nested_table_ordinals_match_opening_order_and_scope():
    html = """<h1>Consolidated Balance Sheets</h1>
    <table><tr><td>layout wrapper
      <table><tr><td>Assets</td><td>2024</td></tr>
             <tr><td>Total assets</td><td>100</td></tr></table>
    </td></tr></table>"""
    parsed = parse_html_filing(html.encode())
    assert [table.ordinal for table in parsed.tables] == [1]
    table_blocks = [b for b in parsed.blocks if b.block_type == BlockKind.TABLE]
    assert len(table_blocks) == 2


@pytest.mark.parametrize(
    "override",
    [
        {"xbrl_agreement": "mismatch"},
        {"value": Decimal("NaN")},
        {"scale": 0},
        {"scale": -1},
        {"period_type": "duration"},
    ],
)
def test_average_balance_reuses_full_validation(override):
    # 平安银行合并报表的利润与权益；只改变被审查的无效输入属性。
    income = fact("net_income", "44508", period_type="duration", period_start=date(2024, 1, 1))
    ending = fact("total_equity", "494842")
    opening = replace(fact("total_equity", "472328", period_end=date(2023, 12, 31)), **override)
    result = calculate_metric("roe", [income, ending, opening])
    assert result.value is None and result.reason


def test_total_row_preference_keeps_distinct_duration_identities():
    metric = by_code("net_income")
    assert metric is not None
    fy = FactCandidate(
        "net_income",
        Decimal("44508"),
        1,
        source_cell=(2, 1),
        label="Total net income",
        period_end=date(2024, 12, 31),
        period_start=date(2024, 1, 1),
        period_type=PeriodType.DURATION,
        scope=Scope.CONSOLIDATED,
        unit="million",
        scale=1_000_000,
        currency="CNY",
    )
    q4 = replace(fy, period_start=date(2024, 10, 1), source_cell=(2, 2))
    gaps = []
    retained = _prefer_own_total_rows([(fy, fy.label), (q4, q4.label)], gaps, table_ordinal=1)
    assert {candidate.period_start for candidate in retained} == {fy.period_start, q4.period_start}
    assert gaps == []


def test_invalid_header_date_is_diagnosed_without_crashing():
    table = TableData(
        grid=[["项目", "2024年13月31日", "2023年12月31日"], ["资产总计", "100", "90"]],
        header_rows=1,
        statement_kind=StatementKind.BALANCE_SHEET,
    )
    periods = detect_period_columns(table)
    assert 1 not in periods


def test_generator_scope_input_can_be_consumed_more_than_once():
    from app.facts.extractor import resolve_scopes
    from app.ingest.models import BlockData

    blocks = [
        BlockData(BlockKind.TITLE, 0, text="Parent company only financial statements"),
        BlockData(BlockKind.TABLE, 1),
    ]
    table = TableData(grid=[["Assets", "100"]], ordinal=0)
    assert resolve_scopes([table], iter(blocks)) == {0: Scope.PARENT}


def test_console_logging_redacts_keyed_secrets():
    import logging

    from app.observability.logging import ConsoleFormatter

    record = logging.makeLogRecord({"msg": "configuration", "password": "plain-password-value"})
    assert "plain-password-value" not in ConsoleFormatter().format(record)


def test_deep_redaction_does_not_stringify_hidden_passwords():
    from app.observability.redaction import redact_value

    payload = {"password": "plain-password-value"}
    for _ in range(10):
        payload = {"nested": payload}
    assert "plain-password-value" not in str(redact_value(payload))


async def test_http_exception_keeps_authentication_headers():
    from starlette.exceptions import HTTPException
    from starlette.requests import Request

    from app.api.middleware.errors import handle_http_exception

    response = await handle_http_exception(
        Request({"type": "http", "path": "/protected", "headers": []}),
        HTTPException(401, headers={"WWW-Authenticate": "Bearer"}),
    )
    assert response.headers["WWW-Authenticate"] == "Bearer"


async def test_structural_configuration_change_requires_restart(tmp_path, monkeypatch):
    manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
    manager.lock_static_settings()
    original = manager.file
    changed = original.model_copy(deep=True)
    changed.embedding.dim = 768
    monkeypatch.setattr("app.config.manager.load_config_file", lambda _: changed)
    await manager.refresh(with_db=False)
    assert manager.file is original
