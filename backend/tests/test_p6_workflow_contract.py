"""工具分组契约：不能在开始发送后才发现高风险并行。"""

from uuid import uuid4

import pytest

from app.diligence.plan import initial_plan
from app.diligence.protocol import ResourceLimitError
from app.workflow.domain import ActionSpec, StateSpec
from tests.test_p5_business import inputs


def test_governed_tool_mixed_parallel_group_is_rejected_before_materialization():
    tool = ActionSpec(
        action_id=uuid4(),
        operation="p6.tool@1",
        canonical_args={"tool": "export_report", "input": {}},
    )
    local = ActionSpec(action_id=uuid4(), operation="p5.local@2", canonical_args={})
    with pytest.raises(ValueError, match="串行组"):
        StateSpec(state_id=uuid4(), kind="analysis", groups=((local, tool),), progress_key="test")


def test_tools_also_consume_frozen_business_action_limit():
    value = inputs()
    frozen = value.model_copy(
        update={
            "resources": value.resources.model_copy(update={"max_actions": 25, "max_repairs": 0})
        }
    )
    initial_plan(uuid4(), frozen)
    with pytest.raises(ResourceLimitError):
        initial_plan(uuid4(), frozen, extra_actions=1)
