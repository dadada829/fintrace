"""`scripts/run_integration.py` 的单测（2026-09-21 优化审查 O-15）。

这个脚本决定"集成测试这一轮到底跑没跑"。它自己如果判断错了，就会出现
"门打印绿灯、其实什么都没验证"—— 比没有门更糟。所以这里钉住的不是脚本
的排版，而是三件事：

1. DSN → (host, port) 的解析（含缺端口时的默认值）；
2. **可达性判断本身**：真起一个监听 socket 必须是"可达"，关掉的端口必须是
   "不可达 + 有原因"（不是抛异常、不是静默当成通过）；
3. 跳过文案必须同时说明"跳过了"和"这不是通过"，且**不回显密码**。

脚本不是包，用 importlib 按路径加载（同 `tests/test_run_ingest_verify.py` 的约定）。
"""

from __future__ import annotations

import importlib.util
import socket
import sys
from pathlib import Path
from types import ModuleType

import pytest

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "run_integration.py"


def _load_script() -> ModuleType:
    """按路径加载 run_integration.py（避免把 scripts/ 变成包或动 sys.path 全局状态）。"""
    spec = importlib.util.spec_from_file_location("run_integration_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclass/模块级引用需要它先可查
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def script() -> ModuleType:
    return _load_script()


class TestParseHostPort:
    def test_asyncpg_dsn(self, script: ModuleType) -> None:
        assert script.parse_host_port("postgresql+asyncpg://u:p@10.0.0.5:5433/postgres") == (
            "10.0.0.5",
            5433,
        )

    def test_missing_port_falls_back_to_default(self, script: ModuleType) -> None:
        assert script.parse_host_port("postgresql+asyncpg://u:p@db.internal/postgres") == (
            "db.internal",
            script.DEFAULT_PORT,
        )

    def test_missing_host_is_an_error(self, script: ModuleType) -> None:
        with pytest.raises(ValueError):
            script.parse_host_port("postgresql+asyncpg:///postgres")


class TestDecide:
    """可达性判断：这里用真实的 socket，不用 mock —— 判断逻辑本身就是要被验的东西。"""

    def test_open_port_is_reachable(self, script: ModuleType) -> None:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            host, port = listener.getsockname()

            reachable, reason = script.decide(
                f"postgresql+asyncpg://u:p@{host}:{port}/db", timeout_s=2.0
            )

        assert reachable is True
        assert reason == ""

    def test_closed_port_is_unreachable_with_reason(self, script: ModuleType) -> None:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            host, port = probe.getsockname()
        # 出 with 即已释放该端口 → 连接应被拒
        reachable, reason = script.decide(
            f"postgresql+asyncpg://u:p@{host}:{port}/db", timeout_s=2.0
        )

        assert reachable is False
        assert f"{host}:{port}" in reason
        assert reason != ""

    def test_bad_dsn_is_unreachable_not_an_exception(self, script: ModuleType) -> None:
        """DSN 坏掉时必须返回"不可达 + 原因"，不能把异常抛给调用方（否则门自己崩了）。"""
        reachable, reason = script.decide("not-a-dsn")

        assert reachable is False
        assert "无法解析" in reason


class TestSkipNotice:
    def test_says_skipped_and_explicitly_not_passed(self, script: ModuleType) -> None:
        notice = script.skip_notice("db.internal:5432/postgres", "TimeoutError: timed out")

        assert "SKIP" in notice
        assert "这不是通过" in notice
        assert "TimeoutError" in notice  # 原因要带出来，否则"跳过"无法归因

    def test_mask_dsn_never_reveals_password(self, script: ModuleType) -> None:
        masked = script.mask_dsn("postgresql+asyncpg://postgres:hunter2@db.internal:5432/postgres")

        assert "hunter2" not in masked
        assert masked == "db.internal:5432/postgres"
