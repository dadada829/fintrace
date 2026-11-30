"""原文选择协议的技术边界；不作为独立业务标签或校准样本。"""

from contextlib import asynccontextmanager
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import httpx
import pytest

from app.api.product_budget import LLM_MAX_MESSAGE_BYTES
from app.api.product_quotes import (
    apply_text_coverage,
    coverage_quote_options,
    focus_disclosure_options,
    local_quote_selection,
    parse_quote_decision,
    quote_options,
)
from app.api.routers import retrieve, upload_product
from app.api.routers.upload_product import render_answer, select_quotes
from app.api.schemas.retrieve import RetrieveRequest
from app.config.models import ConfigFile
from tests.test_upload_product_contracts import bundle, evidence


def multiple_fragments():
    item = evidence()
    first = item["source_fragments"][0]
    first["quote"] = "An unrelated description of the office."
    second = deepcopy(first)
    second["quote"] = "Security incidents could harm our reputation and business."
    second["quote_hash"] = "c" * 64
    second["locators"][0]["page_no"] = 22
    item["source_fragments"].append(second)
    return bundle(
        query="security incidents and reputation",
        intent="text_evidence",
        items=[item],
        gaps=["score_uncalibrated"],
        sufficiency="insufficient",
    )


def multiple_hits():
    source = multiple_fragments()
    second = source.items[0].model_copy(deep=True)
    second.evidence_id = "e2"
    second.source_fragments = [second.source_fragments[1]]
    source.items.append(second)
    return source


@pytest.mark.parametrize("distinct", [None, "doc_id", "page_no", "source_version"])
def test_coverage_input_uses_primary_hits_and_deduplicates_only_identical_sources(distinct):
    source = multiple_fragments()
    repeated = source.items[0].model_copy(deep=True)
    repeated.evidence_id = "e2"
    fragment = repeated.source_fragments[0]
    if distinct == "doc_id":
        fragment.doc_id = "00000000-0000-0000-0000-000000000002"
    elif distinct == "page_no":
        fragment.locators[0].page_no = 2
    elif distinct == "source_version":
        fragment.source_version = 2
    source.items.append(repeated)
    original = source.model_copy(deep=True)

    options = coverage_quote_options(source)

    assert [option.option_id for option in options] == (
        ["quote-0-0"] if distinct is None else ["quote-0-0", "quote-1-0"]
    )
    assert all(
        option.fragment.quote == source.items[0].source_fragments[0].quote for option in options
    )
    assert source == original
    assert len(quote_options(source)) == 4


@pytest.mark.parametrize("invalid", ["empty", "unlocated"])
def test_coverage_input_never_promotes_page_context_when_primary_hit_is_invalid(invalid):
    source = multiple_fragments()
    if invalid == "empty":
        source.items[0].source_fragments[0].quote = " "
    else:
        source.items[0].source_fragments[0].locators = []
    assert coverage_quote_options(source) == []
    assert quote_options(source)[-1].option_id == "quote-0-1"


def test_local_selection_can_choose_later_fragment_without_changing_sufficiency():
    source = multiple_fragments()
    selected = local_quote_selection(source)
    assert selected[0] == "quote-0-1"
    result = render_answer(source, selected[:1])
    quote = source.items[0].source_fragments[1]
    assert quote.quote in result["answer"]
    assert "unrelated" not in result["answer"]
    assert result["citations"][0]["quote"] == quote.quote
    assert result["citations"][0]["quote_hash"] == quote.quote_hash
    assert result["citations"][0]["locators"][0]["page_no"] == 22
    assert len(result["citations"]) == 1
    assert result["sufficiency"] == "insufficient" and result["gaps"] == ["score_uncalibrated"]


def test_disclosure_coverage_includes_only_located_same_page_narrative_context():
    source = multiple_fragments()
    item = source.items[0]
    item.source_type = "narrative"
    primary, context = item.source_fragments
    assert context.locators[0].page_no != primary.locators[0].page_no
    assert [x.option_id for x in coverage_quote_options(source, disclosure_only=True)] == [
        "quote-0-0"
    ]
    context.locators[0].page_no = primary.locators[0].page_no
    context.locators[0].bbox = [1, 2, 3, 4]
    options = coverage_quote_options(source, disclosure_only=True)
    assert [x.option_id for x in options] == ["quote-0-0", "quote-0-1"]
    assert [x.option_id for x in coverage_quote_options(source)] == ["quote-0-0"]
    assert render_answer(source, ["quote-0-1"])["citations"][0]["quote"] == context.quote
    context.document_hash = "b" * 64
    assert [x.option_id for x in coverage_quote_options(source, disclosure_only=True)] == [
        "quote-0-0"
    ]


