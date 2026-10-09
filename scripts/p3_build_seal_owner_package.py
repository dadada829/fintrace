"""Task 4 控制台部署包：固定源码与锁定依赖，只携带公开已见 pilot。"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import tarfile
import tomllib
from pathlib import Path, PurePosixPath
from typing import Any

from packaging.markers import Marker

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = (
    "p3_gold_contract.py",
    "p3_protocol_contract.py",
    "p3_evidence_match.py",
    "p3_quote_contract.py",
    "p3_split_contract.py",
    "p3_split_gold.py",
    "p3_seal_contract.py",
    "p3_seal_holdout.py",
    "p3_owner_role_probe.py",
)
PUBLIC = (
    "docs/evaluation/p3/quote-normalization-v1.json",
    "docs/evaluation/p3/lexical-ab-gates-v1.json",
    "backend/tests/fixtures/p3/quote-normalization-v1.json",
    "backend/tests/fixtures/p3/match-source-v1.json",
    "backend/tests/fixtures/p3/public-gold-v2.json",
    "backend/tests/fixtures/p3/public-gold-v2.access.json",
)
LINUX = {
    "python_version": "3.11",
    "python_full_version": "3.11.14",
    "implementation_version": "3.11.14",
    "implementation_name": "cpython",
    "platform_python_implementation": "CPython",
    "os_name": "posix",
    "sys_platform": "linux",
    "platform_machine": "x86_64",
    "platform_system": "Linux",
    "platform_release": "",
    "platform_version": "",
    "extra": "",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def requirements(lock: dict[str, Any]) -> tuple[bytes, dict[str, str]]:
    packages = {item["name"]: item for item in lock["package"]}
    queue = ["pydantic", "sqlalchemy", "pydantic-settings", "pgvector", "httpx", "pyyaml"]
    chosen: dict[str, str] = {}
    lines = []
    while queue:
        name = queue.pop()
        if name in chosen:
            continue
        item = packages[name]
        if "registry" not in item["source"]:
            raise ValueError("运行依赖必须来自锁定 registry")
        chosen[name] = item["version"]
        artifacts = [*item.get("wheels", []), *([item["sdist"]] if "sdist" in item else [])]
        hashes = sorted({artifact["hash"] for artifact in artifacts})
        if not hashes or any(not re.fullmatch(r"sha256:[0-9a-f]{64}", h) for h in hashes):
            raise ValueError("运行依赖缺少锁定摘要")
        lines.append(name + "==" + item["version"] + " " + " ".join("--hash=" + h for h in hashes))
        for dep in item.get("dependencies", []):
            if "marker" not in dep or Marker(dep["marker"]).evaluate(LINUX):
                queue.append(dep["name"])
    return ("\n".join(sorted(lines)) + "\n").encode(), dict(sorted(chosen.items()))


def source_files(root: Path) -> dict[str, bytes]:
    paths = [*(root / "backend/app").rglob("*.py")]
    paths.extend(root / "scripts" / name for name in SCRIPTS)
    paths.extend(root / name for name in PUBLIC)
    paths.append(root / "scripts/p3_install_owner_runtime.sh")
    result = {}
    for path in sorted(paths):
        if (
            path.is_symlink()
            or not path.is_file()
            or not path.resolve().is_relative_to(root.resolve())
        ):
            raise ValueError("部署源路径不安全")
        result[path.relative_to(root).as_posix()] = path.read_bytes()
    return result


def archive(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for name, data in sorted(files.items()):
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name:
                raise ValueError("归档路径不安全")
            item = tarfile.TarInfo(name)
            item.size, item.mode, item.mtime = len(data), 0o644, 0
            tar.addfile(item, io.BytesIO(data))
    zipped = io.BytesIO()
    with gzip.GzipFile(fileobj=zipped, mode="wb", filename="", mtime=0) as stream:
        stream.write(buffer.getvalue())
    return zipped.getvalue()


def build(root: Path, output: Path) -> dict[str, Any]:
    files = source_files(root)
    lock = (root / "backend/uv.lock").read_bytes()
    pins, versions = requirements(tomllib.loads(lock.decode()))
    files["runtime-requirements.txt"] = pins
    manifest = {
        "schema_version": "p3-owner-runtime-package-v1",
        "source_sha256": {name: sha(data) for name, data in sorted(files.items())},
        "uv_lock_sha256": sha(lock),
        "dependencies": versions,
        "pilot_data": "public_seen_only",
        "host_isolation_verified": False,
        "task4_formal_ready": False,
        "formal_acceptance": False,
    }
    files["package-manifest.json"] = (
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    ).encode()
    files["package-files.sha256"] = "".join(
        sha(data) + "  " + name + "\n" for name, data in sorted(files.items())
    ).encode()
    data = archive(files)
    output.mkdir(parents=True, exist_ok=False)
    (output / "owner-runtime.tar.gz").write_bytes(data)
    result = {
        **manifest,
        "archive_sha256": sha(data),
        "archive_bytes": len(data),
        "archive_files": len(files),
        "owner_deployment_executed": False,
    }
    (output / "build.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = build(ROOT, args.output_dir)
    print(
        json.dumps(
            {
                key: result[key]
                for key in (
                    "archive_sha256",
                    "archive_bytes",
                    "archive_files",
                    "owner_deployment_executed",
                )
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
