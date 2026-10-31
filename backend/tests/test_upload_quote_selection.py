"""原文选择协议的技术边界；不作为独立业务标签或校准样本。"""

from copy import deepcopy
from types import SimpleNamespace

import httpx

from app.api.product_quotes import local_quote_selection, quote_options
from app.api.routers.upload_product import render_answer, select_quotes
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


async def test_model_sees_complete_later_fragment_and_render_uses_exact_same_quote(monkeypatch):
    source = multiple_fragments()
    source.items[0].source_fragments[1].quote += " full original paragraph" * 200
    captured = []

    class Sender:
        def __init__(self, *args):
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
                                "message": {"content": '{"ids":["quote-0-1"]}'},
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
    selected = await select_quotes(request, source, "fixture")
    assert selected == ["quote-0-1"]
    import json

    sent = json.loads(captured[0]["messages"][1]["content"])["evidence"]
    assert len(sent) == 2
    expected = source.items[0].source_fragments[1].quote
    assert len(expected) > 2500 and sent[1]["quote"] == expected
    rendered = render_answer(source, selected)
    assert expected in rendered["answer"]
    assert rendered["citations"][0]["quote"] == sent[1]["quote"]


def test_unknown_selection_and_missing_locator_cannot_create_original_quote():
    source = multiple_fragments()
    for fragment in source.items[0].source_fragments:
        fragment.locators = []
    assert quote_options(source) == []
    result = render_answer(source, ["invented", "quote-0-1"])
    assert not result["citations"] and "Security incidents" not in result["answer"]