@pytest.mark.parametrize("distinct", [None, "source_version", "page_no", "table_ordinal"])
def test_disclosure_focus_prefers_intact_cause_and_respects_source_boundaries(distinct):
    source = multiple_fragments()
    item = source.items[0]
    truncated, intact = item.source_fragments
    truncated.quote = "经营活动产生的现金流量净额同比下降，主要是为交"
    intact.quote = "经营活动产生的现金流量净额同比下降，主要是为交\n易目的投资增加。"
    intact.locators[0].page_no = truncated.locators[0].page_no
    if distinct == "table_ordinal":
        truncated.locators[0].table_ordinal = 1
    elif distinct == "source_version":
        truncated.source_version += 1
    elif distinct == "page_no":
        truncated.locators[0].page_no += 1
    options = quote_options(source)

    focused = focus_disclosure_options(options, "cfo_operating")

    assert focused == ([options[1]] if distinct is None else [options[1], options[0]])
    assert focused[0].fragment is intact


def test_disclosure_focus_keeps_fallback_if_no_target_metric_matches():
    options = quote_options(multiple_fragments())
    assert focus_disclosure_options(options, "total_revenue") == options


def test_disclosure_focus_keeps_the_cause_of_cash_used_by_operating_activities():
    source = multiple_fragments()
    directional, explanation = source.items[0].source_fragments
    directional.quote = "经营活动现金流量净额同比减少。"
    explanation.quote = (
        "经营活动使用的现金流量净额为657.95亿元，净流入同比减少1,028.54亿元，"
        "主要原因是向其他金融机构拆入资金净减少额增加；"
    )
    options = quote_options(source)

    assert focus_disclosure_options(options, "cfo_operating") == [options[1], options[0]]


@pytest.mark.parametrize("flow", ["流入", "流出"])
def test_disclosure_focus_keeps_signed_net_cash_flow_explanations(flow):
    source = multiple_fragments()
    directional, explanation = source.items[0].source_fragments
    directional.quote = "经营活动产生的现金流量净额同比变化。"
    explanation.quote = f"经营活动产生的现金净{flow}，主要原因是客户存款变化。"
    options = quote_options(source)

    assert focus_disclosure_options(options, "cfo_operating") == [options[1], options[0]]


@pytest.mark.parametrize(
    ("direction", "value", "rejected"),
    [("下降", "30", True), ("增长", "30", False), ("增长", "0", True), ("下降", None, False)],
)
async def test_disclosure_direction_uses_signed_delta_from_the_scoped_report(
    monkeypatch, direction, value, rejected
):
    from decimal import Decimal

    from app.answer import disclosure_direction

    source = multiple_fragments()
    doc = UUID(source.items[0].source_fragments[0].doc_id)
    source.query = f"公司为什么在2025-01-01 至 2025-12-31出现合并经营活动现金流量净额{direction}？"
    source.constraints = {
        "allowed_doc_ids": [str(doc)],
        "period_start": "2025-01-01",
        "period_end": "2025-12-31",
        "period_type": "duration",
        "scope": "consolidated",
        "metric_code": "cfo_operating",
    }
    sources = frozenset()
    entity = UUID(int=7)
    current = AsyncMock(return_value=sources)
    selected = AsyncMock(return_value=(SimpleNamespace(entity_id=entity),))
    structured = AsyncMock(
        return_value=SimpleNamespace(
            numeric=SimpleNamespace(value=Decimal(value)) if value is not None else None
        )
    )
    monkeypatch.setattr(disclosure_direction, "current_sources", current)
    monkeypatch.setattr(disclosure_direction, "load_selected", selected)
    monkeypatch.setattr(disclosure_direction, "run_structured", structured)

    @asynccontextmanager
    async def factory():
        yield object()

    assert (
        await disclosure_direction.contradicts_annual_direction(source, factory, deadline=None)
        is rejected
    )
    parsed = structured.call_args.args[1]
    assert parsed.constraints.allowed_doc_ids == {doc}
    assert parsed.constraints.entity_id == entity
    assert parsed.comparison.output == "delta"
    assert str(parsed.comparison.base_period.period_start) == "2024-01-01"


