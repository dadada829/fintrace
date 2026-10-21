"""实际审批页脚本的确定性响应乱序回归，模拟 DOM 不代替 Chrome 集成。"""

import shutil
import subprocess
from pathlib import Path

import pytest

from app.gating.page import render_approval_page


@pytest.mark.parametrize("old_response", ["success", "error"])
def test_outdated_list_response_cannot_duplicate_cards_or_override_status(old_response):
    node = shutil.which("node")
    assert node, "Node 不可用"
    result = subprocess.run(  # noqa: S603 - 受跟踪脚本、固定参数与页面源码
        [
            node,
            str(Path(__file__).resolve().parents[2] / "scripts/p6_probe_approval_refresh.cjs"),
            old_response,
        ],
        input=render_approval_page(nonce="fixture"),
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
