"""崩溃矩阵的结果 digest 契约（ADR-0034 D4）。

**digest 只覆盖业务结果**，冻结字段集（版本 `2`）：

- run：`kind` / `status`；
- 步骤：`step_seq` / `logical_step_id` / `operation` / `status` / `result` / **`error`**；
- 预算：三维 `spent`（预留/释放是过程量，不进入 digest）。

**明确排除**：run_id / trace_id 等身份、一切时间戳、`attempt`、`fencing_token`、
事件序号 —— 否则同一次业务成功会因重试次数或 fencing 递增而 digest 不同，
"同状态同结果"就退化成"同身份同历史"，失去意义。

**v2 变更（2026-10-13）**：步骤字段集加入 `error`。v1 只有 `status` 一个失败信号，
"预算不足"与"动作未注册"会得到同一 digest —— 崩溃矩阵无法区分"恢复成同一失败"
与"改成了别种失败"。`error` 在写入时已统一 `redact_value` 脱敏，此处按原样参与哈希
（不再二次脱敏：脱敏必须可复现，否则 digest 不稳定）。

**重复消费不用 digest 隐藏**：外部调用次数（假供应商回执数）与账本总额
由矩阵按各自硬门单独核验；digest 相同不代表没有重复外发。
"""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from typing import Any

from app.db.models.runs import BudgetDimension, Run, RunStep

DIGEST_VERSION = "2"


class DigestError(ValueError):
    """digest 输入不可信（如 budget_snapshot 损坏）。

    必须显式报错而不是静默按 0 参与哈希：digest 是崩溃矩阵"同状态同结果"的
    唯一判据，编造一个 0 会让门在假数据上通过。
    """


def _jsonable(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {
            str(key): _jsonable(item)
            for key, item in sorted(value.items(), key=lambda kv: str(kv[0]))
        }
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    return value


def run_digest(run: Run, steps: list[RunStep]) -> dict[str, Any]:
    """业务结果 digest 的规范化载荷（未散列；散列用 digest_hex）。"""
    return {
        "digest_version": DIGEST_VERSION,
        "kind": run.kind,
        "status": run.status.value,
        "steps": [
            {
                "step_seq": step.step_seq,
                "logical_step_id": step.logical_step_id,
                "operation": step.operation,
                "status": step.status.value,
                "result": _jsonable(step.result),
                # v2 新增：失败诊断。v1 只有 status 一个失败信号，"预算不足"与
                # "动作未注册"会得到同一 digest。写入时已 redact_value 脱敏。
                "error": _jsonable(step.error),
            }
            for step in sorted(steps, key=lambda item: item.step_seq)
        ],
        "budget_spent": {
            dimension.value: str(_spent_of(run, dimension)) for dimension in BudgetDimension
        },
    }


def _spent_of(run: Run, dimension: BudgetDimension) -> Decimal:
    """从 snapshot 读该维度已花费；缺失记 0，**损坏必须报错**。

    修复前 `except Exception: return Decimal(0)`：基线与崩溃候选双方 snapshot 同样损坏时
    双方都算 0 → digest 相等 → 崩溃矩阵"同状态同结果"门通过，而 spent 完全是编造的。
    缺键（没有任何预算操作的 run）是合法的 0，与"有值但解析不出来"必须区分。
    """
    snapshot = run.budget_snapshot or {}
    entry = snapshot.get(dimension.value) or {}
    if "spent" not in entry:
        return Decimal(0)
    raw = entry["spent"]
    try:
        return Decimal(str(raw))
    except Exception as exc:
        raise DigestError(
            f"budget_snapshot[{dimension.value}].spent 无法解析：{raw!r}"
            "（快照损坏时按 0 参与 digest 会让崩溃矩阵门在编造数据上通过）"
        ) from exc


def digest_hex(run: Run, steps: list[RunStep]) -> str:
    payload = json.dumps(run_digest(run, steps), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def event_continuity_ok(event_seq: int, max_event_id: int | None, count: int) -> bool:
    """事件连续性：`event_seq = max(event_id) = count(*)`，从 1 起不留空隙。"""
    if max_event_id is None:
        return event_seq == 0 and count == 0
    return event_seq == max_event_id == count and count >= 1


__all__ = [
    "DIGEST_VERSION",
    "DigestError",
    "digest_hex",
    "event_continuity_ok",
    "run_digest",
]