@pytest.mark.parametrize(
    ("witness", "direction", "rejected"),
    [
        ("经营活动产生的现金净流入6,536.56亿元，上年同期净流出2,372.58亿元", "下降", True),
        ("经营活动产生的现金净流入6,536.56亿元，上年同期净流出2,372.58亿元", "增长", False),
        ("经营活动产生的现金净流出6亿元，上年同期为净流入2亿元", "增长", True),
        ("经营活动产生的现金净流出6亿元，筹资活动上年同期为净流入2亿元", "增长", False),
        ("经营活动产生的现金净流入0亿元，上年同期净流出2亿元", "下降", False),
    ],
)
def test_disclosure_direction_rejects_an_opposite_reversal_in_the_selected_witness(
    witness, direction, rejected
):
    from app.answer.disclosure_direction import contradicts_selected_direction

    question = f"公司为什么在2025-01-01 至 2025-12-31出现合并经营活动现金流量净额{direction}？"
    assert contradicts_selected_direction(question, (("quote-0-0", witness),)) is rejected


@pytest.mark.parametrize(
    ("scope", "topic", "direction", "witness", "rejected"),
    [
        (
            "合并",
            "经营活动现金流量净额",
            "下降",
            "报告期内，本集团经营活动产生的现金流量净额为 201.06 亿元，同比上升 104.56 亿元。",
            True,
        ),
        ("合并", "营业收入", "增长", "2025年公司营业收入同比下降4.8%。", True),
        ("合并", "营业收入", "增长", "营业收入变动原因说明：2025年营业收入同比下降。", True),
        ("合并", "营业收入", "增长", "营业收入同比下降的主要原因是销量减少。", True),
        ("合并", "营业收入", "下降", "2025年公司营业收入同比下降4.8%。", False),
        ("母公司", "营业收入", "增长", "本期母公司营业收入同比减少5%。", True),
        ("合并", "营业收入", "增长", "母公司营业收入同比下降4.8%。", False),
        ("母公司", "营业收入", "增长", "本集团营业收入同比下降4.8%。", False),
        ("合并", "营业收入", "增长", "2024年公司营业收入同比下降4.8%。", False),
        ("合并", "营业收入", "增长", "报告期内，预计营业收入同比下降。", False),
        ("合并", "营业收入", "增长", "营业收入同比未下降。", False),
        ("合并", "营业收入", "增长", "海外分部营业收入同比下降。", False),
        ("合并", "营业收入", "增长", "营业收入占比同比下降。", False),
        ("合并", "营业收入", "增长", "营业收入同比增长率下降。", False),
        (
            "合并",
            "经营活动现金流量净额",
            "增长",
            "（1）经营活动产生的现金流量净额：2025年净流入89,687百万元"
            "（2024年净流入：109,734百万元），同比下降18.3%。",
            True,
        ),
        (
            "合并",
            "经营活动现金流量净额",
            "增长",
            "经营活动产生的现金流量净额：报告期公司经营活动产生的现金净流入为"
            "664,181.12万元，较上年减少净流入103,618.56万元，同比下降13.50%。",
            True,
        ),
        (
            "合并",
            "经营活动现金流量净额",
            "增长",
            "（1）经营活动产生的现金流量净额：2025年净流入89,687百万元"
            "（2023年净流入：109,734百万元），同比下降18.3%。",
            False,
        ),
        (
            "合并",
            "经营活动现金流量净额",
            "增长",
            "经营活动产生的现金流量净额：报告期母公司经营活动产生的现金净流入为"
            "664,181.12万元，同比下降13.50%。",
            False,
        ),
        (
            "合并",
            "经营活动现金流量净额",
            "增长",
            "经营活动产生的现金流量净额：报告期销售商品收到的现金为"
            "664,181.12万元，同比下降13.50%。",
            False,
        ),
        (
            "合并",
            "经营活动现金流量净额",
            "增长",
            "（1）经营活动产生的现金流量净额：2025年净流出89,687百万元"
            "（2024年净流出：109,734百万元），同比下降18.3%。",
            False,
        ),
        (
            "合并",
            "经营活动现金流量净额",
            "增长",
            "经营活动现金净流出同比下降。",
            False,
        ),
        (
            "合并",
            "经营活动现金流量净额",
            "增长",
            "经营活动产生的现金流量净额为1亿元，购买商品支付的现金同比下降。",
            False,
        ),
    ],
)
def test_disclosure_direction_checks_explicit_yoy_of_the_requested_metric(
    scope, topic, direction, witness, rejected
):
    from app.answer.disclosure_direction import contradicts_selected_direction

    question = f"公司为什么在2025-01-01 至 2025-12-31出现{scope}{topic}{direction}？"
    assert contradicts_selected_direction(question, (("quote-0-0", witness),)) is rejected


