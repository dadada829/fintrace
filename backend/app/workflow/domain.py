"""无 IO 的目标、计划、路由与确定性合并契约。"""

from __future__ import annotations

import hashlib
import uuid
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.runs.canonical import canonical_json, prepare_canonical_args
from app.runs.usage import receipt_json

ENGINE_VERSION = "native-workflow-v1"
GOVERNED_WORKFLOW_ENGINE_VERSION = "native-workflow-p6-v1"
MAX_STATES = 32
MAX_ACTIONS = 128
MAX_REPLANS = 2


class FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Goal(FrozenModel):
    subject: str = Field(min_length=1, max_length=200)
    periods: tuple[str, ...] = Field(min_length=1, max_length=12)
    peers: tuple[str, ...] = Field(default=(), max_length=20)
    allowed_doc_ids: tuple[uuid.UUID, ...] = Field(min_length=1, max_length=100)
    parser_version: str = Field(min_length=1, max_length=200)
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_goal(self) -> Goal:
        if any(
            not text.strip()
            for text in (self.subject, self.parser_version, *self.periods, *self.peers)
        ):
            raise ValueError("目标字段不能是空白")
        for values in (self.periods, self.peers, self.allowed_doc_ids):
            if len(values) != len(set(values)):
                raise ValueError("目标中的期间、peer 与文档不允许重复")
        return self

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(canonical_json(self.model_dump(mode="json")).encode()).hexdigest()


class Phase(StrEnum):
    INIT = "run_init"
    INGEST = "ingest_gate"
    ENTITY = "entity_resolve"
    GOAL = "goal_lock"
    PLAN = "plan_generation"
    CURSOR = "cursor_router"
    EXECUTE = "state_executor"
    EVALUATE = "state_evaluate"
    REPLAN = "plan_replan"
    ADVANCE = "cursor_advance"
    VERIFY = "final_verify"
    REPORT = "report_generation"
    SUSPENDED = "suspended"
    DONE = "done"


class InnerPhase(StrEnum):
    SCREEN = "skill_screening"
    PLAN = "step_plan"
    ROUTER = "step_cursor_router"
    EXECUTE = "step_executor"
    JOIN = "step_merge"
    EVALUATE = "step_evaluate"
    DONE = "done"


class ActionSpec(FrozenModel):
    action_id: uuid.UUID
    operation: Literal["fake.noop@1", "p3.retrieve@1", "p5.local@2", "p5.attribute@1", "p6.tool@1"]
    canonical_args: dict[str, Any]

    @model_validator(mode="after")
    def validate_args(self) -> ActionSpec:
        prepare_canonical_args(self.canonical_args)
        return self


class StateSpec(FrozenModel):
    state_id: uuid.UUID
    kind: Literal["evidence", "analysis", "repair"]
    groups: tuple[tuple[ActionSpec, ...], ...] = Field(min_length=1, max_length=16)
    depends_on: tuple[uuid.UUID, ...] = ()
    evaluation: Literal["pass", "repair", "approval"] = "pass"
    progress_key: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def validate_groups(self) -> StateSpec:
        if any(not 1 <= len(group) <= 2 for group in self.groups):
            raise ValueError("每组必须有 1～2 个动作")
        if any(
            len(group) > 1 and any(a.operation == "p6.tool@1" for a in group)
            for group in self.groups
        ):
            raise ValueError("治理工具必须独占串行组，不能混入并行成员")
        if len(set(self.depends_on)) != len(self.depends_on):
            raise ValueError("重复 State 依赖")
        return self


class Plan(FrozenModel):
    schema_version: Literal["workflow-plan-v1"] = "workflow-plan-v1"
    states: tuple[StateSpec, ...] = Field(min_length=1, max_length=MAX_STATES)

    @model_validator(mode="after")
    def validate_order(self) -> Plan:
        seen: set[uuid.UUID] = set()
        actions: set[uuid.UUID] = set()
        for state in self.states:
            if state.state_id in seen or not set(state.depends_on).issubset(seen):
                raise ValueError("State 身份重复，或依赖不是更早的成员")
            seen.add(state.state_id)
            for group in state.groups:
                for action in group:
                    if action.action_id in actions:
                        raise ValueError("动作 ID 重复")
                    actions.add(action.action_id)
        if len(actions) > MAX_ACTIONS:
            raise ValueError("计划动作数超过上限")
        return self

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(canonical_json(self.model_dump(mode="json")).encode()).hexdigest()


def validate_patch(old: Plan, new: Plan, current: uuid.UUID, protected: set[uuid.UUID]) -> None:
    """只修补当前 State 之后；已提交前缀与所有在途动作必须原样保留。"""
    index = next((i for i, state in enumerate(old.states) if state.state_id == current), None)
    if index is None or new.states[: index + 1] != old.states[: index + 1]:
        raise ValueError("重规划不能修改当前或已完成前缀")
    old_actions = {a.action_id: a for s in old.states for g in s.groups for a in g}
    new_actions = {a.action_id: a for s in new.states for g in s.groups for a in g}
    if any(new_actions.get(key) != old_actions.get(key) for key in protected):
        raise ValueError("禁止修改或退役已完成/在途动作")
    retained = [s.state_id for s in new.states if s.state_id in {x.state_id for x in old.states}]
    previous = [s.state_id for s in old.states if s.state_id in set(retained)]
    if retained != previous:
        raise ValueError("旧成员不得重新排序")
    old_states = {s.state_id: s for s in old.states}
    if any(s != old_states[s.state_id] for s in new.states if s.state_id in old_states):
        raise ValueError("保留的 State 必须保持身份、参数与依赖")


def merge_results(
    expected: tuple[uuid.UUID, ...], results: list[tuple[uuid.UUID, dict[str, Any]]]
) -> dict[str, Any]:
    """精确成员集合、稳定排序；重复身份必须内容一致。"""
    merged: dict[uuid.UUID, dict[str, Any]] = {}
    for identity, result in results:
        if identity in merged and receipt_json(merged[identity]) != receipt_json(result):
            raise ValueError("相同成员结果冲突")
        merged[identity] = result
    if len(set(expected)) != len(expected) or set(merged) != set(expected):
        raise ValueError("join 成员缺失或出现未登记成员")
    return {str(identity): merged[identity] for identity in sorted(merged, key=str)}


class WorkflowRequest(FrozenModel):
    goal: Goal
    scenario: Literal["pass", "repair", "approval"] = "pass"
    diligence_input_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
