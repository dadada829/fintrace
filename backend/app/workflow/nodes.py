"""P4 固定业务节点的受控假能力；不生成真实财务结论，不调用 LLM。"""

import hashlib
import uuid

from app.prompts.registry import TemplateSnapshot
from app.workflow.domain import ActionSpec, Goal, Plan, StateSpec


def fixture_state(
    run_id: uuid.UUID,
    goal: Goal,
    template: TemplateSnapshot,
    *,
    label: str,
    evaluation: str = "pass",
    depends_on: tuple[uuid.UUID, ...] = (),
) -> StateSpec:
    state_id = uuid.uuid5(run_id, label)
    prompt = template.render(
        {
            "task": label,
            "subject": goal.subject,
            "periods": list(goal.periods),
            "documents": [str(value) for value in goal.allowed_doc_ids],
        }
    )
    actions = tuple(
        ActionSpec(
            action_id=uuid.uuid5(state_id, f"member-{index}"),
            operation="fake.noop@1",
            canonical_args={
                "task": f"{label}/{index}",
                "doc_scope": {"allowed_doc_ids": [str(value) for value in goal.allowed_doc_ids]},
                "manifest": {"parser_version": goal.parser_version},
                "goal_sha256": goal.fingerprint,
                "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                "template_id": template.template_id,
                "template_version": template.version,
                "max_tokens": 16,
                "actual_tokens": 2,
            },
        )
        for index in range(2)
    )
    return StateSpec.model_validate(
        {
            "state_id": state_id,
            "kind": "repair" if label.startswith("repair/") else "evidence",
            "groups": (actions,),
            "depends_on": depends_on,
            "evaluation": evaluation,
            "progress_key": label,
        }
    )


def initial_plan(run_id: uuid.UUID, goal: Goal, template: TemplateSnapshot, scenario: str) -> Plan:
    return Plan(
        states=(fixture_state(run_id, goal, template, label="initial", evaluation=scenario),)
    )


def repair_plan(
    run_id: uuid.UUID, goal: Goal, template: TemplateSnapshot, old: Plan, current: uuid.UUID
) -> Plan:
    index = next(index for index, state in enumerate(old.states) if state.state_id == current)
    repair = fixture_state(run_id, goal, template, label=f"repair/{current}", depends_on=(current,))
    return Plan(states=(*old.states[: index + 1], repair, *old.states[index + 1 :]))