def test_disclosure_direction_does_not_infer_direction_from_conflicting_witnesses():
    from app.answer.disclosure_direction import contradicts_selected_direction

    question = "公司为什么在2025-01-01 至 2025-12-31出现合并营业收入增长？"
    witnesses = (
        ("quote-0-0", "营业收入同比下降。"),
        ("quote-1-0", "营业收入同比上升。"),
    )
    assert not contradicts_selected_direction(question, witnesses)


def test_disclosure_coverage_includes_table_original_page_context():
    source = multiple_fragments()
    item = source.items[0]
    item.source_type = "table"
    primary, context = item.source_fragments
    locator = context.locators[0]
    locator.bbox = [1, 2, 3, 4]
    assert locator.page_no != primary.locators[0].page_no
    assert len(coverage_quote_options(source, disclosure_only=True)) == 1
    locator.page_no = primary.locators[0].page_no
    locator.table_ordinal = None
    assert [x.option_id for x in coverage_quote_options(source, disclosure_only=True)] == [
        "quote-0-0",
        "quote-0-1",
    ]
    assert render_answer(source, ["quote-0-1"])["citations"][0]["quote"] == context.quote
    assert len(coverage_quote_options(source)) == 1
    locator.table_ordinal = 1
    assert len(coverage_quote_options(source, disclosure_only=True)) == 1


@pytest.mark.parametrize("disclosure_only", [False, True])
async def test_model_sees_complete_later_fragment_and_render_uses_exact_same_quote(
    monkeypatch, disclosure_only
):
    source = multiple_hits()
    source.items[1].source_fragments[0].quote += " full original paragraph" * 200
    captured = []

    class Sender:
        def __init__(self, *args, **kwargs):
            pass

        def bind(self, endpoint, body):
            captured.append(body)

            async def send(client, headers):
                return httpx.Response(
                    200,
                    request=httpx.Request("POST", "https://fixture.invalid"),
                    json={
                        "choices": [
                            {
                                "finish_reason": "stop",
                                "message": {
                                    "content": (
                                        '{"ids":["quote-1-0"],"complete":true,"missing":[],'
                                        '"support":[{"id":"quote-1-0",'
                                        '"quote":"Security incidents"}]}'
                                    )
                                },
                            }
                        ]
                    },
                )

            return send

    monkeypatch.setattr("app.api.routers.upload_product.BudgetSender", Sender)
    config = SimpleNamespace(
        file=SimpleNamespace(
            ingest=SimpleNamespace(product_models_enabled=True), llm=SimpleNamespace(timeout_s=5)
        ),
        llm_model="fixture",
        llm_api_key=None,
        llm_base_url="https://fixture.invalid",
    )
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(config=config, ingest=SimpleNamespace(factory=None))
        )
    )
    selected = await select_quotes(request, source, "fixture", disclosure_only=disclosure_only)
    assert selected.ids == ["quote-1-0"] and selected.coverage == "complete"
    import json

    sent = json.loads(captured[0]["messages"][1]["content"])["evidence"]
    prompt = captured[0]["messages"][0]["content"]
    assert ("同题问确认时点及计量方法时" in prompt) is disclosure_only
    assert captured[0].get("temperature") == (0 if disclosure_only else None)
    assert len(sent) == 2
    expected = source.items[1].source_fragments[0].quote
    assert len(expected) > 2500 and sent[1]["quote"] == expected
    assert [option["id"] for option in sent] == ["quote-0-0", "quote-1-0"]
    rendered = render_answer(source, selected.ids)
    assert expected in rendered["answer"]
    assert rendered["citations"][0]["quote"] == sent[1]["quote"]


