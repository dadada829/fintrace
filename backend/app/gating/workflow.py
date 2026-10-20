"""冻结业务流程内的工具意图；同一 State 中串行登记，禁止高风险并行。"""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import Field

from app.gating.constants import GOVERNED_OPERATION
from app.workflow.domain import ActionSpec, FrozenModel, Plan


class WorkflowToolIntent(FrozenModel):
    after_stage: Literal[
        "sources", "facts", "equations", "peers", "screen", "evidence", "rank", "report"
    ]
    tool: str = Field(min_length=1, max_length=100)
    input: dict[str, Any]


def install_intents(plan: Plan, raw: list[dict[str, Any]]) -> Plan:
    """保留原业务动作和组顺序；每个工具独占一个后继组，不改旧执行前缀。"""
    if len(raw) > 16:
        raise ValueError("流程工具意图最多 16 项")
    states = list(plan.states)
    for index, value in enumerate(raw):
        intent = WorkflowToolIntent.model_validate(value)
        found = False
        for i, state in enumerate(states):
            if any(
                action.operation == "p5.local@2"
                and action.canonical_args.get("stage") == intent.after_stage
                for group in state.groups
                for action in group
            ):
                action = ActionSpec(
                    action_id=uuid.uuid5(state.state_id, f"governed/{index}"),
                    operation=GOVERNED_OPERATION,
                    canonical_args={"tool": intent.tool, "input": intent.input},
                )
                states[i] = state.model_copy(update={"groups": (*state.groups, (action,))})
                found = True
                break
        if not found:
            raise ValueError("工具意图没有对应的业务阶段")
    # model_copy 不执行校验；重新构造以校验组数、动作数和成员约束。
    return Plan.model_validate({"states": [s.model_dump(mode="json") for s in states]})
