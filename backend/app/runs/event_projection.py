"""事件投影与历史尝试重建（纯函数，不访问数据库）。

`RunStep` 只保留当前尝试的最后结果；历史尝试只存在于 `run_events`。这里把
持久事件按 `(step_id, attempt)` 分组，恢复每次尝试的状态、引用与错误。

诚实边界：
- 缺 `attempt` 的步骤事件不会被猜成某个尝试，而是计入 `incomplete_reasons`；
- 只有事件里出现过的尝试才会出现在结果里，不用当前 `run_steps` 行回填历史；
- 同一 `event_id` 只在单个 run 内递增，跨 run 排序必须在调用方按 run 分组。
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from app.api.schemas.read_models import AttemptView, EventView, isoformat
from app.db.models.runs import RunEvent

STEP_LIFECYCLE: dict[str, str] = {
    "step_started": "running",
    "dispatch_intent": "dispatched",
    "step_succeeded": "succeeded",
    "step_retry_scheduled": "retry_scheduled",
    "step_failed": "failed",
    "step_denied": "denied",
    "step_unknown": "unknown",
    "step_stopped_for_cancel": "canceled",
}


def event_view(event: RunEvent) -> EventView:
    return EventView(
        event_id=event.event_id,
        type=event.type,
        created_at=isoformat(event.created_at) or "",
        payload=dict(event.payload or {}),
    )


def _attempt(payload: dict[str, Any]) -> int | None:
    value = payload.get("attempt")
    if type(value) is int and value >= 1:
        return value
    return None


def _step_id(payload: dict[str, Any]) -> str | None:
    value = payload.get("step_id")
    return value if isinstance(value, str) and value else None


def _collect_refs(payload: dict[str, Any]) -> list[str]:
    refs: list[str] = []
    ref = payload.get("ref")
    if isinstance(ref, str) and ref:
        refs.append(ref)
    raw_refs = payload.get("refs")
    if isinstance(raw_refs, list):
        refs.extend(item for item in raw_refs if isinstance(item, str) and item)
    return refs


def _new_group(step_id: str, attempt: int) -> dict[str, Any]:
    return {
        "step_id": step_id,
        "attempt": attempt,
        "logical_step_id": None,
        "step_seq": None,
        "status": "unknown",
        "event_ids": [],
        "refs": [],
        "errors": [],
        "started_at": None,
        "finished_at": None,
    }


def _note_error(group: dict[str, Any], payload: dict[str, Any]) -> None:
    if isinstance(payload.get("error"), str) and payload["error"]:
        group["errors"].append(payload["error"])
    elif isinstance(payload.get("reason"), str) and payload["reason"]:
        group["errors"].append(payload["reason"])


def build_attempts(events: Iterable[RunEvent]) -> tuple[list[AttemptView], list[str], list[int]]:
    """返回 (attempts, incomplete_reasons, incomplete_event_ids)。"""
    groups: dict[tuple[str, int], dict[str, Any]] = {}
    incomplete_reasons: list[str] = []
    incomplete_events: list[int] = []

    def ensure(step_id: str, attempt: int) -> dict[str, Any]:
        key = (step_id, attempt)
        if key not in groups:
            groups[key] = _new_group(step_id, attempt)
        return groups[key]

    for event in events:
        payload = dict(event.payload or {})
        step_id = _step_id(payload)
        if step_id is None:
            continue
        attempt = _attempt(payload)
        if attempt is None:
            incomplete_events.append(event.event_id)
            incomplete_reasons.append(
                f"事件 {event.event_id}（{event.type}）带 step_id 但缺少合法 attempt，"
                "无法归入历史尝试"
            )
            continue
        # `schedule_step_retry` 的 attempt 是**新尝试序号**，error 属于刚失败的上一次尝试；
        # 直接把它归到新尝试会把“上次为什么重试”记到后来成功的尝试上。
        if event.type == "step_retry_scheduled" and attempt > 1:
            previous = ensure(step_id, attempt - 1)
            previous["event_ids"].append(event.event_id)
            previous["status"] = "failed"
            previous["finished_at"] = isoformat(event.created_at)
            _note_error(previous, payload)
            continue
        group = ensure(step_id, attempt)
        group["event_ids"].append(event.event_id)
        if group["logical_step_id"] is None and isinstance(payload.get("logical_step_id"), str):
            group["logical_step_id"] = payload["logical_step_id"]
        if group["step_seq"] is None and type(payload.get("step_seq")) is int:
            group["step_seq"] = payload["step_seq"]
        for ref in _collect_refs(payload):
            if ref not in group["refs"]:
                group["refs"].append(ref)
        if event.type in STEP_LIFECYCLE:
            group["status"] = STEP_LIFECYCLE[event.type]
            if event.type == "step_started":
                group["started_at"] = isoformat(event.created_at)
            if event.type in {
                "step_succeeded",
                "step_failed",
                "step_denied",
                "step_unknown",
                "step_stopped_for_cancel",
            }:
                group["finished_at"] = isoformat(event.created_at)
        _note_error(group, payload)

    attempts = [
        AttemptView(
            step_id=group["step_id"],
            logical_step_id=group["logical_step_id"],
            step_seq=group["step_seq"],
            attempt=group["attempt"],
            status=group["status"],
            event_ids=list(group["event_ids"]),
            refs=list(group["refs"]),
            errors=list(dict.fromkeys(group["errors"])),
            started_at=group["started_at"],
            finished_at=group["finished_at"],
            complete=group["status"] != "unknown",
        )
        for _, group in sorted(groups.items(), key=lambda item: min(item[1]["event_ids"]))
    ]
    # 同一 step 的尝试按 attempt 升序更容易核对；事件顺序仍是各自 event_ids 的内部顺序。
    attempts.sort(
        key=lambda item: (item.step_seq if item.step_seq is not None else 1 << 30, item.attempt)
    )
    return attempts, incomplete_reasons, incomplete_events


__all__ = ["STEP_LIFECYCLE", "build_attempts", "event_view"]