@pytest.mark.parametrize("control", ["\x12", "\x7f", "\x85"])
@pytest.mark.parametrize("all_unreadable", [False, True])
async def test_control_encoded_source_is_preserved_but_never_sent_to_model(
    monkeypatch, control, all_unreadable
):
    import json

    source = multiple_hits()
    source.items[0].source_fragments[0].quote = "Encoded" + control + "font text"
    source.items[1].source_fragments[0].quote = (
        "Encoded" + control + "font text" if all_unreadable else "Readable policy.\n\t\f原文。"
    )
    original = source.model_copy(deep=True)
    calls = []

    class Sender:
        def __init__(self, *args, **kwargs):
            pass

        def bind(self, endpoint, body):
            sent = json.loads(body["messages"][1]["content"])["evidence"]
            calls.append(sent)

            async def send(client, headers):
                return httpx.Response(
                    200,
                    request=httpx.Request("POST", endpoint),
                    json={
                        "choices": [
                            {
                                "finish_reason": "stop",
                                "message": {
                                    "content": json.dumps(
                                        {
                                            "ids": ["quote-1-0"],
                                            "complete": True,
                                            "missing": [],
                                            "support": [
                                                {"id": "quote-1-0", "quote": "Readable policy."}
                                            ],
                                        }
                                    )
                                },
                            }
                        ]
                    },
                )

            return send

    monkeypatch.setattr(upload_product, "BudgetSender", Sender)
    config = SimpleNamespace(
        file=SimpleNamespace(
            ingest=SimpleNamespace(product_models_enabled=True), llm=SimpleNamespace(timeout_s=5)
        ),
        llm_model="fixture",
        llm_api_key=None,
        llm_base_url="https://fixture.invalid",
    )
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(config=config, ingest=SimpleNamespace(factory=None))
        )
    )
    decision = await select_quotes(request, source, "fixture")
    assert source.items == original.items
    assert any("不可打印控制字符" in warning for warning in source.warnings)
    if all_unreadable:
        assert calls == [] and decision.coverage == "unavailable"
    else:
        assert decision.coverage == "complete" and decision.ids == ["quote-1-0"]
        assert calls == [[{"id": "quote-1-0", "quote": source.items[1].source_fragments[0].quote}]]


@pytest.mark.parametrize("text", ["long source " * 6000, "完整原文" * 6000], ids=["ascii", "utf8"])
@pytest.mark.parametrize("oversized_first", [False, True])
async def test_quote_capacity_keeps_whole_ranked_fragments_or_skips_model(
    monkeypatch, text, oversized_first
):
    import json

    source = multiple_hits()
    source.items[int(not oversized_first)].source_fragments[0].quote = text
    original = source.model_copy(deep=True)
    calls = []

    class Sender:
        def __init__(self, *args, **kwargs):
            pass

        def bind(self, endpoint, body):
            assert len(str(body["messages"]).encode()) <= LLM_MAX_MESSAGE_BYTES
            sent = json.loads(body["messages"][1]["content"])["evidence"]
            calls.append(sent)

            async def send(client, headers):
                return httpx.Response(
                    200,
                    request=httpx.Request("POST", endpoint),
                    json={
                        "choices": [
                            {
                                "finish_reason": "stop",
                                "message": {
                                    "content": json.dumps(
                                        {
                                            "ids": [sent[0]["id"]],
                                            "complete": True,
                                            "missing": [],
                                            "support": [sent[0]],
                                        }
                                    )
                                },
                            }
                        ]
                    },
                )

            return send

    monkeypatch.setattr(upload_product, "BudgetSender", Sender)
    config = SimpleNamespace(
        file=SimpleNamespace(
            ingest=SimpleNamespace(product_models_enabled=True), llm=SimpleNamespace(timeout_s=5)
        ),
        llm_model="fixture",
        llm_api_key=None,
        llm_base_url="https://fixture.invalid",
    )
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(config=config, ingest=SimpleNamespace(factory=None))
        )
    )
    decision = await select_quotes(request, source, "fixture")
    assert source.items == original.items
    assert source.query == original.query
    assert any("仅核验" in warning for warning in source.warnings)
    if oversized_first:
        assert calls == [] and decision.coverage == "unavailable"
    else:
        assert decision.ids == ["quote-0-0"] and decision.coverage == "complete"
        assert calls == [
            [{"id": "quote-0-0", "quote": original.items[0].source_fragments[0].quote}]
        ]


def test_unknown_selection_and_missing_locator_cannot_create_original_quote():
    source = multiple_fragments()
    for fragment in source.items[0].source_fragments:
        fragment.locators = []
    assert quote_options(source) == []
    result = render_answer(source, ["invented", "quote-0-1"])
    assert not result["citations"] and "Security incidents" not in result["answer"]


