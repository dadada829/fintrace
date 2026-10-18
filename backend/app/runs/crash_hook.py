"""崩溃矩阵的进程内探针（测试专用，生产零行为）。

worker 在精确注入点调用 `crash(point)`：先向探针文件追加一条 JSON 记录
（PID、run/step/attempt、ref、指纹、DB 形态），再向自己投递**真实的 SIGKILL** ——
不跑 finally、不关连接、不提交事务，与 `kill -9` 的进程状态一致。
Windows 上 Python 把 SIGKILL 映射为 TerminateProcess；两者都拿不到时兜底 `os._exit`。

未设置 `P4_CRASH_POINT`（或值不匹配）时是零开销 no-op：生产路径不受影响。
"""

from __future__ import annotations

import contextlib
import json
import os
import signal
import time
from datetime import UTC, datetime
from typing import Any


def crash(point: str, **facts: Any) -> None:
    """在 `point` 处硬杀本进程（仅当 P4_CRASH_POINT 命中）。"""
    if os.environ.get("P4_CRASH_POINT") != point:
        return
    stage = os.environ.get("P4_CRASH_STAGE")
    if stage is not None and facts.get("stage") != stage:
        return
    probe = os.environ.get("P4_PROBE")
    if probe:
        record = {
            "point": point,
            "pid": os.getpid(),
            "at": datetime.now(UTC).isoformat(),
            **facts,
        }
        try:
            with open(probe, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
        except OSError:
            # 探针写失败不能阻止崩溃本身：矩阵会以"进程已死但无探针"判失败
            pass
    _hard_exit()


def _hard_exit() -> None:
    # Windows 上 Python 把 SIGKILL 映射为 TerminateProcess；个别平台没有该信号时兜底
    sigkill = getattr(signal, "SIGKILL", None)
    if sigkill is not None:
        with contextlib.suppress(OSError, ValueError):
            os.kill(os.getpid(), sigkill)
    # SIGKILL 不应返回；兜底保证进程一定死
    os._exit(9)


def probe_enabled() -> bool:
    return bool(os.environ.get("P4_CRASH_POINT"))


def now_monotonic() -> float:
    return time.monotonic()


__all__ = ["crash", "probe_enabled"]
