"""预算账本的纯数学部分（ADR-0034 D2「原子协议」之上的一层）。

数据库约束保证 `amount >= 0` 且为整数、`uq(run_id, ref, dimension, op)` 保证
同一 ref/维度每类 op 只有一行；本模块负责从账本行推出可重建快照与余额判断：

```text
outstanding = R - S - L                       （始终 >= 0）
spent       = sum(S)
reserved    = sum(outstanding)
available   = budget_limits - spent - reserved（始终 >= 0）
```

P4-A 每个 ref/维度只允许一次 reserve、一次最终 settle 和一次最终 release，
不做分批结算。缺 usage 不能当 0、不能伪造 settle；超预留记真实异常，
不能截断实际用量以伪称预算门通过。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from app.db.models.runs import BudgetDimension, LedgerOp


class BudgetError(ValueError):
    """预算协议违规（超限、重复结算、金额冲突等）。"""


ZERO = Decimal(0)


@dataclass(frozen=True)
class LedgerEntry:
    """一行账本的业务视图（不依赖 ORM，便于单测与重放）。"""

    dimension: BudgetDimension
    op: LedgerOp
    amount: Decimal
    ref: str


@dataclass
class DimensionState:
    """单一维度的账本状态。"""

    reserved: Decimal = ZERO
    settled: Decimal = ZERO
    released: Decimal = ZERO
    outstanding_by_ref: dict[str, Decimal] = field(default_factory=dict)

    @property
    def spent(self) -> Decimal:
        return self.settled

    @property
    def reserved_total(self) -> Decimal:
        return sum(self.outstanding_by_ref.values(), ZERO)


@dataclass
class BudgetState:
    """一个 run 的三维账本状态 + 固定上限。"""

    limits: dict[BudgetDimension, Decimal]
    dimensions: dict[BudgetDimension, DimensionState] = field(default_factory=dict)

    def dimension(self, dimension: BudgetDimension) -> DimensionState:
        return self.dimensions.setdefault(dimension, DimensionState())

    def apply(self, entry: LedgerEntry) -> None:
        """应用一行账本；重复 op / 金额冲突 / 负 outstanding 直接报错。"""
        if entry.amount < ZERO:
            raise BudgetError(f"账本金额必须非负：{entry}")
        state = self.dimension(entry.dimension)
        if entry.op is LedgerOp.RESERVE:
            if entry.ref in state.outstanding_by_ref:
                raise BudgetError(f"同一 ref 重复 reserve：{entry.ref}")
            state.outstanding_by_ref[entry.ref] = entry.amount
        elif entry.op is LedgerOp.SETTLE:
            outstanding = state.outstanding_by_ref.get(entry.ref)
            if outstanding is None:
                raise BudgetError(f"settle 找不到对应 reserve：{entry.ref}")
            if entry.amount > outstanding:
                raise BudgetError(
                    f"settle 用量 {entry.amount} 超过预留 {outstanding}：{entry.ref}"
                    "（记真实异常并保持 unknown，不能截断伪造通过）"
                )
            state.settled += entry.amount
            # 结算后该预留剩余部分即释放：outstanding = R - S
            state.outstanding_by_ref[entry.ref] = outstanding - entry.amount
        elif entry.op is LedgerOp.RELEASE:
            outstanding = state.outstanding_by_ref.get(entry.ref)
            if outstanding is None:
                raise BudgetError(f"release 找不到对应 reserve：{entry.ref}")
            if entry.amount > outstanding:
                raise BudgetError(f"release {entry.amount} 超过未结预留 {outstanding}：{entry.ref}")
            state.released += entry.amount
            state.outstanding_by_ref[entry.ref] = outstanding - entry.amount
        else:  # pragma: no cover - 枚举封闭
            raise BudgetError(f"未知账本操作：{entry.op}")

    def replay(self, entries: list[LedgerEntry]) -> None:
        """按 created_at/entry_id 顺序重放；乱序调用方负责先排序。"""
        for entry in entries:
            self.apply(entry)

    def spent(self, dimension: BudgetDimension) -> Decimal:
        return self.dimension(dimension).spent

    def reserved(self, dimension: BudgetDimension) -> Decimal:
        return self.dimension(dimension).reserved_total

    def available(self, dimension: BudgetDimension) -> Decimal:
        state = self.dimension(dimension)
        available = self.limits[dimension] - state.spent - state.reserved_total
        if available < ZERO:
            raise BudgetError(f"{dimension} 维度可用额为负：{available}（账本与上限不一致）")
        return available

    def can_reserve(self, reservations: dict[BudgetDimension, Decimal]) -> bool:
        """多维一起校验：任一维度不足则整体回滚（原子协议）。"""
        for dimension, amount in reservations.items():
            if amount < ZERO:
                raise BudgetError(f"预留金额必须非负：{dimension}={amount}")
            if amount > self.available(dimension):
                return False
        return True

    def reserve(self, ref: str, reservations: dict[BudgetDimension, Decimal]) -> None:
        """预留入口（DB 层在 run 行锁内先校验再写，这里做同一判断的内存版）。

        任一维度不足即抛错、整体不落账 —— 与「多维 reserve 全成或全败」一致。
        """
        if not self.can_reserve(reservations):
            insufficient = {
                dimension.value: str(amount)
                for dimension, amount in reservations.items()
                if amount > self.available(dimension)
            }
            raise BudgetError(f"预算不足，拒绝预留：{insufficient}")
        for dimension, amount in reservations.items():
            self.apply(LedgerEntry(dimension, LedgerOp.RESERVE, amount, ref))

    def settle(self, ref: str, usage: dict[BudgetDimension, Decimal]) -> None:
        """按真实用量结算；任一维度超额即抛错（记真实异常，不截断伪造通过）。"""
        for dimension, amount in usage.items():
            self.apply(LedgerEntry(dimension, LedgerOp.SETTLE, amount, ref))

    def release(self, ref: str) -> None:
        """释放该 ref 全部未结预留（未发送/收尾）。"""
        for dimension in list(self.dimensions):
            outstanding = self.dimensions[dimension].outstanding_by_ref.get(ref)
            if outstanding is None or outstanding == ZERO:
                continue
            self.apply(LedgerEntry(dimension, LedgerOp.RELEASE, outstanding, ref))

    def snapshot(self) -> dict[str, dict[str, str]]:
        """可重建快照（写 runs.budget_snapshot；真相仍是上限 + ledger）。

        值为十进制字符串，避免 jsonb 数字精度争议。
        """
        result: dict[str, dict[str, str]] = {}
        for dimension, limit in self.limits.items():
            state = self.dimension(dimension)
            result[dimension.value] = {
                "limit": str(limit),
                "spent": str(state.spent),
                "reserved": str(state.reserved_total),
                "released": str(state.released),
                "available": str(self.available(dimension)),
            }
        return result


def parse_limits(raw: dict[str, object]) -> dict[BudgetDimension, Decimal]:
    """把 runs.budget_limits 的 jsonb 形态解析成 Decimal 上限。

    jsonb 里是字符串（规范化协议规则 1）；也兼容纯整数，便于测试与手工构造。
    """
    limits: dict[BudgetDimension, Decimal] = {}
    for dimension in BudgetDimension:
        if dimension.value not in raw:
            raise BudgetError(f"budget_limits 缺少维度：{dimension.value}")
        value = raw[dimension.value]
        if isinstance(value, bool):
            raise BudgetError(f"budget_limits[{dimension.value}] 不能是布尔")
        if isinstance(value, int):
            amount = Decimal(value)
        elif isinstance(value, str):
            try:
                amount = Decimal(value)
            except Exception as exc:  # Decimal 解析失败统一转 BudgetError
                raise BudgetError(
                    f"budget_limits[{dimension.value}] 不是十进制字符串：{value!r}"
                ) from exc
        else:
            raise BudgetError(f"budget_limits[{dimension.value}] 类型非法：{type(value).__name__}")
        if amount < ZERO or amount != amount.to_integral_value():
            raise BudgetError(f"budget_limits[{dimension.value}] 必须是非负整数：{value!r}")
        limits[dimension] = amount
    return limits


__all__ = [
    "BudgetError",
    "BudgetState",
    "DimensionState",
    "LedgerEntry",
    "parse_limits",
]
