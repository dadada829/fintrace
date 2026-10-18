"""P4-A 动作注册表与执行结果分类（ADR-0034 D2/D4）。

动作（operation = `名称@版本`）是编排内核调用外部能力的唯一入口。
P4-A 只登记假供应商动作；真实有费检索的预算适配（OQ9）落地前，
内核用持久假供应商/明确无外调步骤验证。

执行结果四分类（worker 按分类走状态机，不猜）：

- `succeeded`：结果与真实用量都拿到 → settle + 标记成功；
- `unconfirmable`：已发送但结果/用量不可确认 → unknown（保留预留，先对账）；
- `retryable`：未发送或对账确认可安全重试 → 释放预留 + 有限重试；
- `unrecoverable`：确定不可恢复 → failed。

`estimate_worst_case` 是硬预算的前提：适配器必须在发送前给出可执行的最坏用量上界，
不能预留均值再补扣；给不出上界的有费动作不进已验收的硬预算执行路径（OQ9）。
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Any, Protocol

from app.db.models.runs import BudgetDimension
from app.errors import ValidationError
from app.runs.canonical import canonical_json
from app.runs.fake_provider import FakeProvider, ProviderDroppedError

#: P4-A 默认的最坏用量上界（假供应商没有真实计量，用参数声明的上限）。
DEFAULT_WORST_CASE_TOKENS = 1000


class OutcomeKind(StrEnum):
    SUCCEEDED = "succeeded"
    RETRYABLE = "retryable"
    UNRECOVERABLE = "unrecoverable"
    UNCONFIRMABLE = "unconfirmable"


@dataclass(frozen=True)
class ActionOutcome:
    kind: OutcomeKind
    result: dict[str, Any] = field(default_factory=dict)
    usage: dict[BudgetDimension, Decimal] = field(default_factory=dict)
    error: str | None = None
    reason: str | None = None
    #: 适配器明确确认本次没有发送；仅凭缺回执或 safe_replay 不能置为 True。
    confirmed_not_sent: bool = False


def request_fingerprint(
    *,
    run_id: str,
    logical_step_id: str,
    operation: str,
    canonical_args: dict[str, Any],
    canonicalization_version: str,
    canonical_args_sha256: str,
) -> str:
    """供应商查询依据：稳定动作四元组 + 规范化参数 + 协议版本。

    材料必须含 `run_id` 与 `logical_step_id`：`uq_run_steps_action` 允许同一 run 内
    两个**不同逻辑步骤**使用相同 operation + 相同参数，若指纹只由
    (operation, args, version, sha256) 决定，两个逻辑动作就会共享同一个供应商
    幂等键 —— 第二个步骤会直接拿到第一个步骤的回执、被标记成功却从未外调
    （ADR-0034 D2「不能给不同请求直接复用整个 /retrieve 的键」）。

    实际发送尝试（ref/call_id）与 attempt 不参与 —— 相同身份且相同内容重放
    返回原结果，不因重试而变成新请求。
    """
    material = canonical_json(
        {
            "run_id": run_id,
            "logical_step_id": logical_step_id,
            "operation": operation,
            "canonical_args": canonical_args,
            "canonicalization_version": canonicalization_version,
            "canonical_args_sha256": canonical_args_sha256,
        }
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


class Action(Protocol):
    """注册动作协议。"""

    operation: str
    safe_replay: bool
    risk_level: str

    def estimate_worst_case(self, canonical_args: dict[str, Any]) -> dict[BudgetDimension, Decimal]:
        """发送前的最坏用量上界（硬预算预留依据）。"""
        ...

    async def execute(
        self,
        *,
        canonical_args: dict[str, Any],
        fingerprint: str,
        provider: FakeProvider,
        inject: dict[str, Any] | None = None,
    ) -> ActionOutcome:
        """执行外调。禁止在持锁/持数据库事务时调用（见 repository 原子协议）。"""
        ...


class NoopAction:
    """`fake.noop@1`：持久假供应商上的只读回声动作（L1，可安全重放）。

    - `safe_replay = True`：相同指纹重放返回原回执，不产生新副作用；
    - 最坏用量上界取自参数的 `max_tokens`（缺省 1000），tool_calls 恒为 1；
    - `usage_missing` 注入 → 返回 unconfirmable（缺 usage 不能当 0）。
    """

    operation = "fake.noop@1"
    safe_replay = True
    risk_level = "L1"

    def estimate_worst_case(self, canonical_args: dict[str, Any]) -> dict[BudgetDimension, Decimal]:
        raw = canonical_args.get("max_tokens", DEFAULT_WORST_CASE_TOKENS)
        # 规范化协议把 Decimal 落成十进制字符串，所以这里必须同时接受 int 与整数字符串，
        # 否则按协议合法传入的 Decimal 参数会被判成"参数非法"→ denied（实测复现）。
        if isinstance(raw, bool):
            raise ValidationError("fake.noop@1 的 max_tokens 不能是布尔")
        if isinstance(raw, int):
            amount = raw
        elif isinstance(raw, str):
            try:
                amount = int(raw)
            except ValueError as exc:
                raise ValidationError("fake.noop@1 的 max_tokens 必须是非负整数") from exc
        else:
            raise ValidationError("fake.noop@1 的 max_tokens 必须是非负整数")
        if amount < 0:
            raise ValidationError("fake.noop@1 的 max_tokens 不能为负")
        return {
            BudgetDimension.TOKENS: Decimal(amount),
            BudgetDimension.TOOL_CALLS: Decimal(1),
        }

    @staticmethod
    def _usage_of(raw: dict[str, Any] | None) -> dict[BudgetDimension, Decimal] | None:
        """回执 usage → 三维预留的结算用量；**缺字段不能当 0**。

        ADR-0034 D2：缺失字段用 null，协议明确不适用时才记 0。`usage.get("tokens", 0)`
        这种默认值会把供应商漏报静默记成 0 消耗，token 硬预算门在无证据的情况下通过。
        """
        if raw is None:
            return None
        usage: dict[BudgetDimension, Decimal] = {}
        for dimension in (BudgetDimension.TOKENS, BudgetDimension.TOOL_CALLS):
            if dimension.value not in raw:
                return None
            usage[dimension] = Decimal(str(raw[dimension.value]))
        return usage

    async def execute(
        self,
        *,
        canonical_args: dict[str, Any],
        fingerprint: str,
        provider: FakeProvider,
        inject: dict[str, Any] | None = None,
    ) -> ActionOutcome:
        options = inject or {}
        # 先对账：相同指纹已有回执 → 直接返回原结果（重放不重复计费的新发送）
        existing = provider.query(fingerprint)
        if existing is not None and not options.get("force_new_send"):
            usage = self._usage_of(existing.usage)
            if usage is None:
                return ActionOutcome(
                    kind=OutcomeKind.UNCONFIRMABLE,
                    reason="历史回执缺用量或用量字段不完整，保持待对账",
                )
            return ActionOutcome(
                kind=OutcomeKind.SUCCEEDED,
                result=existing.result,
                usage=usage,
            )
        try:
            receipt = provider.send(
                request_fingerprint=fingerprint,
                payload=canonical_args,
                usage={
                    "tokens": int(canonical_args.get("actual_tokens", 0)),
                    "tool_calls": 1,
                },
                usage_missing=bool(options.get("usage_missing")),
                drop_response=bool(options.get("drop_response")),
            )
        except ProviderDroppedError:
            # 回执已落盘但响应丢失：不可确认，转 unknown 由恢复对账
            return ActionOutcome(
                kind=OutcomeKind.UNCONFIRMABLE,
                reason="响应丢失，回执已持久化，待对账",
            )
        usage = self._usage_of(receipt.usage)
        if usage is None:
            return ActionOutcome(
                kind=OutcomeKind.UNCONFIRMABLE,
                reason="供应商未返回用量，保持待对账",
            )
        return ActionOutcome(
            kind=OutcomeKind.SUCCEEDED,
            result=receipt.result,
            usage=usage,
        )


class ActionRegistry:
    """operation → Action。版本不匹配的动作拒绝执行（恢复不能换新版本实现）。"""

    def __init__(self, actions: list[Action] | None = None) -> None:
        self._actions: dict[str, Action] = {}
        for action in actions or [NoopAction()]:
            self.register(action)

    def register(self, action: Action) -> None:
        existing = self._actions.get(action.operation)
        if existing is not None and _descriptor(existing) != _descriptor(action):
            # 同名 operation 但实现不同：静默覆盖会让"恢复不能换成新版本实现"失效
            raise ValidationError(
                f"动作 operation 重复注册且实现不一致：{action.operation}"
                "（请提升版本号而不是覆盖同名动作）"
            )
        self._actions[action.operation] = action

    def get(self, operation: str) -> Action:
        action = self._actions.get(operation)
        if action is None:
            raise ValidationError(f"动作未注册：{operation}")
        return action

    def versions(self) -> dict[str, str]:
        """动作注册表指纹（冻结进 execution_config.action_registry_version）。"""
        return {"actions": json.dumps(self.descriptors(), sort_keys=True)}

    def descriptors(self) -> dict[str, dict[str, Any]]:
        """operation → 结构化描述（版本指纹的唯一来源）。"""
        return {name: _descriptor(action) for name, action in sorted(self._actions.items())}

    async def close(self) -> None:
        for action in self._actions.values():
            close = getattr(action, "close", None)
            if close is not None:
                await close()


def _descriptor(action: Action) -> dict[str, Any]:
    """动作的结构化描述：**行为**必须进指纹，不能只散列操作名。

    旧实现散列 `{name: action.operation}`，而注册表本身就以 operation 为键，
    映射退化成 `{"fake.noop@1": "fake.noop@1"}` —— 改 safe_replay / risk_level /
    最坏用量上界都不换版本号，ADR-0034 D3「恢复不能换成新版本实现」形同虚设。
    """
    descriptor = {
        "operation": action.operation,
        "safe_replay": bool(action.safe_replay),
        "risk_level": str(action.risk_level),
    }
    frozen = getattr(action, "execution_fingerprint", None)
    if frozen is not None:
        descriptor["execution_fingerprint"] = frozen
    return descriptor


def registry_version(registry: ActionRegistry) -> str:
    """把注册表内容散列成版本号；创建 run 时冻结，恢复时复核。"""
    digest = hashlib.sha256(registry.versions()["actions"].encode("utf-8")).hexdigest()
    return f"registry-{digest[:16]}"


__all__ = [
    "DEFAULT_WORST_CASE_TOKENS",
    "Action",
    "ActionOutcome",
    "ActionRegistry",
    "NoopAction",
    "OutcomeKind",
    "registry_version",
    "request_fingerprint",
]
