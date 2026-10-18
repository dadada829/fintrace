"""目标只读、计划修补约束、确定性 join 与严格模板的纯函数回归。"""

import hashlib
import uuid

import pytest
from pydantic import ValidationError

from app.api.schemas.runs import CreateRunRequest, ResumeRunRequest
from app.prompts.registry import (
    DEFAULT_TEMPLATE,
    DEFAULT_TEMPLATE_ID,
    DEFAULT_VARIABLES,
    TemplateSnapshot,
)
from app.workflow.domain import Goal, Plan, merge_results, validate_patch
from app.workflow.nodes import fixture_state, initial_plan, repair_plan


def goal():
    return Goal(
        subject="协议夹具",
        periods=("2025",),
        peers=(),
        allowed_doc_ids=(uuid.UUID(int=1),),
        parser_version="fixture-v1",
        manifest_sha256="0" * 64,
    )


def template():
    return TemplateSnapshot(
        template_id=DEFAULT_TEMPLATE_ID,
        version=1,
        content=DEFAULT_TEMPLATE,
        content_sha256=hashlib.sha256(DEFAULT_TEMPLATE.encode()).hexdigest(),
        variables=DEFAULT_VARIABLES,
    )


def test_goal_is_deeply_immutable_and_scope_is_in_hash():
    value = goal()
    with pytest.raises(ValidationError):
        value.subject = "修改"
    assert isinstance(value.allowed_doc_ids, tuple)
    assert value.fingerprint != value.model_copy(update={"parser_version": "other"}).fingerprint


def test_plan_patch_preserves_prefix_and_protected_actions():
    run_id = uuid.uuid4()
    old = initial_plan(run_id, goal(), template(), "repair")
    protected = {a.action_id for g in old.states[0].groups for a in g}
    updated = repair_plan(run_id, goal(), template(), old, old.states[0].state_id)
    validate_patch(old, updated, old.states[0].state_id, protected)
    assert updated.states[0] == old.states[0]
    assert len(updated.states) == 2
    with pytest.raises(ValueError):
        validate_patch(
            old, Plan(states=tuple(reversed(updated.states))), old.states[0].state_id, protected
        )


def test_plan_rejects_future_dependency_and_duplicate_action():
    run_id = uuid.uuid4()
    state = fixture_state(run_id, goal(), template(), label="one")
    with pytest.raises(ValidationError, match="依赖"):
        Plan(states=(state.model_copy(update={"depends_on": (uuid.uuid4(),)}),))
    other = fixture_state(run_id, goal(), template(), label="two")
    with pytest.raises(ValidationError, match="动作 ID 重复"):
        Plan(states=(state, other.model_copy(update={"groups": state.groups})))


def test_join_is_independent_of_completion_order_and_rejects_conflicts():
    first, second = uuid.UUID(int=1), uuid.UUID(int=2)
    results = [(second, {"score": "2"}), (first, {"score": "1"})]
    assert merge_results((first, second), results) == merge_results(
        (first, second), list(reversed(results))
    )
    with pytest.raises(ValueError, match="冲突"):
        merge_results((first,), [(first, {"a": 1}), (first, {"a": 2})])
    with pytest.raises(ValueError, match="缺失"):
        merge_results((first, second), results[:1])


def test_template_variables_are_strict_and_user_text_is_not_executed_twice():
    frozen = template()
    values = {"task": "{{ 7 * 7 }}", "subject": "q", "periods": ["2025"], "documents": []}
    assert "{{ 7 * 7 }}" in frozen.render(values)
    with pytest.raises(ValueError, match="变量"):
        frozen.render({"task": "x"})
    with pytest.raises(ValueError, match="JSON"):
        frozen.render({**values, "task": object()})


def test_resume_does_not_accept_goal_or_approval_and_requires_strict_version():
    payload = {"request_id": str(uuid.uuid4()), "expected_version": 1}
    assert ResumeRunRequest.model_validate(payload).expected_version == 1
    for addition in ({"approved": True}, {"goal": {}}, {"expected_version": True}):
        with pytest.raises(ValidationError):
            ResumeRunRequest.model_validate({**payload, **addition})


def test_legacy_creation_requires_a_plan_and_workflow_creation_forbids_caller_plan():
    limits = {"tokens": "100", "tool_calls": "10", "replans": "0"}
    with pytest.raises(ValidationError):
        CreateRunRequest(kind="linear_audit", plan=[], budget_limits=limits)
    body = CreateRunRequest(
        kind="due_diligence",
        workflow={"goal": goal().model_dump(mode="json")},
        budget_limits=limits,
    )
    assert body.plan == []
    with pytest.raises(ValidationError):
        CreateRunRequest.model_validate({**body.model_dump(mode="json"), "inject": {}})