def test_one_selected_fragment_produces_one_citation_when_fragments_repeat():
    source = multiple_fragments()
    selected = source.items[0].source_fragments[1]
    source.items[0].source_fragments.append(deepcopy(selected))

    result = render_answer(source, ["quote-0-1"])

    assert len(result["citations"]) == 1
    assert result["citations"][0]["quote"] == selected.quote


async def test_answer_preserves_local_citations_when_model_selection_fails(monkeypatch):
    source = multiple_fragments()
    source.route = "text_retrieval"
    source.sufficiency = "sufficient"
    doc_id = UUID(source.items[0].source_fragments[0].doc_id)
    session = SimpleNamespace(
        execute=AsyncMock(), scalar=AsyncMock(return_value=0), add=Mock(), commit=AsyncMock()
    )

    @asynccontextmanager
    async def factory():
        yield session

    config = SimpleNamespace(file=ConfigFile())
    config.file.answer_presentation.enabled = False
    config.file.answer_synthesis.enabled = False
    request = SimpleNamespace(
        state=SimpleNamespace(product_principal="fixture", allowed_doc_ids={doc_id}),
        app=SimpleNamespace(
            state=SimpleNamespace(config=config, ingest=SimpleNamespace(factory=factory))
        ),
    )
    monkeypatch.setattr(
        retrieve, "_deps", lambda request: retrieve.RetrievalDeps(factory, None, None)
    )
    monkeypatch.setattr(retrieve, "run_evidence_retrieval", AsyncMock())
    monkeypatch.setattr(retrieve, "bundle_to_model", lambda evidence: source)
    monkeypatch.setattr(upload_product, "bundle_exit", lambda evidence: None)
    monkeypatch.setattr(upload_product, "select_quotes", AsyncMock(side_effect=ValueError))

    result = await upload_product.answer(
        request,
        RetrieveRequest(query=source.query, allowed_doc_ids=[doc_id], entity_name="fixture"),
    )

    assert result["sufficiency"] == "insufficient"
    assert result["evidence"]["text_coverage"] == "unavailable"
    assert "text_support_unavailable" in result["evidence"]["reason_codes"]
    assert "模型证据选择不可用" in result["warnings"][0]
    first, relevant = source.items[0].source_fragments
    assert relevant.quote in {citation["quote"] for citation in result["citations"]}
    assert result["answer"].index(relevant.quote) < result["answer"].index(first.quote)


def test_coverage_veto_downgrades_calibrated_relevance_and_preserves_original():
    source = multiple_fragments()
    source.sufficiency = "sufficient"
    selection = parse_quote_decision(
        {
            "ids": ["quote-0-1"],
            "complete": False,
            "missing": ["individual approval records"],
            "support": [],
        },
        {option.option_id: option.fragment.quote for option in quote_options(source)},
    )
    apply_text_coverage(source, selection.coverage)
    rendered = render_answer(source, selection.ids)
    assert rendered["sufficiency"] == "insufficient"
    assert "text_support_incomplete" in rendered["evidence"]["reason_codes"]
    assert len(rendered["citations"]) == 1


def test_complete_claim_accepts_source_line_breaks():
    selection = parse_quote_decision(
        {
            "ids": ["quote-0-1"],
            "complete": True,
            "missing": [],
            "support": [{"id": "quote-0-1", "quote": "translated at the average exchange rate"}],
        },
        {"quote-0-1": "Revenue and expenses are translated at the average \nexchange rate."},
    )
    assert selection.coverage == "complete"
    assert selection.ids == ["quote-0-1"]


@pytest.mark.parametrize(
    ("source", "witness", "valid"),
    [
        ("經營活動產生的現\r\n 金流量淨額減少", "現金流量淨額減少", True),
        ("現 金流量淨額減少", "現金流量淨額減少", False),
        ("現\n\n金流量淨額減少", "現金流量淨額減少", False),
        ("現\n金流量淨額減少", "現金流量淨額增加", False),
        ("现金流量 12\n34 元", "现金流量 1234 元", False),
    ],
)
def test_han_line_wrap_preserves_non_layout_content(source, witness, valid):
    quotes = {"quote-0-0": source}
    payload = {
        "ids": ["quote-0-0"],
        "complete": True,
        "missing": [],
        "support": [{"id": "quote-0-0", "quote": witness}],
    }
    if valid:
        assert parse_quote_decision(payload, quotes).coverage == "complete"
    else:
        with pytest.raises(ValueError, match="支撑片段无法回查"):
            parse_quote_decision(payload, quotes)


