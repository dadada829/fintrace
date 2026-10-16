"""P4-A 审查修复的回归测试（本轮新增，逐个钉住已修复的缺陷）。

每个用例都对应审查中发现的一条具体缺陷，注释里写清"修复前会怎样"。
覆盖纯函数/内存层；需要真实 PostgreSQL 的用例在 test_p4_review_fixes_integration.py。
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import cast

import pytest

from app.db.models.runs import BudgetDimension, LedgerOp, Run, RunStep
from app.errors import ValidationError
from app.runs.actions import (
    ActionRegistry,
    NoopAction,
    OutcomeKind,
    registry_version,
    request_fingerprint,
)
from app.runs.budget import BudgetError, BudgetState, LedgerEntry, parse_limits
from app.runs.canonical import (
    CANONICALIZATION_VERSION,
    CanonicalizationError,
    prepare_canonical_args,
    to_storable,
)
from app.runs.digest import _spent_of
from app.runs.fake_provider import FakeProvider


def _state(**limits: int) -> BudgetState:
    return BudgetState(
        limits={
            dimension: Decimal(str(limits.get(dimension.value, 0))) for dimension in BudgetDimension
        }
    )


# ---------------------------------------------------------------------------
# H3：budget_limits 文本校验
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad", ["1.0", "1e3", "1E+3", "Infinity", "NaN", "-0", "+1", " 1", "1 "])
def test_parse_limits_rejects_non_canonical_integer_text(bad: str) -> None:
    """修复前只做数值比较，`"1.0"`/`"1e3"`/`"Infinity"` 都被放行，
    落库时撞 DB 的 `^[0-9]+$` CHECK → IntegrityError / HTTP 500 而不是 422。"""
    with pytest.raises(BudgetError):
        parse_limits({"tokens": bad, "tool_calls": "1", "replans": "0"})


def test_parse_limits_does_not_round_fraction() -> None:
    """修复前用 to_integral_value() 判断，`"1.5"` 被舍成 `"2"` 放行 ——
    ADR D2 明令「不以定标舍入代替拒绝小数」。"""
    with pytest.raises(BudgetError):
        parse_limits({"tokens": "1.5", "tool_calls": "1", "replans": "0"})


# ---------------------------------------------------------------------------
# H1：供应商指纹必须绑定 run 与逻辑步骤
# ---------------------------------------------------------------------------


def test_fingerprint_binds_run_and_logical_step() -> None:
    """修复前指纹只由 (operation, args, version, sha256) 决定：同一 run 内两个**不同
    逻辑步骤**用相同 operation + 相同参数是合法计划（uq_run_steps_action 只拒绝完整
    四元组重复），于是第二个步骤会直接拿到第一个步骤的回执、被标记成功却从未外调。"""
    run_a, run_b = str(uuid.uuid4()), str(uuid.uuid4())
    fp_s1 = request_fingerprint(
        run_id=run_a,
        logical_step_id="s1",
        operation="fake.noop@1",
        canonical_args={"max_tokens": 5},
        canonicalization_version=CANONICALIZATION_VERSION,
        canonical_args_sha256="a" * 64,
    )
    fp_s2 = request_fingerprint(
        run_id=run_a,
        logical_step_id="s2",
        operation="fake.noop@1",
        canonical_args={"max_tokens": 5},
        canonicalization_version=CANONICALIZATION_VERSION,
        canonical_args_sha256="a" * 64,
    )
    fp_s1_again = request_fingerprint(
        run_id=run_a,
        logical_step_id="s1",
        operation="fake.noop@1",
        canonical_args={"max_tokens": 5},
        canonicalization_version=CANONICALIZATION_VERSION,
        canonical_args_sha256="a" * 64,
    )
    fp_other_run = request_fingerprint(
        run_id=run_b,
        logical_step_id="s1",
        operation="fake.noop@1",
        canonical_args={"max_tokens": 5},
        canonicalization_version=CANONICALIZATION_VERSION,
        canonical_args_sha256="a" * 64,
    )

    assert fp_s1 != fp_s2, "不同逻辑步骤必须有不同的供应商幂等键"
    assert fp_s1 == fp_s1_again, "同 run 同逻辑步骤必须稳定（重试不变成新请求）"
    assert fp_s1 != fp_other_run, "跨 run 必须隔离"


# ---------------------------------------------------------------------------
# H2：注册表版本必须绑定行为，而不只是操作名
# ---------------------------------------------------------------------------


def test_registry_version_binds_behavior_not_just_names() -> None:
    """修复前 versions() 散列 `{name: action.operation}`，而注册表本身就以 operation
    为键，映射退化成 `{"fake.noop@1": "fake.noop@1"}` —— 改 safe_replay / risk_level
    都不换版本号，ADR-0034 D3「恢复不能换成新版本实现」形同虚设。"""

    class NoopL3(NoopAction):
        safe_replay = False
        risk_level = "L3"

    assert registry_version(ActionRegistry([NoopAction()])) == registry_version(
        ActionRegistry([NoopAction()])
    )
    assert registry_version(ActionRegistry([NoopAction()])) != registry_version(
        ActionRegistry([NoopL3()])
    )


def test_registry_rejects_conflicting_reregistration() -> None:
    """同名 operation 但实现不同：静默覆盖会让"恢复不能换实现"失效。"""
    registry = ActionRegistry([NoopAction()])

    class NoopL3(NoopAction):
        safe_replay = False
        risk_level = "L3"

    with pytest.raises(ValidationError):
        registry.register(NoopL3())
    # 同实现重复注册无害（幂等）
    registry.register(NoopAction())


# ---------------------------------------------------------------------------
# M1：NoopAction 不伪造 usage
# ---------------------------------------------------------------------------


async def test_noop_partial_usage_is_unconfirmable(tmp_path) -> None:
    """修复前 `usage.get("tokens", 0)` 把供应商漏报静默记成 0 消耗 ——
    token 硬预算门在无证据的情况下通过（ADR-0034 D2「缺 usage 不能当 0」）。"""
    provider = FakeProvider(tmp_path, run_id=uuid.uuid4())
    provider.send(request_fingerprint="fp-partial", payload={}, usage={"tokens": 42})
    outcome = await NoopAction().execute(
        canonical_args={}, fingerprint="fp-partial", provider=provider
    )
    assert outcome.kind is OutcomeKind.UNCONFIRMABLE
    assert outcome.usage == {}


async def test_noop_accepts_decimal_string_max_tokens() -> None:
    """修复前只接受 int：规范化协议把 Decimal 落成十进制字符串，按协议合法传入的形态
    会被判成"参数非法"→ denied（实测复现）。"""
    assert NoopAction().estimate_worst_case({"max_tokens": "500"})[BudgetDimension.TOKENS] == (
        Decimal(500)
    )


# ---------------------------------------------------------------------------
# M3 / L13：规范化协议的输入拒绝
# ---------------------------------------------------------------------------


def test_non_string_keys_rejected() -> None:
    """修复前 str(key) 强转把 {1:'a','1':'b'} 静默坍缩成 {'1':'b'}，
    丢掉的参数连 hash 都看不出来（篡改不可检测）。"""
    with pytest.raises(CanonicalizationError):
        to_storable({1: "a", "1": "b"})


def test_lone_surrogate_is_protocol_error() -> None:
    """修复前孤立代理符抛 UnicodeEncodeError，突破模块"统一转 CanonicalizationError"契约。"""
    with pytest.raises(CanonicalizationError):
        prepare_canonical_args({"s": "\ud800"})


def test_decimal_normalization_gives_same_identity() -> None:
    """修复前按**表示**而非**值**散列：Decimal("1.10") 与 Decimal("1.1")、-0 与 0
    数值相等却得到不同 hash → 同一逻辑动作被物化成两行、外调两次、预算双记。"""
    _, _, h1 = prepare_canonical_args({"v": Decimal("1.10")})
    _, _, h2 = prepare_canonical_args({"v": Decimal("1.1")})
    _, _, h3 = prepare_canonical_args({"v": Decimal("-0")})
    _, _, h4 = prepare_canonical_args({"v": Decimal(0)})
    assert h1 == h2
    assert h3 == h4
    assert to_storable(Decimal("1E+2")) == "100"


# ---------------------------------------------------------------------------
# L1 / M8：账本内存态不变量
# ---------------------------------------------------------------------------


def test_duplicate_settle_rejected() -> None:
    """修复前同一 ref 可以 settle 两次（spent 被推两遍），违反
    「每个 ref/维度只允许一次最终 settle」。"""
    state = _state(tokens=10)
    state.reserve("r", {BudgetDimension.TOKENS: Decimal(10)})
    state.settle("r", {BudgetDimension.TOKENS: Decimal(4)})
    with pytest.raises(BudgetError):
        state.settle("r", {BudgetDimension.TOKENS: Decimal(6)})


def test_non_integer_amount_rejected() -> None:
    """修复前小数金额只在 DB CHECK 才炸，且以 IntegrityError 形式逃逸
    （API 路径变 500、worker 路径被吞成 unknown）。"""
    state = _state(tokens=10)
    state.reserve("r", {BudgetDimension.TOKENS: Decimal(10)})
    with pytest.raises(BudgetError):
        state.apply(LedgerEntry(BudgetDimension.TOKENS, LedgerOp.SETTLE, Decimal("1.5"), "r"))


def test_settle_is_all_or_nothing_across_dimensions() -> None:
    """修复前 settle 边算边落账：第 2 个维度抛错时第 1 个维度已推进内存状态。"""
    state = _state(tokens=10, tool_calls=1)
    state.reserve(
        "r", {BudgetDimension.TOKENS: Decimal(10), BudgetDimension.TOOL_CALLS: Decimal(1)}
    )
    with pytest.raises(BudgetError):
        state.settle("r", {BudgetDimension.TOOL_CALLS: Decimal(9)})
    assert state.spent(BudgetDimension.TOOL_CALLS) == Decimal(0)
    assert state.spent(BudgetDimension.TOKENS) == Decimal(0)


def test_release_covers_all_dimensions() -> None:
    """修复前只释放 usage 里出现过的维度：其余维度永久 outstanding，
    run 永远无法收敛成 succeeded（实测 tool_calls 一直 reserved=1）。"""
    state = _state(tokens=100, tool_calls=5)
    state.reserve(
        "r", {BudgetDimension.TOKENS: Decimal(100), BudgetDimension.TOOL_CALLS: Decimal(2)}
    )
    state.settle("r", {BudgetDimension.TOKENS: Decimal(37)})  # usage 里没有 tool_calls
    state.release("r")
    assert state.remainder("r") == {}
    assert state.reserved(BudgetDimension.TOOL_CALLS) == Decimal(0)


# ---------------------------------------------------------------------------
# M6：digest 不把损坏的 spent 静默当 0
# ---------------------------------------------------------------------------


class _Status:
    def __init__(self, value: str) -> None:
        self.value = value


class _Run:
    """digest 的 run 桩（duck typing）：构造时带齐字段，避免对 cast 后的对象再赋值。"""

    def __init__(self, snapshot: dict, *, status: str = "succeeded") -> None:
        self.budget_snapshot = snapshot
        self.kind = "linear_audit"
        self.status = _Status(status)


class _Step:
    def __init__(self, *, status: str, error: str | None) -> None:
        self.step_seq = 0
        self.logical_step_id = "step-0"
        self.operation = "fake.noop@1"
        self.status = _Status(status)
        self.result = None
        self.error = error


def test_digest_spent_distinguishes_missing_from_corrupt() -> None:
    """修复前 snapshot 损坏时按 0 参与 digest：基线与崩溃候选双方同样损坏时
    digest 相等 → 崩溃矩阵门通过，而 spent 完全是编造的。"""
    # 无预算操作的 run：快照里没有该维度 → 合法 0
    assert _spent_of(cast(Run, _Run({})), BudgetDimension.TOKENS) == Decimal(0)
    with pytest.raises(ValueError):
        _spent_of(cast(Run, _Run({"tokens": {"spent": "not-a-number"}})), BudgetDimension.TOKENS)


def _digest_of(*, status: str, error: str | None) -> str:
    from app.runs.digest import digest_hex

    run = cast(Run, _Run({"tokens": {"spent": "0"}}, status=status))
    return digest_hex(run, [cast(RunStep, _Step(status=status, error=error))])


def test_digest_distinguishes_failure_kinds() -> None:
    """v1 只有 status 一个失败信号："预算不足"与"动作未注册"会得到同一 digest，
    崩溃矩阵无法区分"恢复成同一失败"与"改成了别种失败"（遗留 2）。"""
    exhausted = _digest_of(status="failed", error="预算不足，拒绝预留")
    unregistered = _digest_of(status="failed", error="动作未注册：no.such.action@99")
    assert exhausted != unregistered, "不同失败原因必须得到不同 digest"


def test_digest_error_is_redacted_and_stable() -> None:
    """error 参与 digest 前必须已脱敏（写入路径统一 redact_value）；
    同一失败原因重算必须得到同一 digest（脱敏可复现，否则 digest 不稳定）。"""
    from app.observability.redaction import redact_value

    raw = "连接失败：postgresql://user:secret@10.0.0.1:5432/db"
    sanitized = redact_value(raw)
    assert "secret" not in sanitized

    assert _digest_of(status="failed", error=sanitized) == _digest_of(
        status="failed", error=redact_value(raw)
    )
    # 与未脱敏形态不同：证明 digest 用的是脱敏后的文本
    assert _digest_of(status="failed", error=sanitized) != _digest_of(status="failed", error=raw)


def test_digest_version_is_two() -> None:
    """字段集变更必须升版本：v1 与 v2 的 digest 不可比（ADR-0034 D4 冻结字段集）。"""
    from app.runs.digest import DIGEST_VERSION

    assert DIGEST_VERSION == "2"
