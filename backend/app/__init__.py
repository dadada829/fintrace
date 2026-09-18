"""FinTrace 后端控制面。

Python 控制面是整个系统的唯一权威（SSOT）：状态流转、工具执行、事实落盘
都由本进程决定，模型只产出意图与参数。详见 ARCHITECTURE.md §3。
"""

from __future__ import annotations

__version__ = "0.1.0"
__all__ = ["__version__"]
