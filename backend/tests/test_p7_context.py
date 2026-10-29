"""P7 上下文压缩/审计单元测试（确定性规则，不发送模型）。"""

from __future__ import annotations

import uuid

from app.diligence.analysis import prepare_draft
from app.p7.context import (
    ContextPolicy,
    ContextSection,
    TokenCounter,
    attribution_audit,
    compress_sections,
)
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