def _table_payload(span):
    return {
        "ids": ["quote-0-0"],
        "complete": True,
        "missing": [],
        "support": [{"id": "quote-0-0", "quote": span}],
    }


def test_table_separators_recover_original_source_lines():
    original = "经营活动净额 \r\n 29,369.66 \r\n 56,398.17 \r\n -47.93%"
    quotes = {"quote-0-0": f"现金流\r\n{original} \r\n下一行"}
    payload = _table_payload("经营活动净额 | 29,369.66 | 56,398.17 | -47.93%")
    with pytest.raises(ValueError, match="支撑片段无法回查"):
        parse_quote_decision(payload, quotes)
    result = parse_quote_decision(payload, quotes, allow_table_separators=True)
    assert result.coverage == "complete"
    assert result.witnesses == (("quote-0-0", original),)


@pytest.mark.parametrize(
    ("source", "span"),
    [
        ("经营活动净额\n29,369.66\n-47.93%", "投资活动净额 | 29,369.66 | -47.93%"),
        ("经营活动净额\n29,369.66\n-47.93%", "经营活动净额 | 29,369.67 | -47.93%"),
        ("经营活动净额\n29369", "经营活动净额 | 2936"),
        ("129369\n-47.93%", "29369 | -47.93%"),
        ("经营活动净额 29,369.66", "经营活动净额 | 29,369.66"),
        ("经营活动净额\n\n29,369.66", "经营活动净额 | 29,369.66"),
        ("经营活动净额\n另一个项目\n29,369.66", "经营活动净额 | 29,369.66"),
        ("经营活动净额\n29,369.66\n经营活动净额\n29,369.66", "经营活动净额 | 29,369.66"),
        ("100\n100\n100", "100 | 100"),
        ("经营活动净额", "经营活动净额 | 29,369.66"),
    ],
)
def test_table_separators_reject_unanchored_or_ambiguous_witnesses(source, span):
    quotes = {"quote-0-0": source, "quote-0-1": "29,369.66"}
    with pytest.raises(ValueError, match="支撑片段无法回查"):
        parse_quote_decision(_table_payload(span), quotes, allow_table_separators=True)


@pytest.mark.parametrize("invalid", [None, "unknown_id", "duplicate", "witness", "missing"])
def test_incomplete_overselection_validates_every_reference_before_limiting_display(invalid):
    quotes = {f"quote-{index}-0": f"Policy paragraph {index}." for index in range(4)}
    payload = {
        "ids": list(quotes),
        "complete": False,
        "missing": ["每位销售人员的佣金计算工作底稿"],
        "support": [{"id": "quote-3-0", "quote": quotes["quote-3-0"]}],
    }
    if invalid == "unknown_id":
        payload["ids"][3] = "invented"
    elif invalid == "duplicate":
        payload["ids"][3] = payload["ids"][0]
    elif invalid == "witness":
        payload["support"][0]["quote"] = "An unsupported claim."
    elif invalid == "missing":
        payload["missing"] = []
    if invalid:
        with pytest.raises(ValueError):
            parse_quote_decision(payload, quotes)
    else:
        decision = parse_quote_decision(payload, quotes)
        assert decision.ids == list(quotes)[:3]
        assert decision.coverage == "incomplete"
        source = multiple_fragments()
        source.sufficiency = "sufficient"
        apply_text_coverage(source, decision.coverage)
        assert source.sufficiency == "insufficient"


@pytest.mark.parametrize("omit_last_witness", [False, True])
def test_complete_selection_keeps_all_required_sources_and_checks_every_witness(omit_last_witness):
    quotes = {f"quote-{index}-0": f"Required clause {index}." for index in range(4)}
    payload = {
        "ids": list(quotes),
        "complete": True,
        "missing": [],
        "support": [{"id": key, "quote": quote} for key, quote in quotes.items()],
    }
    if omit_last_witness:
        payload["support"].pop()
        with pytest.raises(ValueError, match="逐条原文支撑"):
            parse_quote_decision(payload, quotes)
    else:
        result = parse_quote_decision(payload, quotes)
        assert result.coverage == "complete" and result.ids == list(quotes)


