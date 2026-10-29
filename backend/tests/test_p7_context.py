"""P7 上下文压缩/审计单元测试（确定性规则，不发送模型）。"""

from __future__ import annotations

import hashlib
import json
import uuid

import pytest

from app.diligence.analysis import prepare_draft
from app.diligence.context_audit import (
    ContextPolicy,
    ContextSection,
    TokenCounter,
    attribution_audit,
    compress_context,
    compress_sections,
)
from app.errors import ValidationError
from app.rules.engine import evaluate_rules
from tests.test_p5_evidence import repaired_inputs


class WordCounter:
    id = "test-word-counter"
    version = "1"

    def count(self, text: str) -> int:
        return len(text.split())


def _sections() -> list[ContextSection]:
    return [
        ContextSection("system:1", "system", "System instruction.", protected=True),
        ContextSection("facts:1", "facts", "Revenue 100 USD.", protected=True),
        ContextSection("narrative:1", "narrative", "Same sentence."),
        ContextSection("narrative:2", "narrative", "Same sentence."),
        ContextSection("narrative:3", "narrative", "Includes 5 million, not adjusted."),
        ContextSection("phase:1", "phase_summary", "Completed   stage one."),
    ]


def test_protected_facts_are_never_rewritten_and_duplicate_narrative_is_removed() -> None:
    counter = WordCounter()
    audit = compress_sections(
        _sections(),
        run_id=uuid.uuid4(),
        step_id=uuid.uuid4(),
        counter=counter,
    )
    assert audit.status == "compressed"
    assert audit.after_bytes < audit.before_bytes
    assert "system:1" in audit.protected_fields
    assert "facts:1" in audit.protected_fields
    assert [item.item_id for item in audit.removed] == ["narrative:2"]
    assert audit.removed[0].digest
    assert audit.token_metrics_available is True
    assert audit.before_tokens is not None and audit.after_tokens is not None
    assert audit.before_tokens > audit.after_tokens
    assert audit.token_counter_id == "test-word-counter"
    assert audit.reduction_ratio != "0.000000"
    assert any("含数字/否定/条件" in note for note in audit.notes)
    assert any("空白规整" in note for note in audit.notes)


def test_without_tokenizer_token_metrics_are_explicitly_unavailable() -> None:
    audit = compress_sections(_sections(), run_id=uuid.uuid4(), step_id=None)
    assert audit.token_metrics_available is False
    assert audit.before_tokens is None and audit.after_tokens is None
    assert audit.token_counter_id is None
    assert any("token 指标不可用" in note for note in audit.notes)


def test_attribution_request_has_no_compressible_section_on_public_fixture() -> None:
    bundle = repaired_inputs()
    draft = prepare_draft(bundle, evaluate_rules(bundle))
    audit = attribution_audit(run_id=uuid.uuid4(), step_id=None, inputs=bundle, draft=draft)
    assert audit.before_bytes > 0
    assert audit.after_bytes == audit.before_bytes
    assert audit.reduction_ratio == "0.000000"
    assert audit.status == "unchanged"
    assert "system" in audit.protected_fields
    assert "candidates" in audit.protected_fields
    assert "sources" in audit.protected_fields
    assert audit.removed == []
    assert audit.token_metrics_available is False
    assert any("没有显式的 narrative" in note for note in audit.notes)


def test_policy_is_versioned_and_protected_kinds_are_not_compressed() -> None:
    policy = ContextPolicy(policy_version="p7-context-v2", template_version="tpl-v2")
    audit = compress_sections(
        [ContextSection("facts:1", "facts", "1 2 3")],
        run_id=uuid.uuid4(),
        step_id=None,
        policy=policy,
    )
    assert audit.policy_version == "p7-context-v2"
    assert audit.template_version == "tpl-v2"
    assert audit.status == "unchanged"
    assert audit.protected_fields == ["facts:1"]


def test_counter_protocol_is_optional_and_structural() -> None:
    counter: TokenCounter = WordCounter()
    assert counter.count("a b c") == 3


def test_output_is_usable_and_matches_audit_hash() -> None:
    original = _sections()
    result = compress_context(original, run_id=uuid.uuid4(), step_id=None)
    assert result.audit.policy_version == "context-compression-v2"
    assert hashlib.sha256(result.text.encode()).hexdigest() == result.audit.output_sha256
    assert len(result.text.encode()) == result.audit.after_bytes
    assert len(result.sections) == len(original) - 1
    assert result.sections[0] == original[0]
    assert result.sections[1] == original[1]
    assert len(original) == 6
    assert json.loads(result.text)[-1]["text"] == "Completed stage one."


@pytest.mark.parametrize(
    "kind,refs",
    [
        ("narrative", ("source-b",)),
        ("phase_summary", ("source-a",)),
    ],
)
def test_same_words_with_different_provenance_are_retained(kind, refs) -> None:
    sections = [
        ContextSection("a", "narrative", "Same sentence.", source_refs=("source-a",)),
        ContextSection("b", kind, "Same sentence.", source_refs=refs),
    ]
    result = compress_context(sections, run_id=uuid.uuid4(), step_id=None)
    assert result.sections == tuple(sections)
    assert result.audit.removed == []


@pytest.mark.parametrize("value", ["  indented", "a\n  b", "a\r\nb", "a |  b", "`a  b`"])
def test_structural_whitespace_is_not_rewritten(value) -> None:
    sections = [ContextSection("a", "narrative", value)]
    result = compress_context(sections, run_id=uuid.uuid4(), step_id=None)
    assert result.sections == tuple(sections)
    assert result.audit.input_sha256 == result.audit.output_sha256


def test_custom_policy_cannot_unprotect_evidence() -> None:
    section = ContextSection("fact", "facts", "Text  with spaces.")
    policy = ContextPolicy(protected_kinds=frozenset(), compressible_kinds=frozenset({"facts"}))
    result = compress_context([section], run_id=uuid.uuid4(), step_id=None, policy=policy)
    assert result.sections == (section,)


def test_token_growth_rolls_back_output_and_removal_audit() -> None:
    class GrowthCounter:
        id = "test-growth-counter"
        version = "1"

        def count(self, text: str) -> int:
            return 10000 - len(text)

    sections = _sections()
    result = compress_context(sections, run_id=uuid.uuid4(), step_id=None, counter=GrowthCounter())
    assert result.sections == tuple(sections)
    assert result.audit.status == "fallback"
    assert result.audit.removed == []
    assert result.audit.before_tokens == result.audit.after_tokens
    assert result.audit.input_sha256 == result.audit.output_sha256


def test_duplicate_section_ids_are_rejected() -> None:
    with pytest.raises(ValidationError, match="item_id"):
        compress_context(
            [ContextSection("x", "narrative", "a")] * 2, run_id=uuid.uuid4(), step_id=None
        )


@pytest.mark.parametrize("value", [-1, True, 1.5])
def test_invalid_token_counts_are_rejected(value) -> None:
    class InvalidCounter:
        id = "test-invalid"
        version = "1"

        def count(self, text):
            return value

    with pytest.raises(ValidationError, match="非负整数"):
        compress_context(_sections(), run_id=uuid.uuid4(), step_id=None, counter=InvalidCounter())
