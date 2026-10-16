"""故障注入通道（测试/崩溃矩阵专用；ADR-0034 D4 外部不确定性变体）。

**为什么不能放在 `canonical_args` 里**：`canonical_args` 是参与 hash 与动作身份的
可恢复业务参数，掺一个 `test_inject` 键会带来三个问题：

1. 同一逻辑动作只因带不带注入标志就得到不同 `canonical_args_sha256`，
   身份被测试探针污染；
2. 公开的 `POST /runs` 可以带它绕过供应商幂等、制造第二次真实外发并双扣预算；
3. 回执的 `result` 会 echo `canonical_args`，注入标志进而改变业务结果 digest。

因此注入走**进程内侧信道**：一个只存在于内存的登记表，按 (run_id, logical_step_id)
索引，不落库、不进 hash、不进动作身份、不进 digest。

用法：

```python
registry = InjectionRegistry()
registry.register(run_id, "step-0", Injection(usage_missing=True))
worker = RunWorker(factory, injections=registry)
```

侧信道是**有意的**：它只被测试装置与崩溃矩阵驱动使用，生产 worker 不构造它，
公开 API 也不接受它（见 `runs.allow_test_inject` 与 `CreateRunRequest.inject` 的开关）。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Injection:
    """一次故障注入（与 `NoopAction.execute` 的 inject 入参同构）。"""

    force_new_send: bool = False
    usage_missing: bool = False
    drop_response: bool = False

    def as_options(self) -> dict[str, bool]:
        """转成动作层的 inject 字典（只保留显式置位的键，避免噪声）。"""
        options: dict[str, bool] = {}
        if self.force_new_send:
            options["force_new_send"] = True
        if self.usage_missing:
            options["usage_missing"] = True
        if self.drop_response:
            options["drop_response"] = True
        return options


def parse_injection(raw: Any) -> Injection:
    """把外部形态（JSON/字典）解析成 Injection；非法键一律拒绝，不静默忽略。

    拒绝而不是忽略：注入是测试装置的一部分，拼错键名时应当立刻失败，
    而不是让测试在"以为注入了实际没注入"的状态下通过。
    """
    if not isinstance(raw, dict):
        raise ValueError(f"故障注入必须是对象：{raw!r}")
    allowed = {"force_new_send", "usage_missing", "drop_response"}
    unknown = set(raw) - allowed
    if unknown:
        raise ValueError(f"未知的故障注入键：{sorted(unknown)}（可用：{sorted(allowed)}）")
    values: dict[str, bool] = {}
    for key, value in raw.items():
        if not isinstance(value, bool):
            raise ValueError(f"故障注入 {key} 必须是布尔值：{value!r}")
        values[key] = value
    return Injection(**values)


class InjectionRegistry:
    """进程内故障注入登记表。

    不落库、不加锁保护跨进程：它只服务于同一进程内的测试与矩阵驱动，
    崩溃矩阵通过环境变量把注入意图传给驱动进程（见 `scripts/p4_crash_driver.py`）。
    """

    def __init__(self) -> None:
        self._by_run: dict[uuid.UUID, dict[str, Injection]] = {}

    def register(self, run_id: uuid.UUID, logical_step_id: str, inject: Injection) -> None:
        """为某个 run 的某个逻辑步骤登记注入（可重复登记，后者覆盖前者）。"""
        self._by_run.setdefault(run_id, {})[logical_step_id] = inject

    def register_many(self, run_id: uuid.UUID, mapping: dict[str, Any]) -> None:
        """批量登记：`{logical_step_id: inject_dict}`。"""
        for logical_step_id, raw in mapping.items():
            self.register(run_id, logical_step_id, parse_injection(raw))

    def for_step(self, run_id: uuid.UUID, logical_step_id: str) -> Injection | None:
        """查某步骤的注入；未登记返回 None（正常执行，不注入任何故障）。"""
        return self._by_run.get(run_id, {}).get(logical_step_id)

    def forget(self, run_id: uuid.UUID) -> None:
        """run 结束后清理，避免长命进程里无限堆积。"""
        self._by_run.pop(run_id, None)


__all__ = ["Injection", "InjectionRegistry", "parse_injection"]
