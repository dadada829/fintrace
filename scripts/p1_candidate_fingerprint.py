"""P1 生产代码/迁移/声明/配置指纹；测试、评测清单和文档另有独立 hash。"""

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def fingerprint() -> str:
    paths = sorted(
        [
            *(ROOT / "backend/app").rglob("*.py"),
            *(ROOT / "backend/migrations").rglob("*.py"),
            *(ROOT / "backend" / name for name in ("pyproject.toml", "uv.lock", "config.yaml")),
        ]
    )
    digest = hashlib.sha256()
    for path in paths:
        digest.update(str(path.relative_to(ROOT)).replace("\\", "/").encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()
