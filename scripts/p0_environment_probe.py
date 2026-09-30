"""输出干净 Python 3.11 环境、依赖清单、锁及候选源代码指纹。"""

from __future__ import annotations

import hashlib
import json
import sys
from importlib.metadata import distributions
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    if sys.version_info[:2] != (3, 11) or sys.prefix == sys.base_prefix:
        raise SystemExit("验收要求独立 Python 3.11 虚拟环境")
    config = (Path(sys.prefix) / "pyvenv.cfg").read_text(encoding="utf-8").lower()
    if "include-system-site-packages = false" not in config:
        raise SystemExit("验收环境不能继承系统 site-packages")
    packages = sorted((dist.metadata["Name"].lower(), dist.version) for dist in distributions())
    inventory = json.dumps(packages, ensure_ascii=False, separators=(",", ":"))
    source = hashlib.sha256()
    paths = [
        ROOT / name
        for name in (
            "backend/pyproject.toml",
            "backend/uv.lock",
            "backend/config.yaml",
            "backend/alembic.ini",
            ".pre-commit-config.yaml",
            "Makefile",
        )
    ]
    for directory in ("backend/app", "backend/tests", "backend/migrations", "scripts"):
        paths.extend(
            path
            for path in (ROOT / directory).rglob("*")
            if path.is_file() and "__pycache__" not in path.parts
        )
    for path in sorted(paths):
        relative = path.relative_to(ROOT).as_posix()
        source.update(relative.encode("utf-8") + b"\0" + path.read_bytes() + b"\0")
    print(f"python={sys.version.split()[0]}")
    print(f"environment={sys.prefix}")
    print("include_system_site_packages=false")
    print(f"lock_sha256={hashlib.sha256((ROOT / 'backend/uv.lock').read_bytes()).hexdigest()}")
    print(f"source_sha256={source.hexdigest()}")
    print(f"inventory_sha256={hashlib.sha256(inventory.encode('utf-8')).hexdigest()}")
    print(f"packages={inventory}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
