"""动作参数规范化协议（协议版本 1）的单元测试。

覆盖 ADR-0034 D2 的登记规则：Decimal 字符串、键排序、缺失/null 区分、
Unicode NFC、float 拒绝、hash 重算一致。
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.runs.canonical import (
    CANONICALIZATION_VERSION,
    CanonicalizationError,
    canonical_args_sha256,
    canonical_json,
    prepare_canonical_args,
    to_storable,
    verify_canonical_args,
)


def test_protocol_version_is_stable() -> None:
    assert CANONICALIZATION_VERSION == "1"


def test_decimal_becomes_plain_string_not_float() -> None:
    storable, text, digest = prepare_canonical_args({"amount": Decimal("1.10")})
    assert storable == {"amount": "1.10"}
    assert '"amount":"1.10"' in text
    assert len(digest) == 64
    # 同一语义必须同一 hash：Decimal("1.1") 与 Decimal("1.10") 数值相等但文本不同，
    # 协议按文本区分（调用方负责输入干净）；这里只锁定"不经过 float"。
    assert to_storable(Decimal("0.1")) == "0.1"


def test_float_is_rejected() -> None:
    with pytest.raises(CanonicalizationError):
        prepare_canonical_args({"ratio": 0.1})
    with pytest.raises(CanonicalizationError):
        canonical_json({"ratio": 1.0})


def test_key_order_is_sorted_and_stable() -> None:
    first = prepare_canonical_args({"b": 1, "a": 2, "中": 3})
    second = prepare_canonical_args({"中": 3, "a": 2, "b": 1})
    assert first[1] == second[1] == '{"a":2,"b":1,"中":3}'
    assert first[2] == second[2]


def test_missing_key_differs_from_null() -> None:
    _, _, missing_hash = prepare_canonical_args({"a": 1})
    _, null_text, null_hash = prepare_canonical_args({"a": 1, "b": None})
    assert missing_hash != null_hash
    assert '"b":null' in null_text


def test_nested_structures() -> None:
    storable, text, _ = prepare_canonical_args(
        {"docs": ["d1", "d2"], "opts": {"deep": {"list": [1, 2, {"k": "v"}]}}}
    )
    assert isinstance(storable, dict)  # 顶层必须是对象（协议规则）
    assert storable["docs"] == ["d1", "d2"]
    assert text == '{"docs":["d1","d2"],"opts":{"deep":{"list":[1,2,{"k":"v"}]}}}'


def test_unicode_is_nfc_normalized() -> None:
    composed = "é"  # é
    decomposed = "é"  # e + ́
    _, text, digest = prepare_canonical_args({"name": decomposed})
    assert digest == canonical_args_sha256({"name": composed})
    assert text == '{"name":"é"}'


def test_top_level_must_be_object() -> None:
    with pytest.raises(CanonicalizationError):
        prepare_canonical_args([1, 2, 3])


def test_unknown_type_is_rejected() -> None:
    with pytest.raises(CanonicalizationError):
        prepare_canonical_args({"blob": b"\x00"})


def test_verify_accepts_matching_and_rejects_tampered() -> None:
    storable, _, digest = prepare_canonical_args({"scope": {"docs": ["a"]}})
    verify_canonical_args(storable, digest)  # 不抛异常
    tampered = {"scope": {"docs": ["b"]}}
    with pytest.raises(CanonicalizationError):
        verify_canonical_args(tampered, digest)


def test_recompute_from_jsonb_roundtrip_matches() -> None:
    """模拟 jsonb 反序列化产物（Decimal 已变字符串）重算一致。"""
    _storable, _, digest = prepare_canonical_args({"v": Decimal("12.34"), "n": 3})
    roundtripped = {"v": "12.34", "n": 3}  # jsonb 读回来的形态
    assert canonical_args_sha256(roundtripped) == digest
    verify_canonical_args(roundtripped, digest)
