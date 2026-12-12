#!/usr/bin/env python
"""跨平台任务入口（等价于 Makefile 的目标）。

为什么要有这个文件：Makefile 在 Windows 上默认不可用（Git Bash 通常没装 make），
docker 也不一定装了。把任务逻辑放在 Python 里，只要有 Python 就能执行，
Makefile 退化成一层薄封装。两份入口的目标名称保持一致，避免"用哪个都行但
记不住命令"的团队摩擦。

用法：
    python scripts/dev.py            # 列出所有任务
    python scripts/dev.py test       # 运行测试
    python scripts/dev.py dev        # 启动开发服务器
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
COMPOSE_FILE = ROOT / "infra" / "docker-compose.yml"


def venv_python() -> Path:
    """返回虚拟环境里的解释器路径（兼容 Windows 与 POSIX 布局）。"""
    # 与 uv 共用环境选择；相对路径按 uv 的协议锚定在项目目录。
    environment = Path(os.environ.get("UV_PROJECT_ENVIRONMENT", str(BACKEND / ".venv")))
    if not environment.is_absolute():
        environment = BACKEND / environment
    candidates = [
        environment / "Scripts" / "python.exe",  # Windows
        environment / "bin" / "python",  # Linux / macOS
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0] if os.name == "nt" else candidates[1]


def run(cmd: list[str], *, cwd: Path | None = None) -> int:
    printable = " ".join(str(part) for part in cmd)
    print(f"$ {printable}")
    return subprocess.call(cmd, cwd=str(cwd or ROOT))


def py_in_backend(*args: str) -> int:
    return run([str(venv_python()), *args], cwd=BACKEND)


def venv() -> int:
    if venv_python().exists():
        print(f"虚拟环境已存在：{venv_python()}")
        return 0
    return run_uv("venv", str(venv_python().parent.parent), "--python", "3.11")


def uv_executable() -> str | None:
    """优先使用所选项目环境的 uv，其次当前解释器旁的 uv 和 PATH。"""
    name = "uv.exe" if os.name == "nt" else "uv"
    for directory in (venv_python().parent, Path(sys.executable).parent):
        candidate = directory / name
        if candidate.is_file():
            return str(candidate)
    return shutil.which("uv")


def run_uv(*args: str) -> int:
    executable = uv_executable()
    if executable is None:
        print("未找到 uv。请先运行：python -m pip install uv==0.12.21", file=sys.stderr)
        return 127
    return run([executable, *args], cwd=BACKEND)


def lock_check() -> int:
    """声明与锁必须一致；frozen sync 本身不会执行这一检查。"""
    return run_uv("lock", "--check", "--offline")


def install() -> int:
    code = lock_check()
    if code:
        return code
    return run_uv("sync", "--frozen", "--extra", "dev", "--extra", "ocr")


def write_env() -> int:
    target = BACKEND / ".env"
    if target.exists():
        print(f"{target} 已存在，跳过（避免覆盖你的本地配置）")
        return 0
    shutil.copyfile(BACKEND / ".env.example", target)
    print(f"已生成 {target}")
    return 0


def compose(*args: str) -> int:
    docker = shutil.which("docker")
    if docker is None:
        print(
            "未找到 docker。请先安装 Docker Desktop，"
            "或自行准备 PostgreSQL 16(+pgvector) 与 Redis 7 并修改 backend/.env。",
            file=sys.stderr,
        )
        return 127
    return run([docker, "compose", "-f", str(COMPOSE_FILE), *args])


def migrate() -> int:
    return py_in_backend("-m", "alembic", "upgrade", "head")


def migrate_down() -> int:
    return py_in_backend("-m", "alembic", "downgrade", "-1")


def revision() -> int:
    message = " ".join(sys.argv[2:]) or "auto"
    return py_in_backend("-m", "alembic", "revision", "--autogenerate", "-m", message)


def serve(*, reload: bool) -> int:
    args = [
        "-m",
        "uvicorn",
        "app.main:create_app",
        "--factory",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
    ]
    if reload:
        args.append("--reload")
    return py_in_backend(*args)


def clean() -> int:
    """清理可重新生成的工具缓存与临时产物。

    刻意**保留** `backend/var/backups/`：那里存放手工导出的数据备份
    （例如删除废弃表之前的导出）。"清理缓存"顺手删掉用户数据是危险的默认行为 ——
    备份往往是出问题时唯一的退路，不该被一条日常命令带走。
    """
    targets = [
        BACKEND / ".pytest_cache",
        BACKEND / ".mypy_cache",
        BACKEND / ".ruff_cache",
        # 从仓库根跑 ruff 时会在根目录留下缓存
        ROOT / ".ruff_cache",
        ROOT / ".pytest_cache",
        ROOT / ".mypy_cache",
    ]
    for target in targets:
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
            print(f"已删除 {target}")

    # var/ 下的运行期产物可以清，但保留 backups/
    var_dir = BACKEND / "var"
    if var_dir.exists():
        for child in var_dir.iterdir():
            if child.name == "backups":
                print(f"已保留 {child}（手工备份，不随缓存清理删除）")
                continue
            if child.is_dir():
                shutil.rmtree(child, ignore_errors=True)
            else:
                child.unlink(missing_ok=True)
            print(f"已删除 {child}")

    # 只清项目自己的字节码缓存。
    # 必须跳过 .venv：那里面是依赖包的缓存，删掉无害但会让下一次 import
    # 重新编译全部依赖（明显变慢），而"清理"不该让日常开发变慢。
    removed = 0
    for base in (
        BACKEND / "app",
        BACKEND / "tests",
        BACKEND / "migrations",
        ROOT / "scripts",
    ):
        if not base.exists():
            continue
        for path in base.rglob("__pycache__"):
            shutil.rmtree(path, ignore_errors=True)
            removed += 1
    print(f"已删除 {removed} 个项目内 __pycache__ 目录（跳过 .venv）")
    print("缓存清理完成")
    return 0


def lint() -> int:
    """ruff 检查 + 格式检查（范围与 Makefile 一致：app + tests + migrations + scripts）。

    刻意分成两条命令：`ruff check` 与 `ruff format --check` 回答两个不同的问题
    （代码规则过不过 / 排版收没收敛），合成一条命令会让"哪条没过"在输出里
    分不出来。格式检查是**只读**的 —— 与 `fmt`（会改文件）分开：门里只有
    "全绿"和"明确失败"两种结果，不该有"顺手把你文件改了"的中间态
    （2026-09-21 审查 R-12：`ruff format --check` 20/108 不过，而 README 写着
    "Lint + 格式 通过"—— 门里缺的正是这条只读检查）。
    """
    for args in (
        ("check", "app", "tests", "migrations", "../scripts"),
        ("format", "--check", "app", "tests", "migrations", "../scripts"),
    ):
        code = py_in_backend("-m", "ruff", *args)
        if code:
            return code
    return 0


def cov() -> int:
    """合并单元与真库集成用例的覆盖率，再统一应用项目阈值。"""
    coverage_args = ("--cov=app", "--cov-report=term-missing", "--cov-fail-under=0")
    code = py_in_backend("-m", "pytest", *coverage_args)
    if code:
        return code

    integration = run(
        [
            str(venv_python()),
            str(ROOT / "scripts" / "run_integration.py"),
            "--require",
            "--",
            "--cov=app",
            "--cov-append",
            "--cov-report=term-missing",
            "--cov-fail-under=0",
        ]
    )
    if integration:
        return integration

    # 真库不可达直接失败；不能让较高单元覆盖率掩盖集成测试被跳过。
    return py_in_backend("-m", "coverage", "report", "--show-missing")


TASKS: dict[str, tuple[str, object]] = {
    "venv": ("创建虚拟环境", venv),
    "install": ("检查依赖锁并冻结安装（含 dev）", install),
    "lock-check": ("检查 pyproject 与 uv.lock 一致（离线，不更新锁）", lock_check),
    "env": ("从模板生成 backend/.env", write_env),
    "up": ("启动 postgres + redis", lambda: compose("up", "-d")),
    "down": ("停止基础设施（保留数据）", lambda: compose("down")),
    "nuke": ("停止并删除数据卷（不可逆）", lambda: compose("down", "-v")),
    "ps": ("查看基础设施状态", lambda: compose("ps")),
    "logs": ("跟踪基础设施日志", lambda: compose("logs", "-f", "--tail=100")),
    "migrate": ("升级数据库到最新迁移", migrate),
    "migrate-down": ("回退一个迁移", migrate_down),
    "revision": ("生成迁移（python scripts/dev.py revision add xxx）", revision),
    "dev": ("启动开发服务器（热重载）", lambda: serve(reload=True)),
    "serve": ("启动生产模式服务器（无热重载）", lambda: serve(reload=False)),
    "lint": ("ruff 检查 + 格式检查（app + tests + migrations + scripts）", lint),
    "fmt": (
        "ruff 格式化 + 自动修复",
        lambda: (
            py_in_backend("-m", "ruff", "format", "app", "tests", "migrations", "../scripts")
            or py_in_backend(
                "-m",
                "ruff",
                "check",
                "--fix",
                "app",
                "tests",
                "migrations",
                "../scripts",
            )
        ),
    ),
    "typecheck": ("mypy 类型检查", lambda: py_in_backend("-m", "mypy")),
    "test": ("运行测试", lambda: py_in_backend("-m", "pytest")),
    "integration": (
        "集成测试（真实 PG；库不可达时显式跳过并打印原因）",
        lambda: run([str(venv_python()), str(ROOT / "scripts" / "run_integration.py")]),
    ),
    "cov": ("单元 + 真库集成覆盖率（统一应用覆盖率阈值）", cov),
    "check": ("依赖锁 + lint + typecheck + 单元/集成合并覆盖率", None),
    "precommit": ("安装 Git 提交钩子", lambda: py_in_backend("-m", "pre_commit", "install")),
    "smoke": (
        "对运行中的服务做链路验收",
        lambda: run([sys.executable, str(ROOT / "scripts" / "smoke.py")]),
    ),
    "llm": (
        "验证 LLM 配置（密钥/模型名/真实生成）",
        lambda: run([sys.executable, str(ROOT / "scripts" / "check_llm.py")]),
    ),
    "embedding": (
        "验证向量化配置（密钥/模型/维度/语义区分度）",
        lambda: run([sys.executable, str(ROOT / "scripts" / "check_embedding.py")]),
    ),
    "rerank": (
        "验证重排配置（密钥/模型名/相关片是否排在无关片之前）",
        lambda: run([sys.executable, str(ROOT / "scripts" / "check_rerank.py")]),
    ),
    "ingest": (
        "端到端摄取实测（真实年报→chunks→chunk_embeddings→近邻验证）",
        lambda: run([sys.executable, str(ROOT / "scripts" / "run_ingest.py")]),
    ),
    "clean": ("清理缓存与临时产物", clean),
}


def check_all() -> int:
    """一次跑完静态检查与包含集成用例的覆盖率门。

    集成测试（`integration`）在 2026-09-21 优化审查 O-15 后并入：此前它不在任何
    自动路径里（addopts / pre-commit / Makefile / dev.py 四处都是 `-m "not integration"`），
    于是"向量通道真的能跑"只在有人手动敲命令时才被验证。这里用
    `scripts/run_integration.py` 做**显式的**二选一：真库可达就真跑，
    不可达就打印 SKIP 与原因（跳过不等于通过；CI 用 `--require` 可让它失败）。

    `cov` 先运行单元测试，再将真库集成测试追加到同一覆盖率数据，最后应用
    `pyproject.toml` 的 `fail_under`。P2 的数据库写入/流水线代码由集成测试覆盖；
    若先对不含集成测试的单元集计算阈值，会把已由真库测试覆盖的代码误记为漏测。
    """
    for task in ("lock-check", "lint", "typecheck", "cov"):
        _, fn = TASKS[task]
        code = fn()  # type: ignore[operator]
        if code:
            print(f"\n任务 {task} 失败（exit={code}），中止后续检查", file=sys.stderr)
            return code
    print("\n全部检查通过")
    return 0


TASKS["check"] = ("依赖锁 + lint + typecheck + 单元/集成合并覆盖率", check_all)


def main() -> int:
    if len(sys.argv) < 2:
        print("用法: python scripts/dev.py <task>\n")
        print("可用任务：")
        width = max(len(name) for name in TASKS)
        for name, (desc, _) in TASKS.items():
            print(f"  {name:<{width}}  {desc}")
        return 0

    task = sys.argv[1]
    entry = TASKS.get(task)
    if entry is None:
        print(
            f"未知任务：{task}\n运行 `python scripts/dev.py` 查看可用任务",
            file=sys.stderr,
        )
        return 2
    _, fn = entry
    return int(fn())  # type: ignore[operator]


if __name__ == "__main__":
    raise SystemExit(main())
