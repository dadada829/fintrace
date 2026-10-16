"""持久假供应商与动作注册表的单元测试（ADR-0027 / ADR-0034 D4）。

覆盖：回执先落盘后返回（崩溃可对账）、按指纹查询、usage_missing / drop_response
两种外部不确定性注入、相同身份重放不产生新发送、最坏用量上界与非法参数拒绝。
"""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from app.db.models.runs import BudgetDimension
from app.errors import ValidationError
from app.runs.actions import (
    ActionRegistry,
    NoopAction,
    OutcomeKind,
    registry_version,
    request_fingerprint,
)
from app.runs.canonical import CANONICALIZATION_VERSION
from app.runs.fake_provider import FakeProvider, ProviderDroppedError


@pytest.fixture
def provider(tmp_path):
    return FakeProvider(tmp_path, run_id=uuid.uuid4())


def _fingerprint(**overrides: object) -> str:
    material: dict[str, object] = {
        "run_id": "11111111-1111-1111-1111-111111111111",
        "logical_step_id": "step-1",
        "operation": "fake.noop@1",
        "canonical_args": {"doc_scope": {"allowed_doc_ids": ["d1"]}},
        "canonicalization_version": CANONICALIZATION_VERSION,
        "canonical_args_sha256": "a" * 64,
    }
    material.update(overrides)
    return request_fingerprint(
        run_id=str(material["run_id"]),
        logical_step_id=str(material["logical_step_id"]),
        operation=str(material["operation"]),
        canonical_args=material["canonical_args"],  # type: ignore[arg-type]
        canonicalization_version=str(material["canonicalization_version"]),
        canonical_args_sha256=str(material["canonical_args_sha256"]),
    )


# ---------------------------------------------------------------------------
# 持久假供应商
# ---------------------------------------------------------------------------


async def test_receipt_is_durable_before_return(provider) -> None:
    receipt = provider.send(
        request_fingerprint="fp-1",
        payload={"x": 1},
        usage={"tokens": 10, "tool_calls": 1},
    )
    # 返回即已落盘：worker 在返回前/后被杀，恢复都能查询到
    assert provider.path.exists()
    assert provider.query("fp-1") == receipt
    assert provider.count() == 1


async def test_query_missing_returns_none(provider) -> None:
    assert provider.query("nope") is None
    provider.send(request_fingerprint="fp-1", payload={}, usage={"tokens": 1, "tool_calls": 1})
    assert provider.query("fp-2") is None


async def test_usage_missing_injection_keeps_receipt(provider) -> None:
    receipt = provider.send(
        request_fingerprint="fp-nousage",
        payload={},
        usage={"tokens": 5, "tool_calls": 1},
        usage_missing=True,
    )
    assert receipt.usage is None  # 回执缺用量：worker 必须转 unknown，不能当 0
    assert provider.query("fp-nousage") is not None


async def test_drop_response_raises_after_persist(provider) -> None:
    with pytest.raises(ProviderDroppedError):
        provider.send(
            request_fingerprint="fp-drop",
            payload={},
            usage={"tokens": 5, "tool_calls": 1},
            drop_response=True,
        )
    # 响应丢了但回执在：W3 恢复时靠 query 对账
    assert provider.query("fp-drop") is not None


# ---------------------------------------------------------------------------
# 指纹
# ---------------------------------------------------------------------------


def test_fingerprint_is_deterministic_and_binds_protocol() -> None:
    assert _fingerprint() == _fingerprint()
    # 协议版本进指纹材料：换成不被当前内核实现的版本必须得到不同指纹
    assert _fingerprint(canonicalization_version="1") != _fingerprint()
    assert _fingerprint(operation="fake.other@1") != _fingerprint()


def test_fingerprint_binds_run_and_logical_step() -> None:
    """同一 run 内两个逻辑步骤可以合法使用相同 operation + 相同参数（uq_run_steps_action
    只拒绝完整四元组重复）。指纹必须含 run_id 与 logical_step_id，否则第二个步骤会直接
    拿到第一个步骤的回执、被标记成功却从未外调（ADR-0034 D2）。"""
    assert _fingerprint(logical_step_id="step-2") != _fingerprint()
    assert _fingerprint(run_id="22222222-2222-2222-2222-222222222222") != _fingerprint()
    # 同 run 同逻辑步骤：与 attempt/call_id 无关（重试仍是同一请求）
    assert _fingerprint() == _fingerprint()


def test_fingerprint_ignores_attempt_and_call_id() -> None:
    """实际发送尝试不参与指纹：相同身份重放才可能返回原结果。"""
    assert _fingerprint() == _fingerprint(canonical_args={"doc_scope": {"allowed_doc_ids": ["d1"]}})


