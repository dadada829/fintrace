"""实际三项失败的无模型恢复；边界不得改变语义、判断或原文规则。"""

import copy
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_support_certificates import validate_certificate
from scripts.p3_support_response_recovery import (
    close_json_containers,
    original_quote_span,
    recover_saved_response,
)

FIXTURE = Path(__file__).parent / "fixtures/p3/support-response-failures-v1.zip"


def real_case(index):
    with zipfile.ZipFile(FIXTURE) as archive:
        return json.loads(archive.read(f"{index:03d}.json"))


@pytest.mark.parametrize("index,quotes,suffix", [(3, 1, ""), (13, 0, "]}"), (39, 3, "")])
def test_three_real_failures_recover_exact_source_without_new_model_call(index, quotes, suffix):
    case = real_case(index)
    before = copy.deepcopy(case)
    result, receipt = recover_saved_response(case["bundle"], case)
    assert case == before
    assert receipt["model_calls"] == 0
    assert receipt["decision_unchanged"] and receipt["conditions_unchanged"]
    assert not receipt["semantic_accuracy_accepted"]
    assert len(receipt["source_quote_spans"]) == quotes
    assert receipt["appended_json_delimiters"] == suffix
    validate_certificate(case["bundle"], result.model_dump())
    for cert in result.certificates:
        for citation in cert.citations:
            text = case["bundle"]["items"][citation.item_index]["source_fragments"][
                citation.fragment_index
            ]["quote"]
            assert citation.quote in text
    for span in receipt["source_quote_spans"]:
        source = case["bundle"]["items"][span["item_index"]]["source_fragments"][
            span["fragment_index"]
        ]["quote"]
        exact = source[span["start"] : span["end"]]
        assert hashlib.sha256(exact.encode()).hexdigest() == span["original_quote_sha256"]


@pytest.mark.parametrize(
    "text",
    [
        '{"decision":"supported",',  # 缺字段不能补。
        '{"decision":"suppor',  # 缺字符串不能补。
        '{"x":1',  # 未闭合标量不能猜最后一位数字。
        '{"x":[1,}',  # 中间语法损坏。
        '{"x":[],"x":[]}',  # 重复键不能取最后一个冒充唯一结构。
    ],
)
def test_recovery_rejects_non_container_json_damage_and_duplicate_keys(text):
    with pytest.raises(ValueError, match="support_recovery_"):
        close_json_containers(text)


@pytest.mark.parametrize(
    "source,quote",
    [
        ("not now", "notnow"),  # 英文词边界必须保留。
        ("1 000", "1000"),  # 数字分隔不能被删除。
        ("risk-control", "risk control"),  # 标点不能改写。
        ("金额为10亿元", "金额为11亿元"),
        ("支持成立", "不支持成立"),
        ("同一\n原文；同一原文", "同一原文"),  # 排版等价匹配不唯一。
    ],
)
def test_quote_span_rejects_semantic_changes_or_ambiguous_sources(source, quote):
    with pytest.raises(ValueError, match="support_recovery_"):
        original_quote_span(source, quote)


def test_unique_source_span_preserves_original_nbsp_and_cjk_line_breaks():
    source = "前缀 Item\u00a08; 市场风\n险控制。后缀"
    start, end = original_quote_span(source, "Item 8; 市场风险控制。")
    assert source[start:end] == "Item\u00a08; 市场风\n险控制。"


def test_original_negative_or_unknown_never_becomes_supported():
    case = real_case(13)
    body = json.loads(case["http_attempts"][-1]["response_text"])
    body["choices"][0]["message"]["content"] = (
        '{"decision":"unknown","conditions":[{"text":"未确认关系",'
        '"decision":"unknown"}],"certificates":[]'
    )
    case["http_attempts"][-1]["response_text"] = json.dumps(body)
    result, receipt = recover_saved_response(case["bundle"], case)
    assert result.decision == "unknown" and not result.certificates
    assert receipt["decision_unchanged"]


def test_recovery_rejects_truncation_and_does_not_choose_a_later_better_response():
    case = real_case(3)
    body = json.loads(case["http_attempts"][-1]["response_text"])
    body["choices"][0]["finish_reason"] = "length"
    case["http_attempts"][-1]["response_text"] = json.dumps(body)
    case["http_attempts"].append(real_case(13)["http_attempts"][-1])
    with pytest.raises(ValueError, match="initial_response_not_complete"):
        recover_saved_response(case["bundle"], case)


def test_strict_original_quote_validator_still_rejects_unrestored_layout():
    case = real_case(3)
    content = json.loads(case["http_attempts"][-1]["response_text"])["choices"][0]["message"][
        "content"
    ]
    with pytest.raises(ValueError, match="quote_not_in_original"):
        validate_certificate(case["bundle"], json.loads(content))


def test_recovery_does_not_consume_labels_and_preserves_unknown_fields_rejection():
    case = real_case(3)
    case["support_label"] = 0
    result, receipt = recover_saved_response(case["bundle"], case)
    case["support_label"] = 1
    assert recover_saved_response(case["bundle"], case) == (result, receipt)
    body = json.loads(case["http_attempts"][-1]["response_text"])
    value = json.loads(body["choices"][0]["message"]["content"])
    value["confidence"] = 1
    body["choices"][0]["message"]["content"] = json.dumps(value)
    case["http_attempts"][-1]["response_text"] = json.dumps(body)
    with pytest.raises(ValueError):
        recover_saved_response(case["bundle"], case)
