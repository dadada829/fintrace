"""生成无凭证/样本/Gold 的负责人私有实例迁移包；不访问 VM 或 Holdout。"""

from __future__ import annotations

import gzip
import io
import json
import sys
import tarfile
from importlib import metadata
from pathlib import Path

from packaging.requirements import Requirement

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.p3_gold_contract import content_sha256

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/evaluation/p3"


def build_package() -> dict:
    files = sorted(
        [
            *(ROOT / "backend/app").rglob("*.py"),
            *(ROOT / "backend/migrations").rglob("*.py"),
            ROOT / "backend/alembic.ini",
        ]
    )
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for path in files:
            body = path.read_bytes()
            info = tarfile.TarInfo(path.relative_to(ROOT).as_posix())
            info.size, info.mode, info.mtime = len(body), 0o644, 0
            archive.addfile(info, io.BytesIO(body))
    compressed = io.BytesIO()
    with gzip.GzipFile(fileobj=compressed, mode="wb", mtime=0, filename="") as target:
        target.write(buffer.getvalue())
    source_path = OUTPUT / "owner-migrations-src.tar.gz"
    source_path.write_bytes(compressed.getvalue())
    queue = [
        "alembic",
        "SQLAlchemy",
        "pydantic-settings",
        "psycopg",
        "psycopg-binary",
        "pgvector",
        "PyYAML",
    ]
    chosen = {}
    linux = {
        "python_version": "3.11",
        "python_full_version": "3.11.14",
        "os_name": "posix",
        "sys_platform": "linux",
        "platform_machine": "x86_64",
        "platform_system": "Linux",
        "extra": "",
    }
    while queue:
        name = queue.pop()
        package = metadata.distribution(name)
        canonical = package.metadata["Name"]
        if canonical in chosen:
            continue
        chosen[canonical] = package.version
        for required in package.requires or []:
            parsed = Requirement(required)
            if parsed.marker is None or parsed.marker.evaluate(linux):
                queue.append(parsed.name)
    requirements = OUTPUT / "owner-migrations-requirements.txt"
    requirements.write_bytes(
        "".join(f"{name}=={version}\n" for name, version in sorted(chosen.items())).encode()
    )
    package_files = [source_path, requirements, OUTPUT / "owner-holdout-bootstrap.sh"]
    (OUTPUT / "owner-package.sha256").write_bytes(
        "".join(f"{content_sha256(p.read_bytes())}  {p.name}\n" for p in package_files).encode()
    )
    result = {
        "source_files": len(files),
        "source_bytes": len(source_path.read_bytes()),
        "dependency_count": len(chosen),
        "files": {p.name: content_sha256(p.read_bytes()) for p in package_files},
        "private_deployment_executed": False,
        "ssh_preflight": "Permission denied (publickey,gssapi-keyex,gssapi-with-mic,password)",
        "secret_or_source_data_included": False,
    }
    evidence = (
        ROOT / "docs/implementation/2026-10-06-p3-task01-bootstrap-evidence/owner-package.json"
    )
    evidence.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode())
    return result


if __name__ == "__main__":
    print(json.dumps(build_package(), ensure_ascii=False))
