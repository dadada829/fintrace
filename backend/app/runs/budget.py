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
    #: 已最终结算 / 已最终释放的 ref —— P4-A 每个 ref/维度只允许一次 settle、一次 release
    settled_refs: set[str] = field(default_factory=set)
    released_refs: set[str] = field(default_factory=set)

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

    def _check_amount(self, entry: LedgerEntry) -> None:
        """金额必须是有限、非负、非小数的整数（ADR D2：不以定标舍入代替拒绝小数）。"""
        if not entry.amount.is_finite():
            raise BudgetError(f"账本金额必须有限：{entry}")
        if entry.amount < ZERO:
            raise BudgetError(f"账本金额必须非负：{entry}")
        if entry.amount != entry.amount.to_integral_value():
            raise BudgetError(
                f"账本金额必须是整数：{entry}（PG 16 的 numeric 接受 NaN/Infinity，"
                "必须在应用层先拒绝，不能等 DB CHECK 报 IntegrityError）"
            )

    def _validate_entry(self, entry: LedgerEntry) -> None:
        """只校验、不修改状态，供多维操作在落账前统一预检。"""
        self._check_amount(entry)
        state = self.dimensions.get(entry.dimension, DimensionState())
        if entry.op is LedgerOp.RESERVE:
            if entry.ref in state.outstanding_by_ref:
                raise BudgetError(f"同一 ref 重复 reserve：{entry.ref}")
        elif entry.op is LedgerOp.SETTLE:
            if entry.ref in state.settled_refs:
                raise BudgetError(f"同一 ref 重复 settle（只允许一次最终结算）：{entry.ref}")
            outstanding = state.outstanding_by_ref.get(entry.ref)
            if outstanding is None:
                raise BudgetError(f"settle 找不到对应 reserve：{entry.ref}")
            if entry.amount > outstanding:
                raise BudgetError(
                    f"settle 用量 {entry.amount} 超过预留 {outstanding}：{entry.ref}"
                    "（记真实异常并保持 unknown，不能截断伪造通过）"
                )
        elif entry.op is LedgerOp.RELEASE:
            if entry.ref in state.released_refs:
                raise BudgetError(f"同一 ref 重复 release（只允许一次最终释放）：{entry.ref}")
            outstanding = state.outstanding_by_ref.get(entry.ref)
            if outstanding is None:
                raise BudgetError(f"release 找不到对应 reserve：{entry.ref}")
            if entry.amount > outstanding:
                raise BudgetError(f"release {entry.amount} 超过未结预留 {outstanding}：{entry.ref}")
        else:  # pragma: no cover - 枚举封闭
            raise BudgetError(f"未知账本操作：{entry.op}")

    def apply(self, entry: LedgerEntry) -> None:
        """应用一行账本；重复 op / 金额冲突 / 负 outstanding 直接报错。"""
        self._validate_entry(entry)
        state = self.dimension(entry.dimension)
        if entry.op is LedgerOp.RESERVE:
            state.outstanding_by_ref[entry.ref] = entry.amount
        elif entry.op is LedgerOp.SETTLE:
            state.settled += entry.amount
            state.settled_refs.add(entry.ref)
            state.outstanding_by_ref[entry.ref] -= entry.amount
        else:
            state.released += entry.amount
            state.released_refs.add(entry.ref)
            state.outstanding_by_ref[entry.ref] -= entry.amount

    def _apply_entries(self, entries: list[LedgerEntry]) -> None:
        """一批操作每维最多一行；任一行非法时全部维持原样。"""
        for entry in entries:
            self._validate_entry(entry)
        for entry in entries:
            self.apply(entry)

    def replay(self, entries: list[LedgerEntry]) -> None:
        """按 created_at/entry_id 顺序重放；乱序调用方负责先排序。"""
        for entry in entries:
            self.apply(entry)

    def spent(self, dimension: BudgetDimension) -> Decimal:
        return self.dimension(dimension).spent

    def reserved(self, dimension: BudgetDimension) -> Decimal:
        return self.dimension(dimension).reserved_total

    def available(self, dimension: BudgetDimension) -> Decimal:
        state = self.dimensions.get(dimension, DimensionState())
        available = self.limits[dimension] - state.spent - state.reserved_total
        if available < ZERO:
            raise BudgetError(f"{dimension} 维度可用额为负：{available}（账本与上限不一致）")
        return available

    def can_reserve(self, reservations: dict[BudgetDimension, Decimal]) -> bool:
        """多维一起校验：任一维度不足则整体回滚（原子协议）。"""
        for dimension, amount in reservations.items():
            self._check_amount(LedgerEntry(dimension, LedgerOp.RESERVE, amount, "预检"))
        for dimension, amount in reservations.items():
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
        self._apply_entries(
            [
                LedgerEntry(dimension, LedgerOp.RESERVE, amount, ref)
                for dimension, amount in reservations.items()
            ]
        )

    def settle(self, ref: str, usage: dict[BudgetDimension, Decimal]) -> None:
        """按真实用量结算；任一维度超额即抛错（记真实异常，不截断伪造通过）。

        与 reserve 一样先做全维度预检：边算边落账会在第 2 个维度抛错时留下
        "第 1 个维度已推进" 的中间态（DB 事务能兜住，但内存态/重放路径不会）。
        """
        self._apply_entries(
            [
                LedgerEntry(dimension, LedgerOp.SETTLE, amount, ref)
                for dimension, amount in usage.items()
            ]
        )

    def release(self, ref: str) -> None:
        """释放该 ref 全部未结预留（未发送/收尾）。

        覆盖**所有维度**：只释放 usage 里出现过的维度会让其余维度永久挂账，
        run 永远无法收敛成 succeeded（实测：tool_calls 预留一直 outstanding）。
        """
        entries = []
        for dimension in self.dimensions:
            outstanding = self.dimensions[dimension].outstanding_by_ref.get(ref)
            if outstanding is None or outstanding <= ZERO:
                continue
            entries.append(LedgerEntry(dimension, LedgerOp.RELEASE, outstanding, ref))
        self._apply_entries(entries)

    def remainder(self, ref: str) -> dict[BudgetDimension, Decimal]:
        """该 ref 在每个维度上的未结预留（供 settle 后同事务释放余款）。"""
        return {
            dimension: outstanding
            for dimension in self.dimensions
            if (outstanding := self.dimensions[dimension].outstanding_by_ref.get(ref, ZERO)) > ZERO
        }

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

    校验按**文本**而不是数值：`Decimal("1.0") == Decimal("1")` 为真，若只做数值
    比较就会放行 `"1.0"` / `"1e3"` / `"Infinity"`，落库成 `runs.budget_limits` 时
    再撞 DB 的 `^[0-9]+$` CHECK（表现成 500 而不是 422）。NaN 的比较还会抛
    `decimal.InvalidOperation`，突破本模块"统一转 BudgetError"的契约。
    """
    limits: dict[BudgetDimension, Decimal] = {}
    for dimension in BudgetDimension:
        if dimension.value not in raw:
            raise BudgetError(f"budget_limits 缺少维度：{dimension.value}")
        value = raw[dimension.value]
        if isinstance(value, bool):
            raise BudgetError(f"budget_limits[{dimension.value}] 不能是布尔")
        if isinstance(value, int):
            text = str(value)  # 注意不能用 format(value, "f")：那会给 int 补 6 位小数
        elif isinstance(value, str):
            # 字符串形态必须是规范的非负整数字符串：Decimal 会接受 "1.0" / "1e3" /
            # " 1" / "Infinity"，只做数值比较就会把这些放行到 DB CHECK 才炸（500 而非 422）
            text = value
        else:
            raise BudgetError(f"budget_limits[{dimension.value}] 类型非法：{type(value).__name__}")
        if not text.isascii() or not text.isdigit():
            raise BudgetError(
                f"budget_limits[{dimension.value}] 必须是非负整数字符串：{value!r}"
                "（不接受小数位、科学计数法、前后空白或前导符号）"
            )
        limits[dimension] = Decimal(text)
    return limits


__all__ = [
    "BudgetError",
    "BudgetState",
    "DimensionState",
    "LedgerEntry",
    "parse_limits",
]