@pytest.mark.parametrize("second_witness", ["included in interest expense", "included in revenue"])
def test_multiple_requirements_can_have_separate_witnesses_in_one_fragment(second_witness):
    payload = {
        "ids": ["quote-0-1"],
        "complete": True,
        "missing": [],
        "support": [
            {"id": "quote-0-1", "quote": "amortized using the straight-line method"},
            {"id": "quote-0-1", "quote": second_witness},
        ],
    }
    quotes = {
        "quote-0-1": "Issuance costs are amortized using the straight-line method. "
        "Amortization is included in interest expense."
    }
    if second_witness == "included in interest expense":
        result = parse_quote_decision(payload, quotes)
        assert result.coverage == "complete" and result.ids == ["quote-0-1"]
    else:
        with pytest.raises(ValueError, match="无法回查"):
            parse_quote_decision(payload, quotes)


@pytest.mark.parametrize(
    ("witness", "matches"),
    [
        ("Recognize revenue on redemption. ... Estimate breakage proportionally.", True),
        ("Recognize revenue on redemption.…Estimate breakage proportionally.", True),
        ("Recognize revenue on redemption.…… Estimate breakage proportionally.", True),
        ("Recognize revenue on redemption....Estimate breakage proportionally.", False),
        ("Estimate breakage proportionally. … Recognize revenue on redemption.", False),
        ("Recognize revenue on redemption. … Recognize breakage immediately.", False),
        ("…Recognize revenue on redemption.", False),
        ("Recognize revenue on redemption.…", False),
    ],
)
def test_complete_claim_verifies_excerpts_separated_by_an_omission(witness, matches):
    payload = {
        "ids": ["quote-0-1"],
        "complete": True,
        "missing": [],
        "support": [{"id": "quote-0-1", "quote": witness}],
    }
    quotes = {
        "quote-0-1": "Recognize revenue on redemption. This applies to gift cards. "
        "Estimate breakage proportionally."
    }
    if matches:
        assert parse_quote_decision(payload, quotes).coverage == "complete"
    else:
        with pytest.raises(ValueError, match="无法回查"):
            parse_quote_decision(payload, quotes)


def test_complete_claim_rejects_a_witness_absent_from_selected_quote():
    with pytest.raises(ValueError, match="无法回查"):
        parse_quote_decision(
            {
                "ids": ["quote-0-1"],
                "complete": True,
                "missing": [],
                "support": [{"id": "quote-0-1", "quote": "approved every item"}],
            },
            {"quote-0-1": "The company reviews inventory for obsolescence."},
        )


@pytest.mark.parametrize(
    ("span", "original", "valid"),
    [
        (
            "（1）经营活动现金流量净额：2023年净流入89,687百万元，同比下降18.3%。",
            "（ 1 ）经营活动现金流量净额： 2023 年净流 入 89,687 百万元，同比下降 18.3% 。",
            True,
        ),
        ("收到货款增多； …", "收到货款增多； 其他事项。", True),
        ("收到货款增多； ...", "收到货款增多； 其他事项。", True),
        ("…", "收到货款增多； 其他事项。", False),
        ("收到货款增多 …", "收到货款减少。", False),
        ("收到货款增多 …", "收到货款增多； 收到货款增多。", False),
        ("本期合计123万元。", "本期合计12 3万元。", False),
        ("本期合计23万元。", "本期合计1 23万元。", False),
        ("本期收到货款。", "本期收到\n\n货款。", False),
        ("Income increased. …", "Incomeincreased. Other matters.", False),
    ],
)
def test_disclosure_recovers_only_a_unique_contiguous_pdf_excerpt(span, original, valid):
    payload = {
        "ids": ["quote-0-0"],
        "complete": True,
        "missing": [],
        "support": [{"id": "quote-0-0", "quote": span}],
    }
    quotes = {"quote-0-0": original}
    if valid:
        result = parse_quote_decision(payload, quotes, allow_table_separators=True)
        assert result.coverage == "complete"
        assert result.witnesses[0][1] in original
        assert not result.witnesses[0][1].endswith(("…", "..."))
    else:
        with pytest.raises(ValueError, match="无法回查"):
            parse_quote_decision(payload, quotes, allow_table_separators=True)


def test_complete_claim_still_rejects_unwitnessed_selected_fragments():
    with pytest.raises(ValueError, match="逐条原文支撑"):
        parse_quote_decision(
            {
                "ids": ["quote-0-0", "quote-1-0", "quote-2-0"],
                "complete": True,
                "missing": [],
                "support": [{"id": "quote-0-0", "quote": "The recognition policy."}],
            },
            {
                "quote-0-0": "The recognition policy.",
                "quote-1-0": "Related overview.",
                "quote-2-0": "Additional context.",
            },
        )