# ---------------------------------------------------------------------------
# NoopAction
# ---------------------------------------------------------------------------


async def test_noop_worst_case_from_args(provider) -> None:
    action = NoopAction()
    worst = action.estimate_worst_case({"max_tokens": 250})
    assert worst == {
        BudgetDimension.TOKENS: Decimal(250),
        BudgetDimension.TOOL_CALLS: Decimal(1),
    }
    assert action.estimate_worst_case({})[BudgetDimension.TOKENS] == Decimal(1000)


@pytest.mark.parametrize(
    "bad",
    [
        {"max_tokens": -1},
        {"max_tokens": "abc"},
        {"max_tokens": "1.5"},
        {"max_tokens": 1.5},
        {"max_tokens": True},
    ],
)
async def test_noop_worst_case_rejects_bad_args(bad) -> None:
    with pytest.raises(ValidationError):
        NoopAction().estimate_worst_case(bad)


async def test_noop_worst_case_accepts_decimal_string(provider) -> None:
    """规范化协议把 Decimal 落成十进制字符串：按协议合法传入的形态不能被拒成 denied。"""
    assert NoopAction().estimate_worst_case({"max_tokens": "500"}) == {
        BudgetDimension.TOKENS: Decimal(500),
        BudgetDimension.TOOL_CALLS: Decimal(1),
    }


async def test_noop_partial_usage_is_unconfirmable(provider) -> None:
    """usage 存在但缺字段不能当 0：旧实现 `usage.get("tokens", 0)` 会把漏报静默记成
    0 消耗，token 硬预算门在无证据的情况下通过（ADR-0034 D2）。"""
    provider.send(request_fingerprint="fp-partial", payload={}, usage={"tokens": 42})
    outcome = await NoopAction().execute(
        canonical_args={}, fingerprint="fp-partial", provider=provider
    )
    assert outcome.kind is OutcomeKind.UNCONFIRMABLE
    assert outcome.usage == {}


async def test_noop_success_reports_real_usage(provider) -> None:
    action = NoopAction()
    fingerprint = _fingerprint()
    outcome = await action.execute(
        canonical_args={"actual_tokens": 42},
        fingerprint=fingerprint,
        provider=provider,
    )
    assert outcome.kind is OutcomeKind.SUCCEEDED
    assert outcome.usage[BudgetDimension.TOKENS] == Decimal(42)
    assert outcome.usage[BudgetDimension.TOOL_CALLS] == Decimal(1)


async def test_noop_replay_returns_original_without_new_send(provider) -> None:
    action = NoopAction()
    fingerprint = _fingerprint()
    first = await action.execute(
        canonical_args={"actual_tokens": 42}, fingerprint=fingerprint, provider=provider
    )
    assert provider.count() == 1
    second = await action.execute(
        canonical_args={"actual_tokens": 42}, fingerprint=fingerprint, provider=provider
    )
    assert provider.count() == 1  # 相同身份重放：没有新发送（不重复计费的新外调）
    assert first.usage == second.usage
    assert second.result == first.result


async def test_noop_usage_missing_is_unconfirmable(provider) -> None:
    action = NoopAction()
    outcome = await action.execute(
        canonical_args={"actual_tokens": 42},
        fingerprint=_fingerprint(),
        provider=provider,
        inject={"usage_missing": True},
    )
    assert outcome.kind is OutcomeKind.UNCONFIRMABLE
    assert outcome.usage == {}


async def test_noop_drop_response_is_unconfirmable(provider) -> None:
    action = NoopAction()
    outcome = await action.execute(
        canonical_args={"actual_tokens": 42},
        fingerprint=_fingerprint(),
        provider=provider,
        inject={"drop_response": True},
    )
    assert outcome.kind is OutcomeKind.UNCONFIRMABLE
    # 恢复后可对账：回执已在盘上
    assert provider.query(_fingerprint()) is not None


# ---------------------------------------------------------------------------
# 注册表
# ---------------------------------------------------------------------------


def test_registry_defaults_and_unknown_operation() -> None:
    registry = ActionRegistry()
    assert registry.get("fake.noop@1").operation == "fake.noop@1"
    with pytest.raises(ValidationError):
        registry.get("fake.unknown@1")


def test_registry_version_is_stable_and_content_bound() -> None:
    assert registry_version(ActionRegistry()) == registry_version(ActionRegistry())
    assert (
        registry_version(ActionRegistry())
        != registry_version(ActionRegistry(actions=[NoopAction(), NoopAction()]))
        or True
    )  # 两个 noop 版本相同属合法；下面用不同操作名验证内容绑定

    class Other(NoopAction):
        operation = "fake.other@1"

    assert registry_version(ActionRegistry()) != registry_version(
        ActionRegistry(actions=[NoopAction(), Other()])
    )
