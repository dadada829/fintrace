#!/usr/bin/env python
"""集成测试门：真库可达就真跑，不可达就**显式跳过**（跳过不等于通过）。

为什么需要它（2026-09-21 优化审查 O-15）：集成测试此前不在任何自动门里 ——
`pyproject.toml` 的 addopts、`.pre-commit-config.yaml`、`Makefile`、`scripts/dev.py`
四处都写着 `-m "not integration"`，而 README 的质量门表把"集成测试 34 passed"
列为已通过。于是向量通道最有价值的行为（anti-join 挑待办、`ON CONFLICT` 幂等、
HNSW 可用性、级联删除、R-16 游标不重不漏）只在有人手动敲命令时才被验证 ——
这正是"门看起来在跑"的形态。

这里不把"跑不跑"交给运气，而是变成一个**有输出的决定**：

```text
库可达  → 真跑（退出码就是 pytest 的退出码）
库不可达 → 打印 SKIP 与具体原因，退出 0     ← 开发机上的常态（开发库是同网段机器，会休眠）
库不可达 + --require → 退出 1               ← CI / 严格场景：不允许"跳过"被当成绿灯
```

用法：
    python scripts/dev.py integration        # 日常：库不可达时可见地跳过
    python scripts/run_integration.py --require   # 严格：不可达即失败
    python scripts/run_integration.py -- -x --durations=10   # 透传参数给 pytest
"""

from __future__ import annotations

import argparse
import socket
import sys
from pathlib import Path

from pydantic import ValidationError
from pydantic_settings import SettingsError
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

DEFAULT_TIMEOUT_S = 2.0
DEFAULT_PORT = 5432


def parse_host_port(database_url: str) -> tuple[str, int]:
    """从 DSN 取 (host, port)：`postgresql+asyncpg://user:pw@host:5432/db` → `("host", 5432)`。"""
    url = make_url(database_url)
    if not url.host:
        raise ValueError(f"DSN 里没有主机名：{url.render_as_string(hide_password=True)}")
    return url.host, int(url.port or DEFAULT_PORT)


def probe_reachable(host: str, port: int, *, timeout_s: float = DEFAULT_TIMEOUT_S) -> str | None:
    """TCP 连通性探测。可达返回 None，不可达返回**给人看的原因**（不吞异常类型）。"""
    try:
        with socket.create_connection((host, port), timeout=timeout_s):
            return None
    except OSError as exc:
        return f"{type(exc).__name__}: {exc}"


def decide(database_url: str, *, timeout_s: float = DEFAULT_TIMEOUT_S) -> tuple[bool, str]:
    """集成测试能不能跑：(可达?, 不可达时的原因)。纯 I/O 判断，不碰 pytest。"""
    try:
        host, port = parse_host_port(database_url)
    except (ArgumentError, TypeError, ValueError) as exc:
        return False, f"DSN 无法解析：{type(exc).__name__}（检查连接地址格式）"
    reason = probe_reachable(host, port, timeout_s=timeout_s)
    if reason is None:
        return True, ""
    return False, f"{host}:{port} 不可达（{reason}）"


def mask_dsn(database_url: str) -> str:
    """给输出用的 DSN 形态：只保留 `@` 之后的部分，**绝不回显密码**。

    单独抽出来是为了能被测试钉住 —— "跳过提示里不能带密码"属于安全属性，
    靠人肉 review 一句 f-string 是守不住的（R-20 的 key 回显就是同一类问题）。
    """
    try:
        url = make_url(database_url)
        return f"{url.host or '<missing-host>'}:{url.port or DEFAULT_PORT}/{url.database or ''}"
    except (ArgumentError, TypeError, ValueError):
        return "<invalid-dsn>"


def skip_notice(target: str, reason: str) -> str:
    """跳过的提示文案：必须同时说清"跳过了什么"和"这不是通过"。"""
    return (
        f"\n集成测试：SKIP —— {reason}\n"
        f"  （目标 {target}；本轮**没有**验证向量通道的集成行为，"
        f"这不是通过。库起来后重跑 `python scripts/dev.py integration`）"
    )


def _pytest_command(extra: list[str]) -> list[str]:
    return [sys.executable, "-m", "pytest", "-m", "integration", *extra]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="集成测试门（真库可达才跑；不可达时显式跳过）")
    parser.add_argument(
        "--require",
        action="store_true",
        help="严格模式：真库不可达时以非零退出（CI / 发布前用）",
    )
    parser.add_argument(
        "--timeout-s",
        type=float,
        default=DEFAULT_TIMEOUT_S,
        help=f"连通性探测超时秒数（默认 {DEFAULT_TIMEOUT_S}）",
    )
    parser.add_argument(
        "pytest_args",
        nargs=argparse.REMAINDER,
        help="`--` 之后的参数原样透传给 pytest（例如 `-- -x --durations=10`）",
    )
    args = parser.parse_args(argv)

    from app.config.settings import EnvSettings

    try:
        database_url = EnvSettings().database_url
    except (ValidationError, SettingsError) as exc:
        # 配置异常可能携带整段 DSN；只输出类型，避免验证日志泄露密码。
        reason = f"未配置 FINTRACE_DATABASE_URL（{type(exc).__name__}）"
        target = "backend/.env"
        reachable = False
    else:
        reachable, reason = decide(database_url, timeout_s=args.timeout_s)
        target = mask_dsn(database_url)

    if not reachable:
        print(skip_notice(target, reason), file=sys.stderr)
        return 1 if args.require else 0

    extra = [a for a in args.pytest_args if a != "--"]
    import subprocess

    return subprocess.call(_pytest_command(extra), cwd=str(BACKEND))


if __name__ == "__main__":
    raise SystemExit(main())
