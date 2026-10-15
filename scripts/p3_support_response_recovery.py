"""仅从已保存响应恢复确定的容器闭合及原文排版，不调用模型或改变初判。"""

from __future__ import annotations

import copy
import hashlib
import json
import re

from scripts.p3_support_certificates import SupportResponse, validate_certificate


def _unique_object(pairs: list[tuple]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("support_recovery_duplicate_json_key")
        result[key] = value
    return result


def _load(text: str):
    return json.loads(text, object_pairs_hook=_unique_object)


def close_json_containers(text: str) -> tuple[dict, str]:
    """只补 EOF 处唯一确定的 ]/}；不修复引号、标量、字段或中途语法。"""
    try:
        return _load(text), ""
    except json.JSONDecodeError as exc:
        if exc.pos != len(text.rstrip()) or not text.rstrip().endswith(("}", "]")):
            raise ValueError("support_recovery_not_container_only_eof") from exc
    stack, quoted, escaped = [], False, False
    for char in text:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            stack.append("]" if char == "[" else "}")
        elif char in "]}" and (not stack or stack.pop() != char):
            raise ValueError("support_recovery_unbalanced_json")
    if quoted or not stack:
        raise ValueError("support_recovery_not_container_only_eof")
    suffix = "".join(reversed(stack))
    try:
        return _load(text + suffix), suffix
    except json.JSONDecodeError as exc:
        raise ValueError("support_recovery_not_container_only_eof") from exc


def _cjk(char: str) -> bool:
    return "\u3400" <= char <= "\u9fff" or char in "，。；：！？、（）“”‘’《》【】"


def _layout_view(text: str) -> tuple[str, list[tuple[int, int]]]:
    """保留英文词边界；只忽略 CJK 字符间换行，其他空白折为一个空格。"""
    chars, spans = [], []
    for match in re.finditer(r"\s+|\S", text):
        token = match.group()
        start, end = match.span()
        if token.isspace():
            if (
                ("\n" in token or "\r" in token)
                and start > 0
                and end < len(text)
                and _cjk(text[start - 1])
                and _cjk(text[end])
            ):
                continue
            token = " "
        chars.append(token)
        spans.append((start, end))
    return "".join(chars), spans


def original_quote_span(source: str, quote: str) -> tuple[int, int]:
    view, spans = _layout_view(source)
    needle, _ = _layout_view(quote)
    if not needle.strip():
        raise ValueError("support_recovery_empty_quote")
    start = view.find(needle)
    if start < 0:
        raise ValueError("support_recovery_quote_has_non_layout_difference")
    if view.find(needle, start + 1) >= 0:
        raise ValueError("support_recovery_quote_span_ambiguous")
    return spans[start][0], spans[start + len(needle) - 1][1]


def recover_saved_response(bundle: dict, row: dict) -> tuple[SupportResponse, dict]:
    """固定取第一次完整 200 响应；不挑选修复轮次，不消费标签或评分。"""
    attempt = next((a for a in row["http_attempts"] if a.get("http_status") == 200), None)
    if attempt is None:
        raise ValueError("support_recovery_initial_response_missing")
    choice = _load(attempt["response_text"])["choices"][0]
    if choice.get("finish_reason") != "stop":
        raise ValueError("support_recovery_initial_response_not_complete")
    text = choice["message"]["content"]
    original, suffix = close_json_containers(text)
    # 先执行原有结构校验，禁止借排版修复改字段、条件、判断或索引。
    parsed = SupportResponse.model_validate(original)
    value = copy.deepcopy(parsed.model_dump())
    edits = []
    for certificate in value["certificates"]:
        for citation in certificate["citations"]:
            try:
                item = bundle["items"][citation["item_index"]]
                source = item["source_fragments"][citation["fragment_index"]]["quote"]
            except IndexError as exc:
                raise ValueError("support_recovery_source_index_invalid") from exc
            quote = citation["quote"]
            if quote in source:
                continue
            start, end = original_quote_span(source, quote)
            exact = source[start:end]
            edits.append(
                {
                    "item_index": citation["item_index"],
                    "fragment_index": citation["fragment_index"],
                    "start": start,
                    "end": end,
                    "offset_unit": "python_unicode_codepoints",
                    "model_quote_sha256": hashlib.sha256(quote.encode()).hexdigest(),
                    "original_quote_sha256": hashlib.sha256(exact.encode()).hexdigest(),
                    "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
                }
            )
            citation["quote"] = exact
    result = validate_certificate(bundle, value)
    if not suffix and not edits:
        raise ValueError("support_recovery_response_already_valid")
    if result.decision != original["decision"]:
        raise ValueError("support_recovery_decision_changed")
    return result, {
        "method": "unique_source_layout_span_and_container_only_eof_v1",
        "raw_response_text_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "appended_json_delimiters": suffix,
        "source_quote_spans": edits,
        "model_calls": 0,
        "decision_unchanged": True,
        "conditions_unchanged": result.model_dump()["conditions"] == original["conditions"],
        "semantic_accuracy_accepted": False,
    }
